import { useState, useEffect } from "react";
import { toolsPage } from "../api/pageData";
import type { ToolItem } from "../types";

export default function Tool() {
  const [data, setTools] = useState<ToolItem[] | undefined>(toolsPage.read);
  const tools = data ?? [];
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    toolsPage.load().then(setTools).catch(() => setTools(prev => prev ?? []));
  }, []);

  const categories = [...new Set(tools.map((tool) => tool.category).filter(Boolean))].sort();
  const query = search.trim().toLowerCase();
  const filteredTools = tools.filter((tool) =>
    (!category || tool.category === category) &&
    (!query || [tool.name, tool.description, tool.category].some((field) =>
      field.toLowerCase().includes(query)
    ))
  );

  return (
    <div>
      <div className="flex items-center gap-3 mb-4 md:mb-8">
        <span className="text-accent font-mono text-lg">❯ TOOLS</span>
        <div className="flex-1 h-px bg-dark-700" />
        <span aria-live="polite" className="text-xs text-gray-400 font-mono">
          {(category || query) && `${filteredTools.length} / `}{data ? tools.length : "…"} tools
        </span>
      </div>

      <section className="mb-5">
        <p className="text-gray-500 font-mono text-xs leading-relaxed">
          &gt; 自己开发的一些小工具分享，每一个都经过精心打磨。
        </p>
      </section>

      <div className="flex flex-wrap items-center gap-4 mb-6 font-mono text-xs">
        <div role="group" aria-label="工具分类" className="filter-row flex flex-wrap gap-2 flex-auto">
          {["", ...categories].map((cat) => (
            <button
              key={cat}
              type="button"
              aria-pressed={category === cat}
              onClick={() => setCategory(cat)}
              className="cursor-pointer rounded border border-dark-600 px-3 py-2 text-gray-400 transition-colors hover:text-accent aria-pressed:border-accent aria-pressed:bg-accent/10 aria-pressed:text-accent"
            >
              {cat || "全部"}
            </button>
          ))}
        </div>
        <label className="max-md:order-first flex w-full md:w-80 items-center gap-2 rounded border border-dark-600 bg-dark-900 px-3 md:py-2 focus-within:border-accent transition-colors">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-gray-400">
            <circle cx="10" cy="10" r="7" />
            <path d="m15 15 6 6" />
          </svg>
          <input
            type="search"
            aria-label="搜索工具名称、描述或分类"
            placeholder="搜索工具名称、描述或分类"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="min-w-0 flex-1 bg-transparent text-gray-200 placeholder-gray-500 outline-none scheme-dark"
          />
        </label>
      </div>

      {!data ? (
        <div aria-busy="true" className="grid min-h-screen grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 9 }, (_, i) => (
            <div key={i} className="rounded-lg bg-dark-900 min-h-40" />
          ))}
        </div>
      ) : tools.length === 0 ? (
        <div className="text-center py-20">
          <div className="text-5xl mb-4 text-dark-600">?</div>
          <p className="text-gray-600 font-mono text-sm">// No tools shared yet.</p>
        </div>
      ) : filteredTools.length === 0 ? (
        <div className="text-center py-20 font-mono text-sm">
          <p className="text-gray-400">没有找到匹配的工具</p>
          <button
            type="button"
            className="mt-3 cursor-pointer text-accent hover:underline"
            onClick={() => {
              setCategory("");
              setSearch("");
            }}
          >
            清除筛选
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredTools.map((tool) => (
            <a
              key={tool.id}
              href={tool.url}
              target="_blank"
              rel="noopener noreferrer"
              className="terminal-card rounded-lg p-5 hover:border-accent transition-all group"
            >
              <div className="text-2xl mb-3">{tool.icon}</div>
              <h3 className="text-base md:text-sm font-bold text-gray-100 mb-2 font-mono group-hover:text-accent transition-colors">
                {tool.name}
              </h3>
              <p className="text-sm md:text-xs text-gray-500 font-mono leading-relaxed">
                {tool.description}
              </p>
              <div className="mt-3">
                <span className="text-xs px-2 py-0.5 rounded bg-dark-700 text-neon-blue font-mono">
                  {tool.category}
                </span>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
