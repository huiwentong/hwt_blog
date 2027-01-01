import { readFile, writeFile } from "node:fs/promises";
import { createElement as h } from "react";
import { renderToString } from "react-dom/server";
import { createServer } from "vite";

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
  };

  const file = "dist/index.html";
  const html = await readFile(file, "utf8");
  const json = JSON.stringify(templates).replaceAll("<", "\\u003c");
  await writeFile(file, html.replace("</body>", () =>
    `<script type="application/json" id="home-template">${json}</script></body>`));
} finally {
  await vite.close();
}
