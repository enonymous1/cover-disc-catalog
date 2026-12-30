/**
 * Catalog data contract (schema_version 1) and the pure search, filter,
 * and sort logic the viewer runs over it. The Python indexer emits this
 * shape; the UI never invents fields the indexer did not provide.
 */

export interface CatalogFile {
  path: string;
  size_bytes: number;
  modified: string | null;
  category: string;
  is_directory: boolean;
}

export interface Disc {
  id: string;
  issue: string | null;
  title: string | null;
  date: string | null;
  demos: string[];
  extras: string[];
  patches: string[];
  archive_url: string | null;
  notes: string | null;
  source_filename: string | null;
  sha256: string | null;
  size_bytes: number | null;
  volume_label: string | null;
  indexed: boolean;
  duplicate_hash?: boolean;
  files: CatalogFile[];
}

export interface Catalog {
  schema_version: number;
  source: string;
  discs: Disc[];
  warnings?: string[];
}

export type ContentType = "all" | "demos" | "extras" | "patches" | "files";
export type SortMode = "date-asc" | "date-desc" | "title";

export interface CatalogQuery {
  search: string;
  year: string; // "all" or a four-digit year
  contentType: ContentType;
  sort: SortMode;
}

export function discYear(disc: Disc): string | null {
  return disc.date ? disc.date.slice(0, 4) : null;
}

export function discTitle(disc: Disc): string {
  return disc.title ?? disc.volume_label ?? disc.source_filename ?? disc.id;
}

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export function formatDate(date: string | null): string {
  if (!date) return "Date unknown";
  const [year, month] = date.split("-");
  const monthName = month ? MONTHS[Number(month) - 1] : undefined;
  return monthName ? `${monthName} ${year}` : (year ?? date);
}

export function formatBytes(bytes: number | null): string {
  if (bytes === null) return "Not indexed yet";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unit = units[0] as string;
  for (let i = 1; i < units.length && value >= 1024; i += 1) {
    value /= 1024;
    unit = units[i] as string;
  }
  return `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${unit}`;
}

function searchableText(disc: Disc, contentType: ContentType): string {
  const parts: string[] = [discTitle(disc), disc.issue ?? "", disc.date ?? ""];
  if (contentType === "all" || contentType === "demos") parts.push(...disc.demos);
  if (contentType === "all" || contentType === "extras") parts.push(...disc.extras);
  if (contentType === "all" || contentType === "patches") parts.push(...disc.patches);
  if (contentType === "all" || contentType === "files") {
    parts.push(...disc.files.map((file) => file.path));
  }
  return parts.join("\n").toLowerCase();
}

function hasContentType(disc: Disc, contentType: ContentType): boolean {
  switch (contentType) {
    case "demos":
      return disc.demos.length > 0;
    case "extras":
      return disc.extras.length > 0;
    case "patches":
      return disc.patches.length > 0;
    case "files":
      return disc.files.length > 0;
    default:
      return true;
  }
}

export function queryCatalog(discs: Disc[], query: CatalogQuery): Disc[] {
  const terms = query.search.toLowerCase().split(/\s+/).filter(Boolean);
  const filtered = discs.filter((disc) => {
    if (query.year !== "all" && discYear(disc) !== query.year) return false;
    if (!hasContentType(disc, query.contentType)) return false;
    if (terms.length === 0) return true;
    const haystack = searchableText(disc, query.contentType);
    return terms.every((term) => haystack.includes(term));
  });
  const byDate = (a: Disc, b: Disc) =>
    (a.date ?? "9999").localeCompare(b.date ?? "9999") || discTitle(a).localeCompare(discTitle(b));
  switch (query.sort) {
    case "date-desc":
      return filtered.sort((a, b) => byDate(b, a));
    case "title":
      return filtered.sort((a, b) => discTitle(a).localeCompare(discTitle(b)));
    default:
      return filtered.sort(byDate);
  }
}

export interface CatalogStats {
  discs: number;
  demos: number;
  extras: number;
  patches: number;
  filesIndexed: number;
  indexedDiscs: number;
  totalSizeBytes: number | null;
  years: { year: string; count: number }[];
}

export function catalogStats(discs: Disc[]): CatalogStats {
  const knownSizes = discs
    .map((disc) => disc.size_bytes)
    .filter((size): size is number => size !== null);
  const yearCounts = new Map<string, number>();
  for (const disc of discs) {
    const year = discYear(disc);
    if (year) yearCounts.set(year, (yearCounts.get(year) ?? 0) + 1);
  }
  return {
    discs: discs.length,
    demos: discs.reduce((sum, disc) => sum + disc.demos.length, 0),
    extras: discs.reduce((sum, disc) => sum + disc.extras.length, 0),
    patches: discs.reduce((sum, disc) => sum + disc.patches.length, 0),
    filesIndexed: discs.reduce((sum, disc) => sum + disc.files.length, 0),
    indexedDiscs: discs.filter((disc) => disc.indexed).length,
    totalSizeBytes: knownSizes.length
      ? knownSizes.reduce((sum, size) => sum + size, 0)
      : null,
    years: [...yearCounts.entries()]
      .map(([year, count]) => ({ year, count }))
      .sort((a, b) => a.year.localeCompare(b.year)),
  };
}

export interface FileGroup {
  directory: string;
  files: CatalogFile[];
}

/** Group a flat file listing by top-level directory for the detail view. */
export function groupFiles(files: CatalogFile[]): FileGroup[] {
  const groups = new Map<string, CatalogFile[]>();
  for (const file of files) {
    if (file.is_directory) continue;
    const slash = file.path.indexOf("/");
    const directory = slash === -1 ? "(disc root)" : file.path.slice(0, slash);
    const list = groups.get(directory) ?? [];
    list.push(file);
    groups.set(directory, list);
  }
  return [...groups.entries()]
    .map(([directory, groupFilesList]) => ({
      directory,
      files: groupFilesList.sort((a, b) => a.path.localeCompare(b.path)),
    }))
    .sort((a, b) => a.directory.localeCompare(b.directory));
}

export function parseRoute(hash: string): { view: "home" } | { view: "disc"; id: string } {
  const match = /^#\/disc\/([a-z0-9-]+)$/.exec(hash);
  if (match && match[1]) return { view: "disc", id: match[1] };
  return { view: "home" };
}
