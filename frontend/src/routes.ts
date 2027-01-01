import type { ArticleMeta, FocusItem } from "./types";

export const paths = {
  home: "/", articles: "/articles", focus: "/focus", tool: "/tools", my: "/my", about: "/about",
} as const;

export type Page = keyof typeof paths | "article";
export type InitialPage = {
  path: string;
  article?: ArticleMeta;
  adjacent?: Record<"next" | "prev", Pick<ArticleMeta, "id" | "title"> | null>;
  articles?: ArticleMeta[];
  total?: number;
  reports?: FocusItem[];
  week?: { start: string; end: string };
};

type Route = { page: Page; id?: number; number?: number };

export function matchPath(path: string): Route | undefined {
  if (path === "/focus/archive") return { page: "focus" };
  const article = /^\/articles\/([1-9]\d*)$/.exec(path);
  if (article) return { page: "article", id: Number(article[1]) };
  const list = /^\/articles\/page\/([1-9]\d*)$/.exec(path);
  if (list) return { page: "articles", number: Number(list[1]) };
  for (const [page, url] of Object.entries(paths)) {
    if (path === url) return { page: page as Page };
  }
}

export function listPath(number: number) {
  return number === 1 ? "/articles" : `/articles/page/${number}`;
}

export function currentPath() {
  if (location.pathname === "/" && location.hash === "#focus") {
    history.replaceState(null, "", paths.focus);
  }
  return location.pathname;
}
