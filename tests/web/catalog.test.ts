import { readFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  archiveOrgStatusLabel,
  catalogStats,
  contentCounts,
  demoPreviewTitles,
  discNeighbors,
  discSizeLabel,
  formatApproxMb,
  formatBytes,
  formatDate,
  groupFiles,
  issueMetaLabel,
  loadViewMode,
  monogramInitials,
  parseRoute,
  queryCatalog,
  saveViewMode,
  sortDiscsForTable,
  sortListingFiles,
  spineLabel,
  tileVariant,
  timelineBarHeights,
  timelineGroups,
  trackLayoutSummary,
  type Catalog,
  type CatalogFile,
  type Disc,
} from "../../src/lib/catalog";
import { isThemeMode, loadThemeMode, resolveTheme } from "../../src/lib/theme";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function disc(partial: Partial<Disc>): Disc {
  return {
    id: "disc",
    issue: null,
    title: "Disc",
    date: null,
    status: "owned",
    approx_size_mb: null,
    demos: [],
    extras: [],
    patches: [],
    archive_url: null,
    notes: null,
    source_filename: null,
    sha256: null,
    size_bytes: null,
    format: null,
    issue_code: null,
    image_files: [],
    multi_image: false,
    archive: null,
    volume_label: null,
    indexed: false,
    files: [],
    ...partial,
  };
}

const DISCS: Disc[] = [
  disc({
    id: "pcg-2-10",
    issue: "2.10",
    title: "PC Gamer Demo Disc 2.10",
    date: "1996-11",
    demos: ["Diablo", "Marathon 2: Durandal"],
  }),
  disc({
    id: "pcg-7-1",
    issue: "7.1",
    title: "PC Gamer Demo Disc 7.1",
    date: "2001-04",
    demos: ["Fallout Tactics", "Project IGI"],
    extras: ["DirectX 8.0", "Coconut Monkey"],
    patches: ["Tropico"],
    indexed: true,
    size_bytes: 700_000_000,
    files: [
      { path: "DEMOS/FALLOUT/SETUP.EXE", size_bytes: 10, modified: null, category: "installer", is_directory: false },
      { path: "README.TXT", size_bytes: 5, modified: null, category: "docs", is_directory: false },
      { path: "DEMOS", size_bytes: 2048, modified: null, category: "other", is_directory: true },
    ],
  }),
  disc({
    id: "pcg-7-5",
    issue: "7.5",
    title: "PC Gamer Demo Disc 7.5",
    date: "2001-08",
    status: "missing",
    demos: ["Tropico"],
    extras: ["DirectX 8.0a"],
    patches: ["Tropico"],
  }),
];

describe("queryCatalog", () => {
  it("searches demos across discs", () => {
    const results = queryCatalog(DISCS, { search: "fallout", year: "all", contentType: "all", status: "all", sort: "date-asc" });
    expect(results.map((d) => d.id)).toEqual(["pcg-7-1"]);
  });

  it("requires every search term to match", () => {
    const results = queryCatalog(DISCS, { search: "directx coconut", year: "all", contentType: "all", status: "all", sort: "date-asc" });
    expect(results.map((d) => d.id)).toEqual(["pcg-7-1"]);
  });

  it("searches file paths", () => {
    const results = queryCatalog(DISCS, { search: "setup.exe", year: "all", contentType: "files", status: "all", sort: "date-asc" });
    expect(results.map((d) => d.id)).toEqual(["pcg-7-1"]);
  });

  it("filters by year and content type", () => {
    expect(
      queryCatalog(DISCS, { search: "", year: "2001", contentType: "all", status: "all", sort: "date-asc" }).map((d) => d.id),
    ).toEqual(["pcg-7-1", "pcg-7-5"]);
    expect(
      queryCatalog(DISCS, { search: "", year: "all", contentType: "patches", status: "all", sort: "date-asc" }).map((d) => d.id),
    ).toEqual(["pcg-7-1", "pcg-7-5"]);
    expect(
      queryCatalog(DISCS, { search: "tropico", year: "all", contentType: "demos", status: "all", sort: "date-asc" }).map((d) => d.id),
    ).toEqual(["pcg-7-5"]);
  });

  it("sorts by date and title", () => {
    expect(
      queryCatalog(DISCS, { search: "", year: "all", contentType: "all", status: "all", sort: "date-desc" }).map((d) => d.id),
    ).toEqual(["pcg-7-5", "pcg-7-1", "pcg-2-10"]);
    expect(
      queryCatalog(DISCS, { search: "", year: "all", contentType: "all", status: "all", sort: "title" })[0]?.id,
    ).toBe("pcg-2-10");
  });

  it("filters by owned and missing status", () => {
    const base = { search: "", year: "all", contentType: "all" as const, sort: "date-asc" as const };
    expect(queryCatalog(DISCS, { ...base, status: "owned" }).map((d) => d.id)).toEqual([
      "pcg-2-10",
      "pcg-7-1",
    ]);
    expect(queryCatalog(DISCS, { ...base, status: "missing" }).map((d) => d.id)).toEqual([
      "pcg-7-5",
    ]);
    expect(queryCatalog(DISCS, { ...base, status: "all" })).toHaveLength(3);
  });

  it("returns an empty list when nothing matches", () => {
    expect(
      queryCatalog(DISCS, { search: "halo", year: "all", contentType: "all", status: "all", sort: "date-asc" }),
    ).toEqual([]);
  });
});

describe("catalogStats", () => {
  it("counts discs, demos, files, sizes, and years from real data", () => {
    const stats = catalogStats(DISCS);
    expect(stats.discs).toBe(3);
    expect(stats.owned).toBe(2);
    expect(stats.missing).toBe(1);
    expect(stats.demos).toBe(5);
    expect(stats.filesIndexed).toBe(3);
    expect(stats.indexedDiscs).toBe(1);
    expect(stats.totalSizeBytes).toBe(700_000_000);
    expect(stats.years).toEqual([
      { year: "1996", count: 1, owned: 1, missing: 0 },
      { year: "2001", count: 2, owned: 1, missing: 1 },
    ]);
  });

  it("reports unknown total size instead of zero when nothing is indexed", () => {
    expect(catalogStats([disc({})]).totalSizeBytes).toBeNull();
    expect(catalogStats([disc({})]).approxTotalMb).toBeNull();
    expect(formatBytes(null)).toBe("Not indexed yet");
  });

  it("sums approximate sizes for owned discs only, labeled approximate", () => {
    const stats = catalogStats([
      disc({ id: "a", approx_size_mb: 647.2 }),
      disc({ id: "b", approx_size_mb: 1400 }),
      disc({ id: "c", status: "missing", approx_size_mb: 500 }),
    ]);
    expect(stats.approxTotalMb).toBeCloseTo(2047.2);
    expect(formatApproxMb(647.2)).toBe("~647 MB");
    expect(formatApproxMb(1400)).toBe("~1.4 GB");
    expect(formatApproxMb(null)).toBe("Size unknown");
  });

  it("prefers exact size over approximate in the size label", () => {
    expect(discSizeLabel(disc({ size_bytes: 700_000_000, approx_size_mb: 700 }))).toBe("668 MB");
    expect(discSizeLabel(disc({ approx_size_mb: 647.2 }))).toBe("~647 MB");
    expect(discSizeLabel(disc({ status: "missing" }))).toBe("No copy yet");
  });

  it("keeps a far placeholder year out of the main timeline run", () => {
    const years = [1995, 1996, 1997, 1998, 1999, 2000, 2001, 2005].map((year) => ({
      year: String(year),
      count: 1,
      owned: 1,
      missing: 0,
    }));
    const groups = timelineGroups(years);
    expect(groups.main.map((entry) => entry.year)).toEqual([
      "1995",
      "1996",
      "1997",
      "1998",
      "1999",
      "2000",
      "2001",
    ]);
    expect(groups.outliers).toEqual([{ year: "2005", count: 1, owned: 1, missing: 0 }]);
    expect(timelineGroups([])).toEqual({ main: [], outliers: [] });
  });
});

describe("formatting and routing", () => {
  it("formats dates and bytes", () => {
    expect(formatDate("2001-04")).toBe("April 2001");
    expect(formatDate(null)).toBe("Date unknown");
    expect(formatBytes(700_000_000)).toBe("668 MB");
  });

  it("parses hash routes", () => {
    expect(parseRoute("#/disc/pcg-7-1")).toEqual({ view: "disc", id: "pcg-7-1" });
    expect(parseRoute("#/")).toEqual({ view: "home" });
    expect(parseRoute("")).toEqual({ view: "home" });
    expect(parseRoute("#/disc/Not A Slug")).toEqual({ view: "home" });
  });

  it("groups files by top-level directory and drops directory entries", () => {
    const groups = groupFiles(DISCS[1]?.files ?? []);
    expect(groups.map((g) => g.directory)).toEqual(["(disc root)", "DEMOS"]);
    expect(groups[1]?.files).toHaveLength(1);
  });
});

describe("theme mode logic", () => {
  it("resolves auto from the system preference", () => {
    expect(resolveTheme("auto", true)).toBe("dark");
    expect(resolveTheme("auto", false)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
    expect(resolveTheme("light", true)).toBe("light");
  });

  it("defaults to auto and rejects unknown stored values", () => {
    expect(loadThemeMode({ getItem: () => null })).toBe("auto");
    expect(loadThemeMode({ getItem: () => "sepia" })).toBe("auto");
    expect(loadThemeMode({ getItem: () => "dark" })).toBe("dark");
    expect(isThemeMode("auto")).toBe(true);
    expect(isThemeMode("sepia")).toBe(false);
  });
});

describe("repo guards", () => {
  it("every external link opens in a new tab with noopener noreferrer", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    const blankTargets = app.match(/target="_blank"/g) ?? [];
    const safeRels = app.match(/rel="noopener noreferrer"/g) ?? [];
    expect(blankTargets.length).toBeGreaterThan(0);
    expect(safeRels.length).toBe(blankTargets.length);
  });

  it("app shell keeps header and footer frozen outside the scroller", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    const css = readFileSync(join(ROOT, "src", "styles.css"), "utf8");
    // Structure: header, then scroller (provenance inside it), then footer.
    const headerAt = app.indexOf('className="top-bar"');
    const scrollerAt = app.indexOf('className="app-scroll"');
    const provenanceAt = app.indexOf('className="provenance"');
    const footerAt = app.indexOf('className="site-footer"');
    expect(headerAt).toBeGreaterThan(-1);
    expect(scrollerAt).toBeGreaterThan(headerAt);
    expect(provenanceAt).toBeGreaterThan(scrollerAt);
    expect(footerAt).toBeGreaterThan(provenanceAt);
    // CSS contract: viewport shell, main-only scrolling, print restore.
    expect(css).toContain("height: 100dvh");
    expect(css).toMatch(/\.app-scroll \{[^}]*overflow-y: auto;/);
    expect(css).toMatch(/\.app-scroll \{[^}]*scrollbar-gutter: stable;/);
    expect(css).toContain("@media print");
    // The html-level gutter reservation ate into the navbar; it stays gone.
    expect(css).not.toMatch(/^html \{[^}]*scrollbar-gutter/m);
  });

  it("screenshot manifest entries exist on disk", () => {
    const manifestPath = join(ROOT, "screenshots", "manifest.json");
    expect(existsSync(manifestPath)).toBe(true);
    const manifest = JSON.parse(readFileSync(manifestPath, "utf8")) as {
      shots: { file: string; device: string; viewport: { width: number; height: number } }[];
    };
    expect(manifest.shots.length).toBeGreaterThanOrEqual(5);
    for (const shot of manifest.shots) {
      expect(existsSync(join(ROOT, "screenshots", shot.file)), shot.file).toBe(true);
      expect(shot.device.length).toBeGreaterThan(0);
      expect(shot.viewport.width).toBeGreaterThan(0);
    }
  });
});

describe("exact image data (schema v4)", () => {
  const exact = disc({
    id: "pcg-2001-04",
    title: "PC Gamer April 2001",
    date: "2001-04",
    format: "bin-cue",
    issue_code: "PCG7_1",
    size_bytes: 780_487_752,
    image_files: [
      { filename: "PCG7_1.BIN", size_bytes: 780_487_680, crc32: "DCEC3D26", sha256: null, modified: "2024-03-11T12:00:14" },
      { filename: "PCG7_1.CUE", size_bytes: 72, crc32: "0246EF31", sha256: null, modified: "2024-03-11T12:00:14" },
    ],
    archive: { archive_bytes: 757_000_000, ratio_pct: 97.1, sha256: "a".repeat(64), test_result: "pass" },
  });

  it("searches image filenames and issue codes", () => {
    const base = { year: "all", contentType: "all" as const, status: "all" as const, sort: "date-asc" as const };
    expect(queryCatalog([exact], { ...base, search: "pcg7_1.bin" }).map((d) => d.id)).toEqual(["pcg-2001-04"]);
    expect(queryCatalog([exact], { ...base, search: "PCG7_1" }).map((d) => d.id)).toEqual(["pcg-2001-04"]);
  });

  it("stats exact totals, archive totals, and format split", () => {
    const stats = catalogStats([exact, disc({ id: "iso1", format: "iso", size_bytes: 100 })]);
    expect(stats.totalSizeBytes).toBe(780_487_852);
    expect(stats.archiveTotalBytes).toBe(757_000_000);
    expect(stats.isoDiscs).toBe(1);
    expect(stats.binCueDiscs).toBe(1);
  });
});

describe("timeline bars and polish guards (v0.3.1)", () => {
  it("bar heights are strictly proportional to counts, missing stacked on owned", () => {
    const nine = timelineBarHeights({ year: "1999", count: 9, owned: 8, missing: 1 });
    const four = timelineBarHeights({ year: "1995", count: 4, owned: 4, missing: 0 });
    expect(nine.totalRem / four.totalRem).toBeCloseTo(9 / 4);
    expect(nine.ownedRem + nine.missingRem).toBeCloseTo(nine.totalRem);
    expect(nine.missingRem).toBeGreaterThan(0);
    expect(four.missingRem).toBe(0);
    expect(nine.ownedRem / nine.missingRem).toBeCloseTo(8);
  });

  it("year stats split owned and missing from the shipped catalog shape", () => {
    const stats = catalogStats([
      disc({ id: "a", date: "1998-03" }),
      disc({ id: "b", date: "1998-05" }),
      disc({ id: "c", date: "1998-01", status: "missing" }),
    ]);
    expect(stats.years).toEqual([{ year: "1998", count: 3, owned: 2, missing: 1 }]);
  });

  it("timeline renders owned and missing segments with a legend and full aria labels", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    const css = readFileSync(join(ROOT, "src", "styles.css"), "utf8");
    expect(app).toContain('className="timeline-owned"');
    expect(app).toContain('className="timeline-missing"');
    expect(app).toContain("timeline-legend");
    expect(app).toContain("owned, ${entry.missing} missing, filter by this year");
    // Segments must not flex-shrink back to a uniform height.
    expect(css).toMatch(/\.timeline-owned,[^}]*flex: none;/s);
    expect(css).toContain("repeating-linear-gradient");
  });

  it("search label is one line with a descriptive accessible name and short placeholder", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    const css = readFileSync(join(ROOT, "src", "styles.css"), "utf8");
    expect(app).toContain('<label htmlFor="search">Search</label>');
    expect(app).toContain(
      'aria-label="Search discs, demos, extras, patches, and file paths"',
    );
    expect(app).toContain('placeholder="Fallout, DirectX, Coconut Monkey"');
    expect(css).toMatch(/\.control label \{[^}]*white-space: nowrap;/s);
  });

  it("favicon links are present, versioned, and the files exist", () => {
    const html = readFileSync(join(ROOT, "index.html"), "utf8");
    for (const file of ["favicon.svg", "favicon-32.png", "apple-touch-icon.png"]) {
      expect(html, file).toContain(`${file}?v=0.6.2`);
      expect(existsSync(join(ROOT, "public", file)), file).toBe(true);
    }
    expect(html).toContain('rel="apple-touch-icon"');
    const svg = readFileSync(join(ROOT, "public", "favicon.svg"), "utf8");
    expect(svg).toContain("<svg");
    // No external references (the xmlns namespace URI is not a fetch).
    expect(svg).not.toContain("href=");
    expect(svg).not.toContain("<image");
  });
});

describe("scan and archive.org fields (v0.4.1)", () => {
  it("summarizes track layout and archive.org status, null when unknown", () => {
    const withLayout = disc({
      track_layout: [
        { track_count: 3, data_tracks: 1, audio_tracks: 2, files: [] },
      ],
      archive_org_status: { status: "exact-match", identifier: "x", url: "https://archive.org/details/x", checked: "2026-12-31" },
    });
    expect(trackLayoutSummary(withLayout)).toBe("3 tracks, 1 data, 2 audio");
    expect(archiveOrgStatusLabel(withLayout)).toBe("Exact match on the Internet Archive");
    expect(trackLayoutSummary(disc({}))).toBeNull();
    expect(archiveOrgStatusLabel(disc({}))).toBeNull();
    expect(
      archiveOrgStatusLabel(
        disc({ archive_org_status: { status: "unknown", identifier: null, url: null, checked: null } }),
      ),
    ).toBeNull();
  });

  it("searches volume labels", () => {
    const labeled = disc({ id: "labeled", volume_label: "PCG_TEST_DISC" });
    const base = { year: "all", contentType: "all" as const, status: "all" as const, sort: "date-asc" as const };
    expect(queryCatalog([labeled], { ...base, search: "pcg_test_disc" }).map((d) => d.id)).toEqual(["labeled"]);
  });
});

describe("archive.org status in shipped catalog (v0.4.1)", () => {
  const catalog = JSON.parse(
    readFileSync(join(ROOT, "public", "catalog.json"), "utf8"),
  ) as { discs: Disc[] };

  it("counts 29 exact and 13 different-rip images of 42 compared", () => {
    const stats = catalogStats(catalog.discs);
    expect(stats.archiveOrgExactImages).toBe(29);
    expect(stats.archiveOrgComparedImages).toBe(42);
  });

  it("every disc deep-links to a specific item, missing discs included", () => {
    for (const entry of catalog.discs) {
      const status = entry.archive_org_status;
      expect(status?.identifier, entry.id).toBeTruthy();
      expect(entry.archive_url, entry.id).toBe(
        `https://archive.org/details/${status?.identifier}`,
      );
      if (entry.status === "missing") {
        expect(status?.status, entry.id).toBe("available");
        expect(archiveOrgStatusLabel(entry)).toBe("Available on the Internet Archive");
      }
    }
  });

  it("labels mixed two-image discs plainly", () => {
    const mixed = catalog.discs.filter(
      (entry) => entry.archive_org_status?.status === "mixed",
    );
    expect(mixed.map((entry) => entry.id).sort()).toEqual(["pcg-1997-12", "pcg-1998-10"]);
    expect(archiveOrgStatusLabel(mixed[0] as Disc)).toContain("One image exact");
  });
});

describe("full scan folded in (v0.5.1)", () => {
  const catalog = JSON.parse(
    readFileSync(join(ROOT, "public", "catalog.json"), "utf8"),
  ) as Catalog;

  it("stays 45 discs with all 40 owned indexed and 85519 entries listed", () => {
    expect(catalog.discs).toHaveLength(45);
    const stats = catalogStats(catalog.discs);
    expect(stats.owned).toBe(40);
    expect(stats.indexedDiscs).toBe(40);
    expect(stats.filesIndexed).toBe(85519);
    expect(catalog.scan?.date).toBe("2026-12-31");
    expect(catalog.scan?.files_listed).toBe(85519);
    expect(catalog.scan?.duplicates?.shared_contents).toBe(4525);
    expect(catalog.scan?.duplicates?.occurrences).toBe(35157);
  });

  it("ships grouped summaries and lazy listings, not raw file lists", () => {
    for (const entry of catalog.discs) {
      expect(entry.files, entry.id).toEqual([]);
      if (entry.status === "owned") {
        expect(entry.contents_summary?.granularity, entry.id).toBe("top-level");
        expect(entry.contents_summary?.total_entries, entry.id).toBe(entry.files_indexed);
        expect(entry.listing_file, entry.id).toBe(`disc-files/${entry.id}.json`);
        expect(existsSync(join(ROOT, "public", entry.listing_file as string)), entry.id).toBe(true);
        for (const image of entry.image_files) {
          expect(image.md5, `${entry.id} ${image.filename}`).toMatch(/^[0-9a-f]{32}$/);
          expect(image.sha1, `${entry.id} ${image.filename}`).toMatch(/^[0-9a-f]{40}$/);
          expect(image.sha256, `${entry.id} ${image.filename}`).toMatch(/^[0-9a-f]{64}$/);
        }
      }
    }
  });

  it("generic-name discs carry their own scan, not a sibling disc scan", () => {
    const byId = new Map(catalog.discs.map((entry) => [entry.id, entry]));
    // July 1995 and June 1996 were the mismerged pair in the raw scan.
    expect(byId.get("pcg-1995-07")?.files_indexed).toBe(2569);
    expect(byId.get("pcg-1995-12")?.files_indexed).toBe(2388);
    expect(byId.get("pcg-1996-06")?.files_indexed).toBe(2655);
    expect(byId.get("pcg-1996-08")?.files_indexed).toBe(1725);
    for (const entry of catalog.discs) {
      for (const image of entry.image_files) {
        if (image.accounting) {
          expect(image.accounting.image_bytes, `${entry.id} ${image.filename}`).toBe(
            image.size_bytes,
          );
        }
      }
    }
  });

  it("search reaches top-level contents names", () => {
    const base = { year: "all", contentType: "files" as const, status: "all" as const, sort: "date-asc" as const };
    const hits = queryCatalog(catalog.discs, { ...base, search: "brain13" });
    expect(hits.map((entry) => entry.id)).toContain("pcg-1995-07");
  });
});

describe("descriptions, grid/list, sortable tables (v0.5.1)", () => {
  const catalog = JSON.parse(
    readFileSync(join(ROOT, "public", "catalog.json"), "utf8"),
  ) as Catalog;

  it("searching a real game title finds the disc by display title", () => {
    const base = { year: "all", contentType: "all" as const, status: "all" as const, sort: "date-asc" as const };
    // BRAIN13 folder, identified as Brain Dead 13 on July 1995.
    expect(queryCatalog(catalog.discs, { ...base, search: "Brain Dead 13" }).map((d) => d.id)).toContain("pcg-1995-07");
    expect(queryCatalog(catalog.discs, { ...base, search: "Buried in Time" }).map((d) => d.id)).toContain("pcg-1995-07");
    const july = catalog.discs.find((d) => d.id === "pcg-1995-07");
    const brain = july?.contents_summary?.top_level.find((row) => row.name === "BRAIN13");
    expect(brain?.description?.title).toContain("Brain Dead 13");
    expect(brain?.description?.confidence).toBe("confirmed");
    expect(july?.issue_code).toBe("Disc 8");
    expect(july?.issue_code_source).toBe("archive-org");
  });

  it("grid and list render the same filtered set", () => {
    const queries = [
      { search: "", year: "all", contentType: "all" as const, status: "all" as const, sort: "date-asc" as const },
      { search: "directx", year: "1998", contentType: "all" as const, status: "owned" as const, sort: "date-desc" as const },
      { search: "", year: "all", contentType: "all" as const, status: "missing" as const, sort: "title" as const },
    ];
    for (const query of queries) {
      const filtered = queryCatalog(catalog.discs, query);
      for (const key of ["date", "title", "size", "format", "ratio", "files", "archive-org"] as const) {
        for (const direction of ["asc", "desc"] as const) {
          const table = sortDiscsForTable(filtered, key, direction);
          expect(new Set(table.map((d) => d.id)), `${key} ${direction}`).toEqual(
            new Set(filtered.map((d) => d.id)),
          );
          expect(table).toHaveLength(filtered.length);
        }
      }
    }
    // Both views consume the same results value in the component.
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    expect(app).toContain("<DiscTable discs={results} />");
    expect(app).toContain("results.map((disc) => (");
    expect(app).toContain('aria-pressed={viewMode === "list"}');
  });

  it("table sorting puts unknown values last in both directions", () => {
    const missing = catalog.discs.filter((d) => d.status === "missing");
    const owned = catalog.discs.filter((d) => d.status === "owned");
    for (const direction of ["asc", "desc"] as const) {
      const byRatio = sortDiscsForTable(catalog.discs, "ratio", direction);
      expect(byRatio.slice(-missing.length).every((d) => d.status === "missing")).toBe(true);
      const bySize = sortDiscsForTable(catalog.discs, "size", direction);
      expect(bySize.slice(-missing.length).every((d) => d.status === "missing")).toBe(true);
    }
    const byRatioAsc = sortDiscsForTable(owned, "ratio", "asc");
    const ratios = byRatioAsc.map((d) => d.archive?.ratio_pct ?? 0);
    expect(ratios).toEqual([...ratios].sort((a, b) => a - b));
  });

  it("view preference round-trips and defaults to grid", () => {
    const store = new Map<string, string>();
    const storage = {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => void store.set(key, value),
    };
    expect(loadViewMode(storage)).toBe("grid");
    saveViewMode(storage, "list");
    expect(loadViewMode(storage)).toBe("list");
    store.set("cover-disc-catalog-view", "sepia");
    expect(loadViewMode(storage)).toBe("grid");
  });

  it("listing sort is correct and fast at July 1995 scale", () => {
    const listing = JSON.parse(
      readFileSync(join(ROOT, "public", "disc-files", "pcg-1995-07.json"), "utf8"),
    ) as { files: CatalogFile[] };
    expect(listing.files).toHaveLength(2569);
    const start = performance.now();
    const bySize = sortListingFiles(listing.files, "size", "desc");
    const elapsed = performance.now() - start;
    expect(elapsed).toBeLessThan(250);
    const sizes = bySize.filter((f) => !f.is_directory).map((f) => f.size_bytes);
    // Directories carry size 0 in the listing, so file sizes descend.
    expect(sizes[0]).toBe(Math.max(...listing.files.map((f) => f.size_bytes)));
    const byName = sortListingFiles(listing.files, "name", "asc");
    expect(byName[0]?.path.toLowerCase()).toBe(
      [...listing.files].map((f) => f.path.toLowerCase()).sort()[0],
    );
    const byCategory = sortListingFiles(listing.files, "category", "asc");
    expect(byCategory.some((f) => f.is_directory)).toBe(true);
  });

  it("prev/next neighbors are chronological and include missing discs", () => {
    const jan1998 = discNeighbors(catalog.discs, "pcg-1998-01");
    expect(jan1998.previous?.date).toBe("1997-12");
    expect(jan1998.next?.date).toBe("1998-03");
    const first = discNeighbors(catalog.discs, "pcg-1995-07");
    expect(first.previous).toBeNull();
    expect(first.next?.date).toBe("1995-10");
    const last = discNeighbors(catalog.discs, "pcg-2005-02");
    expect(last.next).toBeNull();
    expect(last.previous?.date).toBe("2001-04");
  });

  it("detail polish structure: chips, copy, nav, no nested scroll box", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    const css = readFileSync(join(ROOT, "src", "styles.css"), "utf8");
    expect(app).toContain("aria-pressed={category === entry.category}");
    expect(app).toContain("CopyHashButton");
    expect(app).toContain('rel="prev"');
    expect(app).toContain('rel="next"');
    expect(app).toContain("entries (");
    expect(app).toContain("files + ");
    expect(app).toContain("from Internet Archive match");
    expect(app).toContain("Show all ${rows.length} entries");
    // The old nested scroll box stays gone.
    expect(css).not.toMatch(/\.top-level-list \{[^}]*max-height: 22rem/);
    expect(css).toMatch(/\.top-level-list \{[^}]*overflow: visible;/s);
    // Sortable headers carry aria-sort.
    expect(app).toContain("aria-sort={active ?");
  });
});

describe("card spine year and issue meta (v0.5.2)", () => {
  const catalog = JSON.parse(
    readFileSync(join(ROOT, "public", "catalog.json"), "utf8"),
  ) as Catalog;

  it("every shipped disc spine is its four-digit year, owned and missing", () => {
    expect(catalog.discs).toHaveLength(45);
    for (const entry of catalog.discs) {
      expect(spineLabel(entry), entry.id).toMatch(/^[0-9]{4}$/);
      expect(spineLabel(entry), entry.id).toBe(entry.date?.slice(0, 4));
    }
  });

  it("April 2001 spine reads 2001 and its meta carries Issue 7.1", () => {
    const april = catalog.discs.find((d) => d.id === "pcg-2001-04");
    expect(april?.issue).toBe("7.1");
    expect(spineLabel(april as Disc)).toBe("2001");
    expect(issueMetaLabel(april as Disc)).toBe("Issue 7.1");
    // November 1996 had the same hand-entered issue on its spine.
    const november = catalog.discs.find((d) => d.id === "pcg-1996-11");
    expect(spineLabel(november as Disc)).toBe("1996");
    expect(issueMetaLabel(november as Disc)).toBe("Issue 2.10");
  });

  it("issue meta keeps provenance and is absent cleanly when unknown", () => {
    expect(
      issueMetaLabel(
        disc({ issue_code: "PCG7_1", issue_code_source: "filename" }),
      ),
    ).toBe("PCG7_1 (from image filename)");
    expect(
      issueMetaLabel(
        disc({ issue_code: "Disc 8", issue_code_source: "archive-org" }),
      ),
    ).toBe("Disc 8 (from Internet Archive match)");
    expect(issueMetaLabel(disc({}))).toBeNull();
    expect(spineLabel(disc({ date: null }))).toBe("?");
    // Every shipped disc carries an issue label in meta except
    // December 1996, which has neither an issue nor a code recorded.
    const unlabeled = catalog.discs.filter((entry) => !issueMetaLabel(entry));
    expect(unlabeled.map((entry) => entry.id)).toEqual(["pcg-1996-12"]);
  });

  it("card and list surfaces render spine and meta from the helpers", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    expect(app).toContain("{spineLabel(disc)}");
    expect(app).not.toContain("disc.issue ?? disc.date");
    // Card meta line and list cell-sub both carry the issue label.
    expect(app.match(/issueMetaLabel\(disc\)/g)?.length).toBeGreaterThanOrEqual(4);
  });
});

describe("derived contents and curated links (v0.6.1)", () => {
  const catalog = JSON.parse(
    readFileSync(join(ROOT, "public", "catalog.json"), "utf8"),
  ) as Catalog;

  it("every owned disc carries derived lists with coverage counts", () => {
    for (const entry of catalog.discs) {
      if (entry.status !== "owned") continue;
      expect(entry.derived_contents, entry.id).toBeTruthy();
      expect(entry.derived_contents!.identified).toBeLessThanOrEqual(
        entry.derived_contents!.top_level_total,
      );
      for (const section of ["demos", "extras", "patches"] as const) {
        for (const item of entry.derived_contents![section]) {
          expect(["confirmed", "likely"]).toContain(item.confidence);
          if (item.link) {
            expect(item.confidence).toBe("confirmed");
            expect(item.link.url).toMatch(
              /^https:\/\/(www\.mobygames\.com|www\.pcgamingwiki\.com|en\.wikipedia\.org)\//,
            );
          }
        }
      }
    }
  });

  it("hand lists stay authoritative and are never merged with derived", () => {
    const april = catalog.discs.find((entry) => entry.id === "pcg-2001-04")!;
    expect(contentCounts(april)).toEqual({ demos: 7, extras: 9, patches: 6 });
    const november = catalog.discs.find((entry) => entry.id === "pcg-1996-11")!;
    expect(contentCounts(november)).toEqual({ demos: 25, extras: 0, patches: 0 });
    expect(demoPreviewTitles(april)).toEqual(april.demos);
  });

  it("search finds a title present only through derivation", () => {
    const results = queryCatalog(catalog.discs, {
      search: "Brain Dead 13",
      year: "all",
      contentType: "demos",
      status: "all",
      sort: "date-asc",
    });
    expect(results.map((entry) => entry.id)).toContain("pcg-1995-07");
    const july = catalog.discs.find((entry) => entry.id === "pcg-1995-07")!;
    expect(july.demos).toEqual([]);
    expect(demoPreviewTitles(july)).toContain("Brain Dead 13 demo");
  });

  it("title links render as external links with source labels", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    expect(app).toContain('className="title-link"');
    expect(app).toContain("opens in a new tab");
  });
});

describe("title cards (v0.6.1)", () => {
  it("monograms strip demo suffixes and skip articles", () => {
    expect(monogramInitials("Brain Dead 13 demo")).toBe("BD");
    expect(monogramInitials("The Journeyman Project 2: Buried in Time demo")).toBe("JP");
    expect(monogramInitials("WinZip")).toBe("W");
    expect(monogramInitials("demo")).toBe("?");
  });

  it("tile variant is deterministic and in range", () => {
    for (const title of ["Brain Dead 13 demo", "WinZip", "Quake II demo"]) {
      expect(tileVariant(title)).toBe(tileVariant(title));
      expect(tileVariant(title)).toBeGreaterThanOrEqual(0);
      expect(tileVariant(title)).toBeLessThan(6);
    }
  });

  it("linked cards are whole-card external links, unlinked are not anchors", () => {
    const app = readFileSync(join(ROOT, "src", "App.tsx"), "utf8");
    expect(app).toContain('className="title-card is-linked"');
    expect(app).toContain('className="title-card"');
    expect(app).toContain("monogram-tile");
    expect(app).toContain("KindIcon");
    const css = readFileSync(join(ROOT, "src", "styles.css"), "utf8");
    expect(css).toContain(".title-card-grid");
    expect(css).toContain("a.title-card.is-linked:focus-visible");
  });
});
