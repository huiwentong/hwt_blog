import { readFile, writeFile } from "node:fs/promises";
import { createElement as h } from "react";
import { renderToString } from "react-dom/server";
import { createServer } from "vite";
import published from "../cos-media.json" with { type: "json" };

function slot(html, sample, field) {
  if (!html.includes(sample)) throw new Error(`Missing template slot: ${field}`);
  return html.replaceAll(sample, `{{${field}}}`);
}

async function focusTemplates(vite, App) {
  const { FocusRow, MonthOption } = await vite.ssrLoadModule("/src/pages/Focus.tsx");
  // SSR modules use source paths. Match the built client's image and React preload.
  const manifest = JSON.parse(await readFile("dist/.vite/manifest.json", "utf8"));
  const image = "src/assets/focus-city.webp";
  const { file } = manifest[image];
  const city = published[file] ?? "/" + file;
  const week = { start: "2099-08-21", end: "2099-08-27" };
  const report = { id: "{{id}}", report_date: "2099-08-24", title: "{{title}}", views: "{{views}}" };
  const option = value => renderToString(h(MonthOption, { value }));
  const row = (latest, title = report.title) => renderToString(h(FocusRow, {
    latest, page: { ...report, title },
  }));

  // Exercise the actual selected options, date fields and empty states at build time.
  function render(path, reports, count) {
    const initial = { path, reports, week };
    let html = renderToString(h(App, { path, initial })).replaceAll("/" + image, city);
    html = slot(html, count + " 篇", "count");
    if (reports.length) {
      html = slot(html, option("2099-08"), "months");
      if (path === "/focus") {
        html = slot(slot(html, week.start, "start"), week.end, "end");
      }
      if (reports[0] === report) html = slot(html, row(true), "rows");
    }
    if (!html.includes(city) || html.includes("2099-08")) throw new Error("Incomplete Focus template");
    return html;
  }
  return {
    week: render("/focus", [report], "1 / 1"),
    archive: render("/focus/archive", [report], "1"),
    noMatches: render("/focus", [{ ...report, report_date: "2099-08-01" }], "0 / 1"),
    empty: render("/focus", [], "0 / 0"),
    month: option("{{year}}-{{month}}"),
    latest: slot(row(true), report.report_date, "date"),
    regular: slot(row(false), report.report_date, "date"),
    latestUntitled: slot(row(true, ""), report.report_date, "date"),
    regularUntitled: slot(row(false, ""), report.report_date, "date"),
  };
}

// Keep the template and the hashed assets in one atomically published shell.
// FastAPI fills the repeating rows from SQLite on each request.
const vite = await createServer({
  configFile: false,
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
});
try {
  const { default: App } = await vite.ssrLoadModule("/src/App.tsx");
  const { ArticleItem, PostTag } = await vite.ssrLoadModule("/src/pages/Home.tsx");
  const article = {
    id: "{{id}}", title: "{{title}}", summary: "{{summary}}", category: "{{category}}",
    created_at: "{{date}}", views: "{{views}}", author: "{{author}}", tags: ["{{tag}}"],
  };
  const tag = renderToString(h(PostTag, { tag: article.tags[0] }));
  const card = renderToString(h(ArticleItem, { article }));
  const render = articles => renderToString(h(App, { path: "/", initial: { path: "/", articles } }));
  const page = render([article]);
  if (!page.includes(card) || !card.includes(tag)) throw new Error("Home template slots not found");
  const templates = {
    page: page.replace(card, "{{articles}}"),
    card: card.replace(tag, "{{tags}}"),
    tag,
    empty: render([]),
    focus: await focusTemplates(vite, App),
  };

  const file = "dist/index.html";
  const html = await readFile(file, "utf8");
  const json = JSON.stringify(templates).replaceAll("<", "\\u003c");
  await writeFile(file, html.replace("</body>", () =>
    `<script type="application/json" id="home-template">${json}</script></body>`));
} finally {
  await vite.close();
}
