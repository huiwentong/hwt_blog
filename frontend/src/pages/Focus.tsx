import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import ViewIcon from "../components/ViewIcon";
import type { FocusItem } from "../types";
import city from "../assets/focus-city.webp";

function localDay(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function recentWeek() {
  const today = new Date();
  const first = new Date(today);
  first.setDate(first.getDate() - 6);
  return { start: localDay(first), end: localDay(today) };
}

export function MonthOption({ value }: { value: string }) {
  return <option value={value}>{value.replace("-", " 年 ")} 月</option>;
}

export function FocusRow({ page, latest, refreshAfterOpen }: {
  page: FocusItem;
  latest: boolean;
  refreshAfterOpen: () => void;
}) {
  return (
    <li className="relative pb-4 pl-5 md:pl-8">
      <a href={`/focus/${page.id}`} target="_blank" rel="noopener noreferrer"
        onClick={refreshAfterOpen} onAuxClick={event => { if (event.button === 1) refreshAfterOpen(); }}
        className="group flex flex-wrap items-center justify-end gap-3 rounded-xl border border-dark-600 bg-dark-900 p-5 transition-colors hover:border-accent/70 focus-visible:outline-accent md:flex-nowrap md:gap-6 md:px-7">
        <span aria-hidden="true" className="absolute -left-1.5 size-3 rounded-full border-2 border-dark-950 bg-accent ring-1 ring-accent/40" />
        <div className="w-full min-w-0 items-center gap-5 md:flex md:flex-1">
          <h3 className="flex shrink-0 items-center gap-3">
            <time dateTime={page.report_date} className="font-mono text-xl font-bold text-white group-hover:text-accent md:text-2xl">{page.report_date}</time>
            {latest && <span className="rounded bg-accent/10 px-2 py-1 text-xs text-accent">最新</span>}
          </h3>
          {page.title && <p className="mt-2 text-sm text-gray-300 md:mt-0 md:text-base">{page.title}</p>}
        </div>
        <span className="inline-flex shrink-0 items-center gap-1.5 text-sm text-gray-400">
          <ViewIcon />
          浏览 <span className="font-mono tabular-nums text-gray-200">{page.views?.toLocaleString("zh-CN") ?? "—"}</span> 次
        </span>
        <span aria-hidden="true" className="text-xl text-accent motion-safe:transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5">↗</span>
      </a>
    </li>
  );
}

export default function Focus({ archive, initial, initialWeek }: {
  archive: boolean;
  initial?: FocusItem[];
  initialWeek?: ReturnType<typeof recentWeek>;
}) {
  const [pages, setPages] = useState<FocusItem[] | undefined>(initial);
  const [preset, setPreset] = useState(archive ? "" : "week");
  const [custom, setCustom] = useState({ start: "", end: "" });
  const [failed, setFailed] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const afterOpen = useRef<number | undefined>(undefined);

  function refreshAfterOpen() {
    // A background tab may open without the archive losing focus.
    window.clearTimeout(afterOpen.current);
    afterOpen.current = window.setTimeout(() => setRefresh(n => n + 1), 1000);
  }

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
        setPreset(value => value === "week" || value === "custom" ||
          data.some(item => item.report_date.startsWith(value)) ? value : "");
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
    document.addEventListener("visibilitychange", load);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.clearTimeout(afterOpen.current);
      window.removeEventListener("focus", load);
      document.removeEventListener("visibilitychange", load);
    };
  }, [refresh]);

  const months = [...new Set(pages?.map(page => page.report_date.slice(0, 7)))];
  const month = preset === "week" || preset === "custom" ? "" : preset;
  // Hydrate the exact date range served by FastAPI, even across midnight.
  // Once the report data refreshes, resume the browser's rolling week.
  const week = pages === initial && initialWeek ? initialWeek : recentWeek();
  const { start, end } = preset === "week" ? week : custom;
  const invalidRange = Boolean(start && end && start > end);
  const visible = pages?.filter(({ report_date: day }) =>
    day.startsWith(month) && (!start || day >= start) && (!end || day <= end)
  ) ?? [];

  function selectPreset(value: string) {
    setPreset(value);
    setCustom({ start: "", end: "" });
  }

  function changeRange(start: string, end: string) {
    setPreset(start || end ? "custom" : "");
    setCustom({ start, end });
  }
  return (
    <div className="font-sans">
      <div className="mb-5 flex items-center gap-3 font-mono">
        <span className="text-lg text-accent">❯ FOCUS</span>
        <div className="h-px flex-1 bg-dark-700" />
        <span aria-live="polite" className="text-xs text-gray-400">
          {pages ? `${preset ? visible.length + " / " : ""}${pages.length} 篇` : "…"}
        </span>
      </div>
      <header className="relative isolate overflow-hidden rounded-2xl border border-white/10 bg-dark-900 px-6 py-9 md:px-10 md:py-12">
        <img src={city} alt="" fetchPriority="high"
          className="absolute inset-0 size-full object-cover object-[80%_52%]" />
        <div className="absolute inset-0 bg-linear-to-r from-dark-950/90 via-dark-950/45 to-transparent md:via-dark-950/10" />
        <h1 className="relative text-3xl font-black tracking-wider text-white md:text-5xl">
          社会<span className="text-accent">关注</span>
        </h1>
        <p className="relative mt-3 text-sm text-gray-300">按日记录，回看社会热点</p>
      </header>
      <div className="mt-8 mb-4 flex flex-wrap items-center gap-3">
        <h2 className="mr-auto text-lg font-bold text-white"><a href="/focus/archive" title="查看全部月份">日期归档</a></h2>
        {!!months.length && <>
          <select aria-label="按日期筛选" value={preset} onChange={event => selectPreset(event.target.value)}
            className="h-11 rounded-lg border border-dark-600 bg-dark-900 px-3 text-sm text-gray-200 focus:border-accent">
            <option value="week">最近一周</option>
            <option value="">全部月份</option>
            {preset === "custom" && <option value="custom" disabled>自定义范围</option>}
            {months.map(value => <MonthOption key={value} value={value} />)}
          </select>
          <div role="group" aria-label="按日期范围筛选"
            className="grid w-full grid-cols-2 gap-2 max-lg:order-last text-sm text-gray-400 max-[360px]:grid-cols-1 lg:w-auto lg:gap-4">
            <label className="flex min-w-0 flex-col gap-1 lg:flex-row lg:items-center lg:gap-2">
              开始日期
              <input type="date" value={start} aria-invalid={invalidRange}
                onChange={event => changeRange(event.target.value, end)}
                className="h-11 min-w-0 rounded-lg border border-dark-600 bg-dark-900 px-2 text-gray-100 scheme-dark outline-none focus:border-accent aria-invalid:border-amber-400" />
            </label>
            <label className="flex min-w-0 flex-col gap-1 lg:flex-row lg:items-center lg:gap-2">
              结束日期
              <input type="date" value={end} aria-invalid={invalidRange}
                onChange={event => changeRange(start, event.target.value)}
                className="h-11 min-w-0 rounded-lg border border-dark-600 bg-dark-900 px-2 text-gray-100 scheme-dark outline-none focus:border-accent aria-invalid:border-amber-400" />
            </label>
          </div>
          <button type="button" disabled={preset === "week"} onClick={() => selectPreset("week")}
            className="cursor-pointer text-sm text-accent hover:underline disabled:cursor-default disabled:text-gray-500 disabled:no-underline">重置</button>
        </>}
      </div>
      {invalidRange && <p role="alert" className="mb-5 text-sm text-amber-300">结束日期不能早于开始日期。</p>}
      {!invalidRange && !!pages?.length && !visible.length && (
        <p role="status" className="border-t border-dark-700 py-12 text-center text-gray-400">所选日期范围内没有记录</p>
      )}
      {failed && <p role="alert" className="py-6 text-gray-400">更新失败，<button className="cursor-pointer text-accent" onClick={() => setRefresh(n => n + 1)}>重新加载</button></p>}
      {!pages && !failed && <p role="status" className="py-8 text-gray-400">正在加载…</p>}
      {!failed && pages?.length === 0 && <p className="border-t border-dark-700 py-12 text-center text-gray-400">暂时没有发布社会关注页面</p>}
      <ol className="ml-2 border-l border-dark-600">
        {visible.map(page => (
          <FocusRow key={page.id} page={page} latest={page.id === pages?.[0]?.id}
            refreshAfterOpen={refreshAfterOpen} />
        ))}
      </ol>
    </div>
  );
}
