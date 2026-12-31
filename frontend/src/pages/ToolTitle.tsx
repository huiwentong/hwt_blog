import "./ToolTitle.css";

// A 40-unit grid keeps the title independent of platform font fallbacks.
const glyphs = [
  "M3 4H38L35 10H23V31H39V37H1V31H17V10H3Z",
  "M7 2H33V26H39V31H1V26H7ZM13 7V10H27V7ZM13 14V17H27V14ZM13 21V26H27V21ZM10 32H18L12 39H3ZM22 32H30L37 39H28Z",
  "M9 1H15L14 6H38L35 12H13L12 16H37L34 35L30 39H19L20 33H28L30 22H5ZM2 25H27L26 30H1Z",
  "M1 5H15V11H11V27L15 26V32L1 36V30L5 29V11H1ZM17 2H40L37 7H31L30 10H38V30H33V15H22V30H17V10H24L25 7H17ZM25 18H30V27L29 29L40 35V40L26 33L21 39H13L24 28L25 26Z",
  "M4 2H36V35L32 39H4ZM10 8V12H30V8ZM10 17V22H30V17ZM10 27V33H30V27Z",
];

export default function ToolTitle() {
  return (
    <h1 className="tool-title">
      <span className="sr-only">工具与项目</span>
      <svg aria-hidden="true" viewBox="0 0 244 48" fill="currentColor" fillRule="evenodd">
        {glyphs.map((path, index) => (
          <g key={index} transform={`translate(${index * 45 + 1} 4)`}>
            <path d={path} className={index === 2 ? "text-accent" : undefined}
              style={{ animationDelay: `${index * 55}ms` }} />
          </g>
        ))}
        <path className="text-accent motion-safe:animate-blink" d="M226 37H244V43H226Z" />
      </svg>
    </h1>
  );
}
