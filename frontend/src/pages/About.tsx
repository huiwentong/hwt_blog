import { useState, useEffect } from "react";

const easterEgg = [
  "> init system...",
  "> loading identity matrix...",
  "> HWT core v1.0 detected.",
  "> ",
  '> 我是惠文通',
  '> 一个热爱代码、音乐、游戏与电影的PiplineTD&TA。',
  "> 我相信技术是表达思想的终极媒介。",
  "> 这个博客是我数字生活的剪影——",
  "> 每一行代码都是一首诗，每一段文字都是一次冒险。",
  "> 联系邮箱： 1120267329@qq.com",
  "> QQ号码： 1120267329",
  "> google邮箱： hwthuiwentong@gmail.com",
  "> B站账号： 墨霖菲菲 UID： 52236956",
  "> ",
  '> "The best way to predict the future is to invent it."',
  ">   — Alan Kay",
  "> ",
  "> SYSTEM SIGNATURE:",
  "> ┌──────────────────────────────┐",
  "> │  HWT_BLOG / v1.0           │",
  "> │  ARCH: x64_dark              │",
  "> │  STATUS: ONLINE              │",
  "> │  UPTIME: ∞                   │",
  "> └──────────────────────────────┘",
  "> ",
  "> $ shutdown --easter-egg",
];

export default function About() {
  const [lineIndex, setLineIndex] = useState(0);
  const isComplete = lineIndex >= easterEgg.length;

  useEffect(() => {
    if (isComplete) return;
    const timer = setTimeout(() => setLineIndex(i => i + 1), 200);
    return () => clearTimeout(timer);
  }, [isComplete, lineIndex]);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <span className="text-accent font-mono text-lg">❯ ABOUT</span>
        <div className="flex-1 h-px bg-dark-700" />
      </div>

      <div className="mb-6 terminal-card rounded-lg p-4">
        <p className="text-xs text-gray-500 font-mono">
          {isComplete ? "$ system_boot_sequence complete" : "$ system_boot_sequence initiated..."}
          <span className={isComplete ? "invisible" : "animate-pulse text-accent"}> _</span>
        </p>
      </div>

      <div className="terminal-card rounded-lg p-4 md:p-8 min-h-[300px]">
        <div className="text-sm text-gray-400 font-mono leading-relaxed whitespace-pre-wrap">
          {easterEgg.map((line, i) => (
            <div key={i} className={line.includes("─") || line.includes("│") ? "relative text-xs" : "relative"}>
              <span className={i >= lineIndex ? "invisible" : line.startsWith('> "') ? "text-neon-purple" : /HWT|STATUS|ARCH|UPTIME/.test(line) ? "text-accent" : ""}>
                {line}
              </span>
              {i === lineIndex && (
                <span className="absolute left-0 top-0 animate-pulse text-accent">▌</span>
              )}
            </div>
          ))}
        </div>

        <div className={isComplete ? "" : "invisible"}>
          <div className="mt-8 pt-4 border-t border-dark-700">
            <button
              onClick={() => setLineIndex(0)}
              className="text-xs font-mono text-gray-500 hover:text-accent transition-colors"
            >
              $ reboot_sequence()
            </button>
            <p className="text-xs text-gray-600 font-mono mt-4">
              © 2026 HWT BLOG — Made with ❤ and lots of caffeine.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
