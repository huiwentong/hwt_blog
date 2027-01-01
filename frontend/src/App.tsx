import { useState, useEffect, useRef, useLayoutEffect } from "react";
import { currentPath, matchPath, type InitialPage } from "./routes";
import { updateMetadata } from "./metadata";
import { api } from "./api";
import type { ArticleMeta, SiteInfo } from "./types";
import { toolsPage, mediaPage } from "./api/pageData";
import Navbar from "./components/Navbar";
import MusicPlayer from "./components/MusicPlayer";
import Home from "./pages/Home";
import beianIcon from "./assets/45bd15b41889aff0c91de802c6f86ef7.png";
import ArticleList from "./pages/ArticleList";
import ArticleDetail from "./pages/ArticleDetail";
import Focus from "./pages/Focus";
import Tool from "./pages/Tool";
import My from "./pages/My";
import About from "./pages/About";

function useSiteTraffic(route: string) {
  const [info, setInfo] = useState<SiteInfo | null>(null);
  const lastVisit = useRef<{ route: string; done: Promise<void> } | null>(null);

  useEffect(() => {
    // Reuse the same visit on StrictMode's effect replay. Queue fast navigations
    // so the browser receives its first visitor cookie before the next request.
    if (lastVisit.current?.route !== route) {
      const previous = lastVisit.current?.done ?? Promise.resolve();
      lastVisit.current = { route, done: previous.then(api.recordVisit).catch(() => {}) };
    }
    if (route !== "home") return;

    let active = true;
    const refresh = () => {
      if (!active) return;
      api.getSiteInfo().then(data => {
        if (active) setInfo(data);
      }).catch(() => {});
    };
    void lastVisit.current.done.then(refresh);
    window.addEventListener("focus", refresh);
    return () => {
      active = false;
      window.removeEventListener("focus", refresh);
    };
  }, [route]);

  return info;
}

function App(props: { path: string; initial?: InitialPage }) {
  const [{ path, initial }, setRoute] = useState(props);
  const route = matchPath(path);
  const page = route?.page;
  const siteInfo = useSiteTraffic(page === "home" ? "home" : path);
  const [homeArticles, setHomeArticles] = useState<ArticleMeta[] | null>(
    page === "home" ? initial?.articles ?? null : null,
  );

  useEffect(() => {
    void Promise.allSettled([toolsPage.load(), mediaPage.load()]);
    function sync() {
      const next = currentPath();
      setRoute(previous => previous.path === next ? previous : { path: next });
    }
    window.addEventListener("popstate", sync);
    window.addEventListener("hashchange", sync);
    return () => {
      window.removeEventListener("popstate", sync);
      window.removeEventListener("hashchange", sync);
    };
  }, []);

  useLayoutEffect(() => {
    if (page && page !== "article") updateMetadata(page);
  }, [page, path]);

  useEffect(() => {
    if (page !== "home") return;
    let active = true;
    api.getArticles(1, 100).then(({ items }) => {
      if (active) setHomeArticles(items);
    }).catch(() => {});
    return () => { active = false; };
  }, [page]);

  // Only handle ordinary clicks on known application routes. Keep native
  // browser behavior for new tabs, downloads, fragments and standalone reports.
  function followLink(event: React.MouseEvent) {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.altKey || event.shiftKey || !(event.target instanceof Element)) return;
    const link = event.target.closest<HTMLAnchorElement>("a[href]");
    if (!link || link.target || link.hasAttribute("download") || link.origin !== location.origin ||
        link.hash || link.search || !matchPath(link.pathname)) return;
    event.preventDefault();
    if (link.href !== location.href) {
      history.pushState(null, "", link.href);
      setRoute({ path: link.pathname });
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  const renderPage = () => {
    switch (page) {
      case "articles":
        return <ArticleList key={path} number={route?.number ?? 1} initialTotal={initial?.total}
          initialArticles={initial?.articles ?? (route?.number ? null : homeArticles)} />;
      case "article":
        return <ArticleDetail key={path} id={route!.id!} initial={initial} />;
      case "tool":
        return <Tool />;
      case "focus":
        return <Focus key={path} archive={path === "/focus/archive"} initial={initial?.reports} />;
      case "my":
        return <My />;
      case "about":
        return <About />;
      case "home":
        return <Home articles={homeArticles ?? []} siteInfo={siteInfo} />;
      default:
        return <p>页面不存在。<a href="/">返回首页</a></p>;
    }
  };

  return (
    <div className="scanlines min-h-screen flex flex-col" onClick={followLink}>
      <Navbar currentPage={page ?? "home"} />
      <MusicPlayer />
      <main className={page === "home" ? "flex-1 w-full" : "flex-1 w-full max-w-7xl mx-auto px-4 py-5 md:py-8"}>
        {renderPage()}
      </main>
      <footer className="border-t border-dark-500 bg-dark-900/80 px-3 py-4 text-center text-xs md:text-sm text-gray-300">
        惠文通的技术分享 HWT BLOG v1.0 — Built with
        React + FastAPI &nbsp;|&nbsp; <span className="text-accent">_</span>
        <div className="mt-2 flex flex-wrap justify-center items-center gap-2">
          <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer" className="text-gray-400 hover:text-accent transition-colors duration-200">
            京ICP备2026044069号-1
          </a>
          <span className="flex items-center gap-1">
            <img
              src={beianIcon}
              alt="公安备案图标"
              className="w-4 h-4"
            />
            <a href="https://beian.mps.gov.cn/#/query/webSearch" target="_blank" rel="noopener noreferrer" className="text-gray-400 hover:text-accent transition-colors duration-200">
              京公网安备11010502062039号
            </a>
          </span>
        </div>
      </footer>
    </div>
  );
}

export default App;
