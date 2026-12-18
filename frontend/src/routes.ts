import { matchPath } from "react-router-dom";

export const pages = ["/exams", "/lessons", "/review", "/early"];

export function readRoute(pathname: string) {
  if (pathname === "/") return { id: -1, preview: undefined };
  for (const [id, path] of pages.entries()) {
    if (pathname.replace(/\/$/, "") === path) return { id, preview: undefined };
    const match = matchPath(`${path}/preview/:preview`, pathname);
    if (match) return { id, preview: match.params.preview };
  }
  return null;
}
