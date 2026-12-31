import type { Page } from "../App";

interface NavbarProps {
  currentPage: Page;
  onNavigate: (page: Page) => void;
}

const navItems = [
  { key: "home", label: "HOME", title: "首页", path: "M3 10 12 3l9 7v11h-6v-7H9v7H3Z" },
  { key: "articles", label: "ARTICLE", title: "文章", path: "M5 3h14v18H5z M9 8h6M9 12h6M9 16h4" },
  { key: "tool", label: "TOOL", title: "工具", path: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M17.5 14v7M14 17.5h7" },
  { key: "focus", label: "FOCUS", title: "关注", path: "M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0" },
  { key: "my", label: "MY", title: "空间", path: "M3 4h18v16H3z M3 17l6-6 4 4 3-3 5 5 M16 8h.1" },
  { key: "about", label: "ABOUT", title: "关于", path: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21a8 7 0 0 1 16 0" },
] as const;

const LOGO_STYLES = `
@keyframes logo-bounce {
  0%, 100% { transform: translateY(0) scaleY(1) scaleX(1); }
  15% { transform: translateY(-4px) scaleY(0.8) scaleX(1.2); }
  30% { transform: translateY(0) scaleY(1.1) scaleX(0.9); }
  45% { transform: translateY(-2px) scaleY(0.95) scaleX(1.05); }
  60% { transform: translateY(0) scaleY(1) scaleX(1); }
}
@keyframes logo-click {
  0% { transform: scale(1); }
  15% { transform: scale(0.8) rotate(-3deg); }
  30% { transform: scale(1.2) rotate(2deg); }
  50% { transform: scale(0.9) rotate(-1deg); }
  70% { transform: scale(1.05); }
  100% { transform: scale(1) rotate(0deg); }
}
@keyframes logo-glow {
  0%, 100% { filter: brightness(1) drop-shadow(0 0 0px rgba(0, 255, 255, 0)); }
  50% { filter: brightness(1.3) drop-shadow(0 0 8px rgba(0, 255, 255, 0.4)); }
}
.animate-logo-bounce { animation: logo-bounce 2.5s ease-in-out infinite; }
.animate-logo-click { animation: logo-click 0.5s cubic-bezier(0.68, -0.55, 0.27, 1.55) forwards; }
.animate-logo-glow { animation: logo-glow 3s ease-in-out infinite; }
`;

export default function Navbar({ currentPage, onNavigate }: NavbarProps) {
  const activePage = currentPage === "article" ? "articles" : currentPage;

  const handleLogoClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    const btn = e.currentTarget;
    btn.classList.remove("animate-logo-click");
    void btn.offsetWidth;
    btn.classList.add("animate-logo-click");
    onNavigate("home");
  };

  return (
    <>
      <style>{LOGO_STYLES}</style>
      <header className="sticky top-0 z-50 bg-dark-950/90 md:backdrop-blur-md max-md:bg-dark-950 border-b border-dark-700">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          {/* Logo */}
          <button
            onClick={handleLogoClick}
            className="group relative flex items-center gap-2 font-bold tracking-widest"
          >
            {/* Background glow on hover */}
            <span className="absolute inset-0 rounded-lg opacity-0 group-hover:opacity-100 transition-all duration-500 bg-gradient-to-r from-accent/15 via-transparent to-neon-blue/15 blur-xl scale-110 group-hover:scale-125" />

            {/* Animated glow ring */}
            <span className="absolute -inset-2 rounded-xl border border-accent/0 group-hover:border-accent/20 transition-all duration-500 group-hover:animate-logo-glow" />

            {/* HWT letters with individual Q-bounce */}
            <span className="relative text-xl text-accent inline-flex gap-0.5">
              {"HWT".split("").map((letter, i) => (
                <span
                  key={i}
                  className="inline-block animate-logo-bounce hover:scale-[1.4] hover:text-white transition-all duration-200 cursor-pointer"
                  style={{ animationDelay: `${i * 0.2}s` }}
                >
                  {letter}
                </span>
              ))}
            </span>

            {/* v1.0 badge */}
            <span className="relative text-[10px] text-gray-500 border border-dark-600 px-1.5 py-0.5 rounded-sm font-mono tracking-normal transition-all duration-300 group-hover:border-accent/50 group-hover:text-accent/70 group-hover:bg-accent/10 group-hover:scale-110 group-hover:shadow-[0_0_12px_-2px_rgba(0,255,255,0.2)]">
              v1.0
            </span>

            {/* Click ripple overlay */}
            <span className="absolute inset-0 rounded-lg pointer-events-none overflow-hidden">
              <span className="absolute inset-0 rounded-lg bg-accent/0 group-active:bg-accent/25 transition-colors duration-150" />
            </span>
          </button>

          <span className="mr-auto ml-3 border-l border-dark-600 pl-3 text-sm text-gray-300 md:hidden">
            技术分享
          </span>
          <nav aria-label="主导航" className="site-nav md:max-lg:mr-16">
            {navItems.map(item => (
              <button
                key={item.key}
                aria-current={activePage === item.key ? "page" : undefined}
                onClick={() => onNavigate(item.key)}
                className="flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 text-xs md:text-sm text-gray-400 hover:text-gray-100 aria-[current=page]:text-accent"
              >
                <svg aria-hidden="true" className="size-5 md:size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round">
                  <path d={item.path} />
                </svg>
                <span className="md:hidden">{item.title}</span>
                <span className="hidden md:inline">{item.label}</span>
              </button>
            ))}
          </nav>
        </div>
      </header>
    </>
  );
}
