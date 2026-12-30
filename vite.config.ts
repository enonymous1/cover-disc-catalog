import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/**
 * The viewer only ever talks to its own origin (to fetch catalog.json).
 * The CSP says so in a way the browser enforces. Injected at build time
 * only, so the Vite dev server HMR websocket still works locally. The
 * theme pre-paint init is a same-origin classic script
 * (public/theme-init.js), so no inline script is needed.
 */
const CSP = [
  "default-src 'self'",
  "connect-src 'self'",
  "img-src 'self' data:",
  "script-src 'self'",
  "style-src 'self'",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join("; ");

function cspPlugin(): Plugin {
  return {
    name: "cover-disc-catalog-csp",
    apply: "build",
    transformIndexHtml(html) {
      return html.replace(
        "<!--CSP-->",
        `<meta http-equiv="Content-Security-Policy" content="${CSP}" />`,
      );
    },
  };
}

// GitHub Pages project site: https://enonymous1.github.io/cover-disc-catalog/
// The base must match the repository name or built asset URLs 404.
// Vite content-hashes every JS/CSS asset, which is the cache-busting story
// for the whole module graph; theme-init.js and catalog.json carry an
// explicit ?v= version query instead.
export default defineConfig({
  base: "/cover-disc-catalog/",
  plugins: [react(), cspPlugin()],
  build: {
    target: "es2022",
    sourcemap: false,
  },
});
