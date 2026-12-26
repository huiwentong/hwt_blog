import { useState, useEffect } from "react";
import { api } from "./api";
import type { ArticleMeta } from "./types";
import { toolsPage, mediaPage } from "./api/pageData";
import Navbar from "./components/Navbar";
import MusicPlayer from "./components/MusicPlayer";
import Home from "./pages/Home";
import beianIcon from "./assets/45bd15b41889aff0c91de802c6f86ef7.png";
import ArticleList from "./pages/ArticleList";
import ArticleDetail from "./pages/ArticleDetail";
import Tool from "./pages/Tool";
import My from "./pages/My";
import About from "./pages/About";

export type Page = "home" | "articles" | "article" | "tool" | "my" | "about";

function App() {
  const [page, setPage] = useState<Page>("home");
  const [articleId, setArticleId] = useState<number | null>(null);

  useEffect(() => {
    void Promise.allSettled([toolsPage.load(), mediaPage.load()]);
    document.title = "惠文通的技术分享-博客空间";
  }, []);

  const [homeArticles, setHomeArticles] = useState<ArticleMeta[] | null>(null);

  useEffect(() => {
    if (page !== "home") return;
    let active = true;
    api.getArticles(1, 100).then(({ items }) => {
      if (active) setHomeArticles(items);
    }).catch(() => {});
    return () => { active = false; };
  }, [page]);

  const navigate = (p: Page, id?: number) => {
    setPage(p);
    if (id !== undefined) setArticleId(id);
    window.scrollTo(0, 0);
  };

  const renderPage = () => {
    switch (page) {
      case "home":
        return <Home articles={homeArticles ?? []} onNavigate={navigate} />;
      case "articles":
        return <ArticleList initialArticles={homeArticles} onNavigate={navigate} />;
      case "article":
        return articleId ? <ArticleDetail id={articleId} onBack={() => navigate("articles")} onNavigate={(p, id) => navigate(p as Page, id)} /> : <ArticleList initialArticles={homeArticles} onNavigate={navigate} />;
      case "tool":
        return <Tool />;
      case "my":
        return <My />;
      case "about":
        return <About />;
      default:
        return <Home articles={homeArticles ?? []} onNavigate={navigate} />;
    }
  };

  return (
    <div className="scanlines min-h-screen flex flex-col">
      <Navbar currentPage={page} onNavigate={navigate} />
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
