import type { Page } from "./routes";
import type { ArticleMeta } from "./types";

const sections = {
  home: ["惠文通的技术分享", "惠文通的技术文章、开发实践和社会关注。"],
  articles: ["文章中心", "浏览惠文通的技术文章与开发笔记。"],
  article: ["文章", "惠文通的技术文章与开发笔记。"],
  focus: ["社会关注", "按日记录，回看社会热点。"],
  tool: ["工具", "工具与项目分享"],
  my: ["个人空间", "音乐、照片与电影"],
  about: ["关于我", "惠文通的个人介绍"],
};

export function updateMetadata(page: Page, article?: ArticleMeta) {
  const canonical = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  const origin = canonical ? new URL(canonical.href).origin : location.origin;
  const path = location.pathname;
  const [name, text] = sections[page];
  const suffix = path === "/focus/archive" ? " · 日期归档"
    : path.startsWith("/articles/page/") ? ` · 第 ${path.split("/").pop()} 页` : "";
  const title = article ? `${article.title} — 惠文通的技术分享-博客空间` : `${name}${suffix} · HWT BLOG`;
  const description = (article ? article.summary || article.title : text).trim().replace(/\s+/g, " ").slice(0, 160);
  const url = origin + path;
  document.title = title;
  if (canonical) canonical.href = url;
  for (const [key, value] of Object.entries({
    description, "og:title": title, "og:description": description,
    "og:url": url, "og:type": article ? "article" : "website",
  })) {
    const attr = key.startsWith("og:") ? "property" : "name";
    const tag = document.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`);
    if (tag) tag.content = value;
  }

  document.getElementById("post-schema")?.remove();
  if (article) {
    const schema = document.createElement("script");
    schema.type = "application/ld+json";
    schema.id = "post-schema";
    schema.textContent = JSON.stringify({
      "@context": "https://schema.org", "@type": "BlogPosting",
      mainEntityOfPage: url, headline: article.title, description,
      author: { "@type": "Person", name: article.author || "惠文通" },
      datePublished: article.created_at + "Z", dateModified: article.updated_at + "Z",
    });
    document.head.append(schema);
  }
}
