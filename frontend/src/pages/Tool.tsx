import PagePoster from "./PagePoster";
import { useEffect, useState } from "react";
import { toolsPage } from "../api/pageData";
import type { ToolItem } from "../types";
import { catalogItem, sections } from "./toolCatalog";

type Section = typeof sections[number];

function ToolCard({ item, section }: { item: ReturnType<typeof catalogItem>; section: Section }) {
  if (section.id === "page") return <PagePoster item={item} />;
  const repo = section.id === "repo" || section.id === "git";
  return (
    <a href={item.url} target="_blank" rel="noopener noreferrer"
      className={`group relative flex min-w-0 flex-col overflow-hidden rounded-xl border border-dark-600 p-5 transition-colors hover:border-current focus-visible:outline-current [overflow-wrap:anywhere] ${
        repo ? "bg-dark-900 text-neon-purple" : "bg-dark-900 text-accent"
      }`}>
      <div className="flex items-center gap-2 text-xs">
        <span aria-hidden="true" className="font-mono">{repo ? "</>" : item.icon}</span>
        <span className="rounded bg-current/10 px-2 py-1">{item.topic}</span>
      </div>
      <h3 className="mt-3 font-mono text-base font-bold text-gray-100 group-hover:text-inherit">
        {item.name}
      </h3>
      {item.description && <p className="mt-2 mb-1 text-sm leading-6 text-gray-400">{item.description}</p>}
      <div className="mt-auto flex items-center justify-between gap-3 pt-5 text-xs">
        <span className="truncate font-mono text-gray-400" title={item.source}>{item.source}</span>
        <span className="shrink-0">{section.action} <span aria-hidden="true">↗</span></span>
      </div>
    </a>
  );
}

export default function Tool() {
  const [data, setTools] = useState<ToolItem[] | undefined>(toolsPage.read);
  const [failed, setFailed] = useState(false);
  const [kind, setKind] = useState("");
  const [topic, setTopic] = useState("");
  const [search, setSearch] = useState("");

  function load() {
    setFailed(false);
    toolsPage.load(true).then(result => {
      const latest = result.map(catalogItem);
      setKind(value => latest.some(item => item.kind === value) ? value : "");
      setTopic(value => latest.some(item => item.topic === value) ? value : "");
      setTools(result);
    }).catch(() => setFailed(true));
  }
  useEffect(() => {
    load();
    function refreshVisible() {
      if (!document.hidden) load();
    }
    const timer = window.setInterval(refreshVisible, 30_000);
    window.addEventListener("focus", refreshVisible);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refreshVisible);
    };
  }, []);

  function reset() {
    setKind("");
    setTopic("");
    setSearch("");
  }

  const items = (data ?? []).map(catalogItem);
  const topics = [...new Set(items.map(item => item.topic))];
  const query = search.trim().toLowerCase();
  const matches = items.filter(item => (!topic || item.topic === topic) && item.keywords.includes(query));
  const groups = sections.filter(section => items.some(item => item.kind === section.id))
    .map(section => ({ ...section, items: matches.filter(item => item.kind === section.id) }));
  const visible = groups.filter(group => (!kind || group.id === kind) && group.items.length);
  const count = visible.reduce((sum, group) => sum + group.items.length, 0);

  return (
    <div>
      <div className="flex items-center gap-3 font-mono">
        <span className="text-accent text-lg">❯ TOOLS</span>
        <div className="flex-1 h-px bg-dark-700" />
        <span aria-live="polite" className="text-xs text-gray-400">
          {data && `${count} / ${items.length} 项`}
        </span>
      </div>
      <div className="mt-4 mb-5 flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl md:text-3xl font-bold text-gray-100">工具与项目</h1>
        <label className="flex w-full md:w-80 items-center gap-2 rounded-lg border border-dark-600 bg-dark-900 px-3 md:py-2 focus-within:border-accent">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-gray-400">
            <circle cx="10" cy="10" r="7" /><path d="m15 15 6 6" />
          </svg>
          <input type="search" aria-label="搜索工具与项目" placeholder="搜索名称、简介、主题或仓库地址"
            value={search} onChange={event => setSearch(event.target.value)}
            className="min-w-0 flex-1 bg-transparent text-sm text-gray-200 placeholder-gray-400 outline-none scheme-dark" />
        </label>
        <select aria-label="按主题筛选" value={topic} onChange={event => setTopic(event.target.value)}
          className="min-w-0 max-w-full md:max-w-56 rounded-lg border border-dark-600 bg-dark-900 p-2 text-sm text-gray-200 max-md:h-11 max-md:flex-1">
          <option value="">全部主题</option>
          {topics.map(value => <option key={value}>{value}</option>)}
        </select>
        {(kind || topic || search) && <button type="button" onClick={reset} className="cursor-pointer text-sm text-accent hover:underline">清除筛选</button>}
      </div>
      <div role="group" aria-label="内容类型" className="filter-row flex gap-5 border-b border-dark-700 text-sm">
        {[{ id: "", label: "全部", items: matches }, ...groups].map(group => (
          <button key={group.id} type="button" aria-pressed={kind === group.id} onClick={() => setKind(group.id)}
            className="cursor-pointer border-b-2 border-transparent py-3 text-gray-400 hover:text-gray-100 aria-pressed:border-accent aria-pressed:text-accent">
            {group.label} <span className="font-mono text-xs">{group.items.length}</span>
          </button>
        ))}
      </div>
      {failed && <p role="alert" className="py-6 text-gray-400">加载失败，<button className="cursor-pointer text-accent" onClick={load}>重新加载</button></p>}
      {!data ? (!failed && <div aria-busy="true" className="mt-6 grid md:grid-cols-3 gap-4">
        {Array.from({ length: 6 }, (_, i) => <div key={i} className="rounded-xl bg-dark-900 min-h-40" />)}
      </div>) : !count ? (
        <p className="py-20 text-center text-gray-400">{items.length ? "没有匹配的项目，请调整或清除筛选条件。" : "暂时没有发布工具或项目。"}</p>
      ) : visible.map(section => (
        <section key={section.id} className="mt-7 mb-10">
          <h2 className="mb-4 flex items-center gap-3 text-lg font-bold text-gray-100">
            {section.label}
            <span className="text-sm font-normal text-gray-400">{section.items.length} 项</span>
          </h2>
          <div className={`grid gap-4 md:grid-cols-2 ${section.id === "page" ? "lg:grid-cols-3" : ""}`}>
            {section.items.map(item => <ToolCard key={item.id} item={item} section={section} />)}
          </div>
        </section>
      ))}
    </div>
  );
}
