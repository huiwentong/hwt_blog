import type { ToolItem } from "../types";
import motion from "../assets/covers/motion.webp";
import studio from "../assets/covers/studio.webp";
import link from "../assets/covers/link.webp";
import layers from "../assets/covers/layers.webp";
import play from "../assets/covers/play.webp";
import loop from "../assets/covers/loop.webp";

const covers = [motion, studio, link, layers, play, loop];

function coverFor(item: ToolItem) {
  if (/视觉包装|动效/i.test(item.name)) return motion;
  if (/美术|绘画|插画/.test(item.name)) return studio;
  if (/内部发包|循环|迭代/.test(item.name)) return loop;
  if (/外包|收发包/.test(item.name)) return link;
  if (/publish|发布|渲染/i.test(item.name)) return layers;
  if (/剪辑|视频|播放/.test(item.name)) return play;
  return covers[item.id % covers.length];
}

function posterText(name: string) {
  const [heading, detail] = name.split(/\s*(?:[｜|·]|\s-\s)\s*(.+)/s);
  if (detail && /(?:文化|公司|团队|工作室)$/.test(heading)) return [detail, heading];
  const product = heading.match(/^([\w.+-]{2,20})\s+(.{8,})$/s);
  if (product) {
    return [product[1], [product[2], detail].filter(Boolean).join(" · ")];
  }
  return [heading, detail];
}

export default function PagePoster({ item }: { item: ToolItem & { topic: string } }) {
  const [title, subtitle] = posterText(item.name);
  return (
    <a href={item.url} target="_blank" rel="noopener noreferrer" aria-label={`打开页面：${item.name}`}
      className="group relative isolate flex min-h-52 min-w-0 flex-col overflow-hidden rounded-2xl bg-dark-900 p-5 text-white ring-1 ring-inset ring-white/15 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent md:min-h-56 md:p-6">
      <img src={coverFor(item)} alt="" width="960" height="540" loading="lazy"
        style={{ filter: `hue-rotate(${item.id * 19 % 35 - 17}deg)` }}
        className="absolute inset-0 -z-20 size-full object-cover motion-safe:transition-transform motion-safe:duration-500 group-hover:scale-105 group-focus-visible:scale-105" />
      <div className="absolute inset-0 -z-10 bg-linear-to-t from-black/90 via-black/35 to-transparent" />
      <div className="flex items-center justify-between">
        <span className="flex min-w-0 items-center gap-2 pr-2 text-xs font-medium tracking-widest text-white/90 [overflow-wrap:anywhere]">
          <span className="size-1.5 rounded-full bg-current" />{item.topic}
        </span>
        <span className="grid size-9 shrink-0 place-items-center rounded-full border border-white/35 bg-black/30 backdrop-blur-md transition-colors group-hover:bg-white group-hover:text-black">
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M5 19 19 5M6 5h13v13" />
          </svg>
        </span>
      </div>
      <div className="mt-auto pt-14 [overflow-wrap:anywhere]">
        <h3 className="text-balance font-alibaba text-2xl font-bold leading-tight">
          {title}
          {subtitle && <span className="mt-1.5 block font-sans text-sm font-normal leading-5 text-white/85">{subtitle}</span>}
        </h3>
        {item.description && <p className="mt-2 text-sm leading-5 text-white/80">{item.description}</p>}
      </div>
    </a>
  );
}
