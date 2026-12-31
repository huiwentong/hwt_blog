import PagePoster from "./PagePoster";
import ToolTitle from "./ToolTitle";
import { useEffect, useRef, useState } from "react";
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
  const searchInput = useRef<HTMLInputElement>(null);
  const results = useRef<HTMLDivElement>(null);
  const lastPick = useRef<HTMLAnchorElement | null>(null);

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
    function focusSearch(event: KeyboardEvent) {
      if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
      if (event.target instanceof HTMLElement && (event.target.isContentEditable ||
        event.target.closest("input, textarea, select"))) return;
      event.preventDefault();
      searchInput.current?.focus();
    }
    window.addEventListener("keydown", focusSearch);
    window.addEventListener("focus", refreshVisible);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("keydown", focusSearch);
      window.removeEventListener("focus", refreshVisible);
    };
  }, []);

  function surprise() {
    const cards = Array.from(results.current?.querySelectorAll<HTMLAnchorElement>("section a") ?? []);
    const choices = cards.length > 1 ? cards.filter(card => card !== lastPick.current) : cards;
    const card = choices[Math.floor(Math.random() * choices.length)];
    if (!card) return;
    lastPick.current = card;
    card.focus({ preventScroll: true });
    card.scrollIntoView({
      block: "center",
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }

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
    <div ref={results} className="font-sans [&_section_a:focus]:outline-2 [&_section_a:focus]:outline-offset-4 [&_section_a:focus]:outline-accent">
      <div className="flex min-h-11 items-center gap-3 font-mono lg:min-h-7">
        <span className="text-accent text-lg">❯ TOOLS</span>
        <div className="flex-1 h-px bg-dark-700" />
        {(kind || topic || search) && (
          <button type="button" onClick={reset} className="cursor-pointer font-sans text-sm text-accent hover:underline">
            清除筛选
          </button>
        )}
        <span aria-live="polite" className="text-xs text-gray-400">
          {data && `${count} / ${items.length} 项`}
        </span>
      </div>
      <div className="mt-4 mb-4 grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 lg:grid-cols-[1fr_20rem_auto_auto]">
        <ToolTitle />
        <button type="button" onClick={surprise} disabled={!count}
          title="从当前结果中随机定位一个项目"
          className="group flex h-11 items-center justify-center gap-2 rounded-lg border border-accent/30 bg-accent/5 px-3 text-sm font-semibold text-accent transition-colors enabled:cursor-pointer enabled:hover:bg-accent enabled:hover:text-black disabled:opacity-40 lg:col-start-4 lg:row-start-1">
          <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="currentColor"
            className="-rotate-12 motion-safe:transition-transform motion-safe:duration-300 group-hover:rotate-12 group-active:rotate-90">
            <rect x="2" y="2" width="20" height="20" rx="5" stroke="currentColor" strokeWidth="2" fill="none" />
            <circle cx="7" cy="7" r="1.6" /><circle cx="17" cy="7" r="1.6" />
            <circle cx="12" cy="12" r="1.6" />
            <circle cx="7" cy="17" r="1.6" /><circle cx="17" cy="17" r="1.6" />
          </svg>
          随机看看
        </button>
        <label className="flex h-11 min-w-0 items-center gap-2 rounded-lg border border-dark-600 bg-dark-900 px-3 transition-colors focus-within:border-accent focus-within:bg-accent/5">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-gray-400">
            <circle cx="10" cy="10" r="7" /><path d="m15 15 6 6" />
          </svg>
          <input ref={searchInput} type="search" aria-label="搜索工具与项目" aria-keyshortcuts="/" placeholder="搜索项目"
            value={search} onChange={event => setSearch(event.target.value)}
            onKeyDown={event => {
              if (event.key === "Escape" && !event.nativeEvent.isComposing) {
                event.preventDefault();
                if (search) setSearch("");
                else event.currentTarget.blur();
              }
            }}
            className="min-w-0 flex-1 bg-transparent text-sm text-gray-200 placeholder-gray-400 outline-none scheme-dark" />
          {!search && <kbd className="hidden rounded border border-dark-600 px-1.5 font-mono text-xs text-gray-400 md:block">/</kbd>}
        </label>
        <select aria-label="按主题筛选" value={topic} onChange={event => setTopic(event.target.value)}
          className="h-11 min-w-0 max-w-28 cursor-pointer truncate rounded-lg border border-dark-600 bg-dark-900 px-2 text-sm text-gray-200 md:max-w-48">
          <option value="">全部主题</option>
          {topics.map(value => <option key={value}>{value}</option>)}
        </select>
      </div>
      <div role="group" aria-label="内容类型" className="filter-row flex gap-5 border-b border-dark-700 text-sm">
        {[{ id: "", label: "全部", items: matches }, ...groups].map(group => (
          <button key={group.id} type="button" aria-pressed={kind === group.id} onClick={() => setKind(group.id)}
            className="flex cursor-pointer items-center gap-2 border-b-2 border-transparent py-3 font-medium text-gray-400 transition-colors hover:text-gray-100 aria-pressed:border-accent aria-pressed:text-accent">
            {group.label} <span className="rounded bg-current/10 px-1.5 font-mono text-xs leading-5">{group.items.length}</span>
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
