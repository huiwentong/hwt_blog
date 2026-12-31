import type { ToolItem } from "../types";

export const sections = [
  { id: "page", label: "静态页面", action: "打开页面" },
  { id: "repo", label: "GitHub 仓库", action: "查看仓库" },
  { id: "git", label: "其他 Git 仓库", action: "查看仓库" },
  { id: "link", label: "其他链接", action: "访问链接" },
] as const;

const categories = new Map([
  ["utility", "实用工具"], ["developer", "开发工具"], ["design", "设计"],
  ["database", "数据库"], ["network", "网络"],
]);

// Legacy records use broad manager categories. Match specific project topics first.
const topics: [RegExp, string][] = [
  [/外包|收发包|发包|outsource/i, "外包协作"],
  [/钉钉|dingtalk|\bding\b/i, "钉钉集成"],
  [/剪辑|premiere|视频|watermark/i, "视频剪辑"],
  [/视觉|美术|动效/, "视觉设计"],
  [/发布|publish|deadline|渲染农场/i, "发布与渲染"],
];

function parseLink(value: string) {
  try {
    return new URL(value, globalThis.location?.origin ?? "https://hwthuiwentong.com");
  } catch {
    return null;
  }
}

export function catalogItem(tool: ToolItem) {
  const href = tool.url.trim()
    .replace(/^(?:(?:ssh:\/\/)?git@)?(github\.com|gitlab\.com|gitee\.com)[:/]/i, "https://$1/");
  const url = parseLink(href);
  const host = url?.hostname.replace(/^www\./, "") ?? "";
  const path = url?.pathname ?? "";
  const repo = ["github.com", "gitlab.com", "gitee.com"].includes(host) && /^\/[^/]+\/[^/]+/.test(path);
  const page = /^\/api\/tools\/h5\//.test(path) || /\.html?$/i.test(path) || host.endsWith(".github.io");
  const kind = repo ? (host === "github.com" ? "repo" : "git") : page ? "page" : "link";
  const name = tool.name.trim();
  const description = page && /^静态H5页面\s*[:：]/i.test(tool.description.trim())
    ? "" : tool.description.trim();
  const category = tool.category.trim();
  const source = repo ? (host === "gitlab.com" ? path.slice(1).split("/-/")[0] : path.split("/").slice(1, 3).join("/"))
    .replace(/(?:\.git)?\/?$/i, "") : host;
  const manual = category && category !== "自动识别" && !categories.has(category);
  const subject = [name, repo ? source : "", description].join(" ").replace(/[_-]/g, " ");
  const topic = manual ? category : topics.find(([pattern]) => pattern.test(subject))?.[1]
    ?? categories.get(category) ?? (repo ? "开发工具" : "实用工具");
  const label = sections.find(section => section.id === kind)!.label;
  const keywords = [name, tool.description, category, categories.get(category), topic, label, tool.url].join(" ").toLowerCase();
  const target = repo ? href.replace(/\.git\/?$/i, "") : href;
  return { ...tool, url: target, name, description, kind, source, topic, keywords };
}
