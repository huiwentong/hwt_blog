import { useState, useEffect } from "react";
import { api } from "../api";
import type { ArticleMeta } from "../types";
import { listPath } from "../routes";
import ArticleCard from "../components/ArticleCard";

interface ArticleListProps {
  initialArticles: ArticleMeta[] | null;
  number: number;
  initialTotal?: number;
}

const PAGE_SIZE = 50;

function categoriesFor(items: ArticleMeta[]) {
  return [...new Set(items.map((item) => item.category))].sort();
}

export default function ArticleList({ initialArticles, number, initialTotal }: ArticleListProps) {
  const [articles, setArticles] = useState(() => initialArticles?.slice(0, PAGE_SIZE) ?? []);
  const [loading, setLoading] = useState(initialArticles === null);
  const [total, setTotal] = useState(initialTotal ?? initialArticles?.length ?? 0);
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [allCategories, setAllCategories] = useState(() => categoriesFor(articles));

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const { items, total } = await api.getArticles(category || search ? 1 : number, PAGE_SIZE, category || undefined, search || undefined);
        if (!active) return;
        setArticles(items);
        setTotal(total);
        if (!category && !search) setAllCategories(categoriesFor(items));
      } catch {
        // Keep the last successful list visible on network errors.
      } finally {
        if (active) setLoading(false);
      }
    };

    const timer = setTimeout(refresh, search ? 300 : 0);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [category, search, number]);

  const handleCategoryClick = (cat: string) => {
    setCategory(cat === category ? "" : cat);
  };

  return (
    <div>
      {/* Header */}
      <div className="flex items-center gap-3 mb-6">
        <span className="text-accent font-mono text-lg">❯ ARTICLES</span>
        <div className="flex-1 h-px bg-dark-700" />
        <span className="text-xs text-gray-600 font-mono">{articles.length} posts</span>
      </div>

      {/* Search bar */}
      <div className="mb-4">
        <div className="relative">
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-600 font-mono text-xs">$</span>
          <input
            type="text"
            placeholder="搜索标题、内容或标签"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full bg-dark-900 border border-dark-600 rounded pl-8 pr-12 py-2 text-xs font-mono text-gray-300 placeholder-gray-700 focus:outline-none focus:border-accent transition-colors"
          />
          {search && (
            <button
              onClick={() => setSearch("")}
              aria-label="清除搜索" className="absolute w-11 right-0 top-1/2 -translate-y-1/2 text-gray-600 hover:text-gray-400 text-xs"
            >
              x
            </button>
          )}
        </div>
      </div>

      {/* Category filter pills */}
      <div className="filter-row flex flex-wrap items-center gap-2 mb-6">
        <button aria-pressed={!category} className="md:hidden rounded border border-dark-600 px-3 aria-pressed:text-accent aria-pressed:border-accent" onClick={() => setCategory("")}>全部</button>
        {allCategories.map((cat) => (
          <button
            key={cat} aria-pressed={category === cat}
            onClick={() => handleCategoryClick(cat)}
            className={`px-2.5 py-1 text-[11px] font-mono rounded border transition-all ${
              category === cat
                ? "border-accent text-accent bg-accent/10"
                : "border-dark-600 text-gray-500 hover:border-dark-500 hover:text-gray-400"
            }`}
          >
            {cat}
          </button>
        ))}
        {category && (
          <button
            onClick={() => setCategory("")}
            className="hidden md:block text-[10px] text-gray-600 font-mono hover:text-gray-400 ml-1"
          >
            // clear
          </button>
        )}
      </div>

      {/* Article list */}
      {loading ? (
        <div className="text-center min-h-screen py-20">
          <div className="text-accent font-mono text-sm animate-pulse">$ loading...</div>
        </div>
      ) : articles.length === 0 ? (
        <div className="text-center py-20">
          <div className="text-5xl mb-4 text-dark-600">?</div>
          <p className="text-gray-600 font-mono text-sm">// No articles found</p>
        </div>
      ) : (
        <div className="relative md:pl-2">
          {articles.map((article, i) => (
            <ArticleCard
              key={article.id}
              article={article}
              index={i}
            />
          ))}
        </div>
      )}
      {!category && !search && total > PAGE_SIZE && (
        <nav aria-label="文章分页" className="flex items-center justify-between text-sm text-accent">
          {number > 1 && <a href={listPath(number - 1)}>← 上一页</a>}
          {number * PAGE_SIZE < total && <a className="ml-auto" href={listPath(number + 1)}>下一页 →</a>}
        </nav>
      )}
    </div>
  );
}
