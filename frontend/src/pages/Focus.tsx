import { useEffect, useState } from "react";
import { api } from "../api";
import type { FocusItem } from "../types";

function Radar() {
  return (
    <svg viewBox="0 0 560 180" aria-hidden="true" fill="none" stroke="currentColor"
      className="pointer-events-none absolute right-[-100px] md:right-0 top-1/2 h-[180px] -translate-y-1/2 text-accent opacity-50 md:opacity-90">
      <defs>
        <pattern id="focus-grid" width="16" height="16" patternUnits="userSpaceOnUse">
          <circle cx="8" cy="8" r="0.8" fill="currentColor" stroke="none" />
        </pattern>
        <linearGradient id="focus-beam" x1="0" y1="1" x2="0" y2="0">
          <stop stopColor="currentColor" stopOpacity="0" />
          <stop offset="1" stopColor="currentColor" stopOpacity=".5" />
        </linearGradient>
      </defs>
      <rect x="0" width="560" height="180" fill="url(#focus-grid)" stroke="none" opacity=".36" />
      <g transform="translate(360 90)">
        {[30, 62, 94, 126, 158].map(r => <circle key={r} r={r} opacity=".25" />)}
        <circle r="114" strokeDasharray="1 7" strokeWidth="5" opacity=".65" />
        <path d="M-360 0H200M0-90V90M-90-90L90 90M90-90L-90 90" opacity=".24" />
        <g className="motion-safe:animate-[spin_12s_linear_infinite]">
          <path d="M0 0H126A126 126 0 0 1 89 89Z" stroke="none" fill="url(#focus-beam)" />
          <path d="M0 0H126" />
        </g>
        {[[0, 0], [-72, 33], [45, -42], [90, 24], [-116, -48]].map(([x,y]) => (
          <g key={x} transform={`translate(${x} ${y})`}>
            <circle r="3" fill="currentColor" />
            <circle r="8" opacity=".45" />
          </g>
        ))}
      </g>
    </svg>
  );
}

export default function Focus() {
  const [pages, setPages] = useState<FocusItem[]>();
  const [month, setMonth] = useState("");
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    let pending = false;
    async function load() {
      if (pending || document.hidden) return;
      pending = true;
      try {
        const data = await api.getFocus();
        if (!active) return;
        setPages(data);
        setMonth(value => data.some(item => item.report_date.startsWith(value)) ? value : "");
        setFailed(false);
      } catch {
        if (active) setFailed(true);
      } finally {
        pending = false;
      }
    }
    void load();
    const timer = window.setInterval(load, 30000);
    window.addEventListener("focus", load);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener("focus", load);
    };
  }, [retry]);

  const months = [...new Set(pages?.map(page => page.report_date.slice(0, 7)))];
  const visible = pages?.filter(item => item.report_date.startsWith(month)) ?? [];
  return (
    <div className="font-sans">
      <div className="mb-5 flex items-center gap-3 font-mono">
        <span className="text-lg text-accent">❯ FOCUS</span>
        <div className="h-px flex-1 bg-dark-700" />
        <span className="text-xs text-gray-400">{pages ? `${pages.length} 篇` : "…"}</span>
      </div>
      <header className="relative isolate overflow-hidden rounded-2xl border border-accent/20 bg-linear-to-r from-dark-900 to-[#07231c] px-6 py-9 md:px-10 md:py-12">
        <Radar />
        <h1 className="relative text-3xl font-black tracking-wider text-white md:text-5xl">
          社会<span className="text-accent">关注</span>
        </h1>
        <p className="relative mt-3 text-sm text-gray-300">按日记录，回看社会热点</p>
      </header>
      <div className="mt-8 mb-4 flex items-center justify-between">
        <h2 className="text-lg font-bold text-white">日期归档</h2>
        {!!months.length && <select aria-label="按月份筛选" value={month} onChange={event => setMonth(event.target.value)}
          className="h-11 rounded-lg border border-dark-600 bg-dark-900 px-3 text-sm text-gray-200">
          <option value="">全部月份</option>
          {months.map(value => <option key={value} value={value}>{value.replace("-", " 年 ")} 月</option>)}
        </select>}
      </div>
      {failed && <p role="alert" className="py-6 text-gray-400">更新失败，<button className="cursor-pointer text-accent" onClick={() => setRetry(n => n + 1)}>重新加载</button></p>}
      {!pages && !failed && <p role="status" className="py-8 text-gray-400">正在加载…</p>}
      {!failed && pages?.length === 0 && <p className="border-t border-dark-700 py-12 text-center text-gray-400">暂时没有发布社会关注页面</p>}
      <ol className="ml-2 border-l border-dark-600">
        {visible.map(page => (
          <li key={page.id} className="relative pb-4 pl-5 md:pl-8">
            <a href={`/api/focus/${page.id}`} target="_blank" rel="noopener noreferrer"
              className="group flex items-center gap-3 rounded-xl border border-dark-600 bg-dark-900 p-5 transition-colors hover:border-accent/70 focus-visible:outline-accent md:gap-6 md:px-7">
              <span aria-hidden="true" className="absolute -left-1.5 size-3 rounded-full border-2 border-dark-950 bg-accent ring-1 ring-accent/40" />
              <div className="min-w-0 flex-1 items-center gap-5 md:flex">
                <h3 className="flex shrink-0 items-center gap-3">
                  <time dateTime={page.report_date} className="font-mono text-xl font-bold text-white group-hover:text-accent md:text-2xl">{page.report_date}</time>
                  {page.id === pages?.[0]?.id && <span className="rounded bg-accent/10 px-2 py-1 text-xs text-accent">最新</span>}
                </h3>
                {page.title && <p className="mt-2 text-sm text-gray-300 md:mt-0 md:text-base">{page.title}</p>}
              </div>
              <span aria-hidden="true" className="text-xl text-accent motion-safe:transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5">↗</span>
            </a>
          </li>
        ))}
      </ol>
    </div>
  );
}
