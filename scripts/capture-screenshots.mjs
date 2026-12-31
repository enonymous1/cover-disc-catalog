#!/usr/bin/env node
/**
 * Screenshot and accessibility verification.
 *
 * Serves the production build (dist/) locally under /cover-disc-catalog/
 * on the next available port, drives headless Chromium via
 * playwright-core device descriptors (Desktop Chrome and Pixel 7, real
 * DPR, touch, and mobile user agent, not a bare width resize), and
 * writes:
 *   screenshots/desktop-{light,dark}.png
 *   screenshots/mobile-{light,dark}.png
 *   screenshots/list-desktop-dark.png
 *   screenshots/list-mobile-dark.png
 *   screenshots/detail-desktop-dark.png (July 1995, derived demo list)
 *   screenshots/manifest.json  device, viewport, DPR, touch, UA, theme,
 *                              route, and axe results per shot
 *
 * A fresh browser context is used per shot so a stored theme can never
 * leak between captures. Fails on any axe violation and on any network
 * request that leaves localhost.
 *
 * Prerequisite: npm run build
 * Usage (single line, PowerShell-safe):
 *   npm run screenshots
 */
import { execSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { homedir } from "node:os";
import { dirname, extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, devices } from "playwright-core";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(ROOT, "dist");
const SHOTS = join(ROOT, "screenshots");
const BASE = "/cover-disc-catalog";
const PREFERRED_PORT = 8791;

if (!existsSync(join(DIST, "index.html"))) {
  console.error("dist/index.html missing: run npm run build first.");
  process.exit(1);
}
mkdirSync(SHOTS, { recursive: true });

const MIME = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".txt": "text/plain",
};

function serveDist() {
  return new Promise((resolve) => {
    const server = createServer((req, res) => {
      const url = new URL(req.url, "http://127.0.0.1");
      let path = decodeURIComponent(url.pathname);
      if (!path.startsWith(`${BASE}/`) && path !== BASE) {
        res.writeHead(404).end("not found");
        return;
      }
      path = path.replace(new RegExp(`^${BASE}/?`), "") || "index.html";
      const file = join(DIST, path);
      if (!file.startsWith(DIST) || !existsSync(file)) {
        res.writeHead(404).end("not found");
        return;
      }
      res.writeHead(200, { "content-type": MIME[extname(file)] ?? "application/octet-stream" });
      res.end(readFileSync(file));
    });
    const tryPort = (port) => {
      server.once("error", () => tryPort(port + 1));
      server.listen(port, "127.0.0.1", () => resolve({ server, port }));
    };
    tryPort(PREFERRED_PORT);
  });
}

function findChromium() {
  if (process.env.CHROME_PATH && existsSync(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  const cache = join(homedir(), ".cache", "ms-playwright");
  if (existsSync(cache)) {
    for (const entry of readdirSync(cache).sort().reverse()) {
      const candidates = [
        join(cache, entry, "chrome-linux64", "chrome"),
        join(cache, entry, "chrome-linux", "chrome"),
        join(cache, entry, "chrome-headless-shell-linux64", "chrome-headless-shell"),
        join(cache, entry, "chrome-win", "chrome.exe"),
      ];
      for (const candidate of candidates) {
        if (existsSync(candidate)) return candidate;
      }
    }
  }
  for (const name of ["google-chrome", "chromium", "chromium-browser", "chrome"]) {
    try {
      const found = execSync(
        process.platform === "win32" ? `where ${name}` : `command -v ${name}`,
        { encoding: "utf8" },
      )
        .trim()
        .split("\n")[0];
      if (found) return found;
    } catch {
      // keep looking
    }
  }
  return null;
}

const SHOT_PLAN = [
  { file: "desktop-light.png", device: "Desktop Chrome", theme: "light", route: "#/" },
  { file: "desktop-dark.png", device: "Desktop Chrome", theme: "dark", route: "#/" },
  { file: "mobile-light.png", device: "Pixel 7", theme: "light", route: "#/" },
  { file: "mobile-dark.png", device: "Pixel 7", theme: "dark", route: "#/" },
  {
    file: "list-desktop-dark.png",
    device: "Desktop Chrome",
    theme: "dark",
    route: "#/",
    view: "list",
  },
  {
    file: "list-mobile-dark.png",
    device: "Pixel 7",
    theme: "dark",
    route: "#/",
    view: "list",
  },
  {
    file: "detail-desktop-dark.png",
    device: "Desktop Chrome",
    theme: "dark",
    route: "#/disc/pcg-1995-07",
    scrollTo: ".detail-section[aria-label='Demos']",
  },
];

async function main() {
  const { server, port } = await serveDist();
  const origin = `http://127.0.0.1:${port}`;
  console.log(`serving dist at ${origin}${BASE}/`);
  const executablePath = findChromium();
  const browser = await chromium.launch({
    ...(executablePath ? { executablePath } : {}),
    args: ["--no-sandbox"],
  });
  const axeSource = readFileSync(join(ROOT, "node_modules/axe-core/axe.min.js"), "utf8");
  const manifest = { generated_from: "collection catalog (public/catalog.json)", shots: [] };
  let failures = 0;

  for (const shot of SHOT_PLAN) {
    const descriptor = devices[shot.device];
    const context = await browser.newContext({
      ...descriptor,
      colorScheme: shot.theme,
      reducedMotion: "reduce",
    });
    await context.addInitScript(
      ({ theme, view }) => {
        window.localStorage.setItem("cover-disc-catalog-theme", theme);
        if (view) window.localStorage.setItem("cover-disc-catalog-view", view);
      },
      { theme: shot.theme, view: shot.view ?? null },
    );
    const page = await context.newPage();
    const externalRequests = [];
    page.on("request", (request) => {
      if (!request.url().startsWith(origin) && !request.url().startsWith("data:")) {
        externalRequests.push(request.url());
      }
    });
    const url = `${origin}${BASE}/${shot.route}`;
    console.log(`capturing ${shot.file} (${shot.device}, ${shot.theme}) ${url}`);
    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForSelector(".disc-card, .disc-table, .detail-header", { timeout: 10000 });
    const appliedTheme = await page.evaluate(() => document.documentElement.dataset.theme);
    if (appliedTheme !== shot.theme) {
      console.error(`  theme mismatch: wanted ${shot.theme}, page applied ${appliedTheme}`);
      failures += 1;
    }
    await page.evaluate(axeSource);
    const axeReport = await page.evaluate(async () => {
      const result = await window.axe.run(document, {
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
      });
      return result.violations.map((violation) => ({
        id: violation.id,
        impact: violation.impact,
        nodes: violation.nodes.map((node) => node.html),
      }));
    });
    if (axeReport.length > 0) {
      console.error(`  axe violations: ${JSON.stringify(axeReport)}`);
      failures += 1;
    }
    if (externalRequests.length > 0) {
      console.error(`  external requests: ${externalRequests.join(", ")}`);
      failures += 1;
    }
    const layout = await page.evaluate(() => {
      const scroller = document.querySelector(".app-scroll");
      const topLevel = document.querySelector(".top-level-list");
      const tableWrap = document.querySelector(".table-wrap");
      const topStyle = topLevel ? getComputedStyle(topLevel) : null;
      return {
        inner_width: window.innerWidth,
        document_scroll_width: document.documentElement.scrollWidth,
        app_scroll_client_width: scroller?.clientWidth ?? null,
        app_scroll_scroll_width: scroller?.scrollWidth ?? null,
        top_level_overflow_y: topStyle?.overflowY ?? null,
        top_level_max_height: topStyle?.maxHeight ?? null,
        top_level_client_height: topLevel?.clientHeight ?? null,
        top_level_scroll_height: topLevel?.scrollHeight ?? null,
        table_wrap_client_width: tableWrap?.clientWidth ?? null,
        table_wrap_scroll_width: tableWrap?.scrollWidth ?? null,
      };
    });
    if (layout.document_scroll_width > layout.inner_width + 1) {
      console.error(`  horizontal overflow: ${JSON.stringify(layout)}`);
      failures += 1;
    }
    if (
      layout.top_level_scroll_height !== null &&
      layout.top_level_client_height !== null &&
      layout.top_level_scroll_height > layout.top_level_client_height + 1 &&
      ["auto", "scroll"].includes(layout.top_level_overflow_y)
    ) {
      console.error(`  nested scroll trap: ${JSON.stringify(layout)}`);
      failures += 1;
    }
    if (
      layout.table_wrap_scroll_width !== null &&
      layout.table_wrap_client_width !== null &&
      layout.table_wrap_scroll_width > layout.table_wrap_client_width + 1
    ) {
      console.error(`  table horizontal scroll: ${JSON.stringify(layout)}`);
      failures += 1;
    }
    if (shot.scrollTo) {
      await page.evaluate((selector) => {
        document.querySelector(selector)?.scrollIntoView({ block: "start" });
      }, shot.scrollTo);
      await page.waitForTimeout(150);
    }
    await page.screenshot({ path: join(SHOTS, shot.file), fullPage: false });
    manifest.shots.push({
      file: shot.file,
      device: shot.device,
      viewport: descriptor.viewport,
      device_scale_factor: descriptor.deviceScaleFactor,
      is_mobile: descriptor.isMobile,
      has_touch: descriptor.hasTouch,
      user_agent: descriptor.userAgent,
      theme: shot.theme,
      route: shot.route,
      view: shot.view ?? "grid",
      layout,
      axe_violations: axeReport,
      external_requests: externalRequests,
    });
    await context.close();
  }

  writeFileSync(join(SHOTS, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
  await browser.close();
  server.close();
  console.log(`wrote ${manifest.shots.length} screenshots and screenshots/manifest.json`);
  if (failures > 0) {
    console.error(`${failures} screenshot check(s) failed`);
    process.exit(1);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
