import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import "./index.css";
import "highlight.js/styles/atom-one-dark.css";
import App from "./App.tsx";
import { currentPath, type InitialPage } from "./routes";

const data = document.getElementById("initial-page");
const initial: InitialPage | undefined = data?.textContent ? JSON.parse(data.textContent) : undefined;
data?.remove();
const path = currentPath();

const root = document.getElementById("root")!;
const app = (
  <StrictMode>
    <App path={path} initial={initial?.path === path ? initial : undefined} />
  </StrictMode>
);

if (path === "/" && initial?.path === path && root.hasAttribute("data-home")) {
  hydrateRoot(root, app);
} else {
  createRoot(root).render(app);
}
