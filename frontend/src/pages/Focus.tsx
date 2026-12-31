import { useEffect, useState } from "react";
import { api } from "../api";
import type { FocusItem } from "../types";
import city from "../assets/focus-city.webp";

export default function Focus() {
  const [pages, setPages] = useState<FocusItem[]>();
  const [month, setMonth] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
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
  const hasRange = Boolean(start || end);
  const invalidRange = Boolean(start && end && start > end);
  const visible = pages?.filter(({ report_date: day }) =>
    day.startsWith(month) && (!start || day >= start) && (!end || day <= end)
  ) ?? [];

  function selectMonth(value: string) {
    setMonth(value);
    setStart("");
    setEnd("");
  }
  return (
    <div className="font-sans">
      <div className="mb-5 flex items-center gap-3 font-mono">
        <span className="text-lg text-accent">❯ FOCUS</span>
        <div className="h-px flex-1 bg-dark-700" />
        <span aria-live="polite" className="text-xs text-gray-400">
          {pages ? `${month || hasRange ? visible.length + " / " : ""}${pages.length} 篇` : "…"}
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
        <h2 className="mr-auto text-lg font-bold text-white">日期归档</h2>
        {!!months.length && <>
          <select aria-label="按月份筛选" value={hasRange ? "custom" : month} onChange={event => selectMonth(event.target.value)}
            className="h-11 rounded-lg border border-dark-600 bg-dark-900 px-3 text-sm text-gray-200 focus:border-accent">
            <option value="">全部月份</option>
            {hasRange && <option value="custom" disabled>自定义范围</option>}
            {months.map(value => <option key={value} value={value}>{value.replace("-", " 年 ")} 月</option>)}
          </select>
          <div role="group" aria-label="按日期范围筛选"
            className="grid w-full grid-cols-2 gap-2 max-lg:order-last text-sm text-gray-400 max-[360px]:grid-cols-1 lg:w-auto lg:gap-4">
            <label className="flex min-w-0 flex-col gap-1 lg:flex-row lg:items-center lg:gap-2">
              开始日期
              <input type="date" value={start} aria-invalid={invalidRange}
                onChange={event => { setMonth(""); setStart(event.target.value); }}
                className="h-11 min-w-0 rounded-lg border border-dark-600 bg-dark-900 px-2 text-gray-100 scheme-dark outline-none focus:border-accent aria-invalid:border-amber-400" />
            </label>
            <label className="flex min-w-0 flex-col gap-1 lg:flex-row lg:items-center lg:gap-2">
              结束日期
              <input type="date" value={end} aria-invalid={invalidRange}
                onChange={event => { setMonth(""); setEnd(event.target.value); }}
                className="h-11 min-w-0 rounded-lg border border-dark-600 bg-dark-900 px-2 text-gray-100 scheme-dark outline-none focus:border-accent aria-invalid:border-amber-400" />
            </label>
          </div>
          <button type="button" disabled={!month && !hasRange} onClick={() => selectMonth("")}
            className="cursor-pointer text-sm text-accent hover:underline disabled:cursor-default disabled:text-gray-500 disabled:no-underline">重置</button>
        </>}
      </div>
      {invalidRange && <p role="alert" className="mb-5 text-sm text-amber-300">结束日期不能早于开始日期。</p>}
      {!invalidRange && !!pages?.length && !visible.length && (
        <p role="status" className="border-t border-dark-700 py-12 text-center text-gray-400">所选日期范围内没有记录</p>
      )}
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
