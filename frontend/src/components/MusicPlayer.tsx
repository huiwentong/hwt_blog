import { useState, useEffect, useRef } from "react";

const DEFAULT_MUSIC_URL = "https://hw-tblog-1452758724.cos.ap-beijing.myqcloud.com/04_Out_Again.mp3";

const TRACK_INFO = {
  title: "Out Again",
  artist: "诺基亚",
};

// Keep cross-origin tracks on the native media output. Web Audio can silence
// them even while the media clock is advancing.
function play(audio: HTMLAudioElement, onFailure: () => void) {
  audio.play().catch((err: DOMException) => {
    if (err.name !== "AbortError") onFailure();
  });
}

export default function MusicPlayer() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [isExpanded, setIsExpanded] = useState(false);
  const [volume, setVolume] = useState(0.3);
  const [error, setError] = useState(false);
  const [showVolume, setShowVolume] = useState(false);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const playerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const audio = new Audio();
    audioRef.current = audio;
    audio.loop = true;
    const manual = matchMedia("(width < 48rem), (hover: none)").matches;
    audio.preload = manual ? "none" : "auto";
    const controller = new AbortController();
    const { signal } = controller;
    audio.addEventListener("playing", () => {
      setError(false);
      setIsPlaying(true);
    }, { signal });
    audio.addEventListener("pause", () => setIsPlaying(false), { signal });
    audio.addEventListener("timeupdate", () => {
      if (audio.duration > 0) setProgress(audio.currentTime / audio.duration);
    }, { signal });
    audio.addEventListener("error", () => {
      setIsPlaying(false);
      setError(true);
    }, { signal });
    audio.src = DEFAULT_MUSIC_URL;

    if (!manual) {
      audio.play().catch((err: DOMException) => {
        if (signal.aborted || err.name !== "NotAllowedError") return;
        // Preserve desktop autoplay on the first gesture without handling
        // the player's own click twice.
        document.addEventListener("click", (event) => {
          if (playerRef.current?.contains(event.target as Node) || audio.error) return;
          play(audio, () => setError(true));
        }, { once: true, signal });
      });
    }

    return () => {
      controller.abort();
      audioRef.current = null;
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
    };
  }, []);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (!audio.paused && !error) {
      audio.pause();
      return;
    }
    if (error) {
      setError(false);
      audio.load();
    }
    // Call play directly in the touch/click handler to retain user activation.
    play(audio, () => setError(true));
  };

  // ── Volume ──
  useEffect(() => {
    if (audioRef.current) audioRef.current.volume = volume;
  }, [volume]);

  // ── Error ──
  if (error) {
    return (
      <div ref={playerRef} className="fixed top-1.5 right-4 z-[51] lg:top-16 lg:z-40">
        <button
          onClick={togglePlay}
          className="px-3 py-2 rounded-lg border border-cyber-red/30 bg-dark-900/80 backdrop-blur-md text-cyber-red text-xs font-mono hover:bg-dark-800 transition-all"
        >
          <span className="lg:hidden">重试</span><span className="hidden lg:inline">! music_error (retry)</span>
        </button>
      </div>
    );
  }

  // ── Render ──
  return (
    <div
      ref={playerRef}
      className="fixed top-1.5 right-4 z-[51] lg:top-16 lg:z-40"
      onMouseEnter={() => { if (window.matchMedia("(hover: hover) and (min-width: 64rem)").matches) setIsExpanded(true); }}
      onMouseLeave={() => { setIsExpanded(false); setShowVolume(false); }}
    >
      <div
        className={`max-lg:max-w-11 overflow-hidden transition-all duration-300 ease-out rounded-xl border ${
          isPlaying ? "border-accent/30" : "border-dark-700"
        } bg-dark-900/80 backdrop-blur-md shadow-lg`}
        style={{ width: isExpanded ? 228 : 46 }}
      >
        <div className="flex items-center">
          <button
            aria-label={isPlaying ? "暂停音乐" : "播放音乐"}
            onClick={togglePlay}
            className={`shrink-0 w-11 h-11 flex items-center justify-center transition-all duration-200 ${
              isPlaying ? "text-accent hover:text-accent-dim" : "text-gray-500 hover:text-gray-300"
            }`}
          >
            {isPlaying ? (
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
                <rect x="6" y="4" width="4" height="16" rx="1" />
                <rect x="14" y="4" width="4" height="16" rx="1" />
              </svg>
            ) : (
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
            )}
          </button>

          <div className={`hidden lg:flex flex-col justify-center overflow-hidden transition-all duration-300 ${
            isExpanded ? "opacity-100 w-[184px]" : "opacity-0 w-0"
          }`}>
            <div className="px-2 py-1.5">
              <div className="flex items-center justify-between mb-1">
                <div className="min-w-0 flex-1">
                  <p className="text-[11px] font-mono text-gray-300 truncate">
                    {isPlaying ? "♫ " + TRACK_INFO.title : "■ paused"}
                  </p>
                  <p className="text-[9px] font-mono text-gray-600 truncate">{TRACK_INFO.artist}</p>
                </div>
                <button onClick={(e) => { e.stopPropagation(); setShowVolume(!showVolume); }}
                  className="shrink-0 ml-1 p-1 text-gray-500 hover:text-gray-300 transition-colors">
                  <svg className="w-3 h-3" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0014 8.5v7a4.5 4.5 0 002.5-3.5z" />
                  </svg>
                </button>
              </div>

              <progress
                aria-label="音乐播放进度"
                value={progress}
                max={1}
                className="block h-1 w-full accent-accent"
              />

              {showVolume && <div className="mt-1.5 flex items-center gap-2">
                <span className="text-[9px] text-gray-600 font-mono">VOL</span>
                <div className="flex-1 h-1.5 bg-dark-700 rounded-full cursor-pointer relative"
                  onClick={(e) => {
                    const rect = e.currentTarget.getBoundingClientRect();
                    setVolume(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)));
                  }}>
                  <div className="h-full bg-accent/50 rounded-full transition-all duration-100"
                    style={{ width: volume * 100 + "%" }} />
                  <div className="absolute top-1/2 -translate-y-1/2 w-2 h-2 bg-accent rounded-full shadow-[0_0_6px_rgba(0,255,65,0.5)]"
                    style={{ left: "calc(" + (volume * 100) + "% - 4px)" }} />
                </div>
              </div>}
            </div>
          </div>
        </div>

        {isPlaying && !isExpanded && (
          <div className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
        )}
      </div>

      {!isPlaying && (
        <div className="hidden lg:block absolute -bottom-8 right-0 animate-pulse text-[10px] font-mono text-accent/60 whitespace-nowrap pointer-events-none">
          ♫ click to play
        </div>
      )}
    </div>
  );
}
