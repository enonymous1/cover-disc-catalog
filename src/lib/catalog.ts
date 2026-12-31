/**
 * Catalog data contract (schema_version 4) and the pure search, filter,
 * and sort logic the viewer runs over it. The Python indexer emits this
 * shape; the UI never invents fields the indexer did not provide.
 */

export interface CatalogFile {
  path: string;
  size_bytes: number;
  modified: string | null;
  category: string;
  is_directory: boolean;
  source_image?: string;
  sha256?: string | null;
  description_text?: string | null;
}

export interface ImageAccounting {
  image_bytes: number;
  file_bytes_on_disc: number;
  padding_bytes: number;
  sector_count: number;
  sector_size: number;
}

export interface CueTrack {
  number: number;
  mode: string;
  kind: "data" | "audio";
  pregap_frames: number | null;
  index_frames: Record<string, number>;
}

export interface TrackLayout {
  cue_filename?: string;
  files: { filename: string; file_type: string; tracks: CueTrack[] }[];
  track_count: number;
  data_tracks: number;
  audio_tracks: number;
}

export type ArchiveOrgStatusKind =
  | "unknown"
  | "exact-match"
  | "different-rip"
  | "mixed"
  | "available"
  | "not-found";

export interface ArchiveOrgImageStatus {
  filename: string;
  status: "exact-match" | "different-rip" | "not-found";
  identifier: string | null;
  url: string | null;
  their_filename: string | null;
  their_size_bytes: number | null;
  their_crc32: string | null;
  note: string | null;
}

export interface ArchiveOrgStatus {
  status: ArchiveOrgStatusKind;
  identifier: string | null;
  url: string | null;
  checked: string | null;
  note?: string | null;
  their_filename?: string | null;
  their_size_bytes?: number | null;
  their_crc32?: string | null;
  images?: ArchiveOrgImageStatus[];
}

export type DiscStatus = "owned" | "missing";
export type DiscFormat = "iso" | "bin-cue";

export interface ImageFile {
  filename: string;
  size_bytes: number;
  crc32: string | null;
  sha256: string | null;
  md5?: string | null;
  sha1?: string | null;
  modified: string | null;
  accounting?: ImageAccounting | null;
}

export interface DiscArchive {
  archive_bytes: number;
  ratio_pct: number | null;
  sha256: string | null;
  test_result: "pass" | "fail" | null;
}

export interface ContentsCategory {
  category: string;
  files: number;
  bytes: number;
}

export type DescriptionKind =
  | "demo"
  | "full game"
  | "patch"
  | "video"
  | "interface"
  | "redistributable"
  | "docs"
  | "other";
export type DescriptionConfidence = "confirmed" | "likely" | "unknown";

export interface TitleLink {
  url: string;
  source: "MobyGames" | "PCGamingWiki" | "Wikipedia";
}

export interface ContentsDescription {
  title: string;
  kind: DescriptionKind;
  confidence: DescriptionConfidence;
  basis: string;
  link?: TitleLink;
}

export interface DerivedItem {
  title: string;
  name: string;
  kind: DescriptionKind;
  confidence: "confirmed" | "likely";
  link?: TitleLink;
}

export interface DerivedContents {
  demos: DerivedItem[];
  extras: DerivedItem[];
  patches: DerivedItem[];
  identified: number;
  top_level_total: number;
}

export interface ContentsTopLevel {
  name: string;
  kind: "folder" | "file";
  files: number;
  directories: number;
  bytes: number;
  source_images: string[];
  categories?: string[];
  description?: ContentsDescription | null;
  on_disc_text?: string | null;
}

/**
 * Grouped contents summary shipped in the catalog. Granularity is
 * top-level entries plus category totals; the full per-file listing is
 * a lazy per-disc JSON file (listing_file), never silently truncated.
 */
export interface ContentsSummary {
  granularity: string;
  total_entries: number;
  total_files: number;
  total_directories: number;
  file_bytes: number;
  categories: ContentsCategory[];
  top_level: ContentsTopLevel[];
}

export interface Disc {
  id: string;
  issue: string | null;
  title: string | null;
  date: string | null;
  status: DiscStatus;
  approx_size_mb: number | null;
  demos: string[];
  extras: string[];
  patches: string[];
  archive_url: string | null;
  notes: string | null;
  source_filename: string | null;
  sha256: string | null;
  size_bytes: number | null;
  format: DiscFormat | null;
  issue_code: string | null;
  issue_code_source?: "filename" | "archive-org" | null;
  image_files: ImageFile[];
  multi_image: boolean;
  archive: DiscArchive | null;
  archive_file?: string | null;
  volume_label: string | null;
  track_layout?: TrackLayout[] | null;
  archive_org_status?: ArchiveOrgStatus | null;
  scan_errors?: string[];
  indexed: boolean;
  duplicate_hash?: boolean;
  files_indexed?: number | null;
  contents_summary?: ContentsSummary | null;
  derived_contents?: DerivedContents | null;
  listing_file?: string | null;
  files: CatalogFile[];
}

export interface DuplicateExample {
  path: string;
  size_bytes: number;
  occurrences: number;
  discs: number;
}

export interface ScanInfo {
  date: string | null;
  discs_indexed: number;
  files_listed: number;
  duplicates: {
    shared_contents: number;
    occurrences: number;
    method: { rule: string; cap_bytes: number; files_hashed: number; candidates_skipped_over_cap: number } | null;
    most_widespread: DuplicateExample[];
    largest: DuplicateExample[];
  } | null;
}

export interface Catalog {
  schema_version: number;
  source: string;
  discs: Disc[];
  warnings?: string[];
  scan?: ScanInfo | null;
  scan_errors?: string[];
}

export type ContentType = "all" | "demos" | "extras" | "patches" | "files";
export type StatusFilter = "all" | DiscStatus;
export type SortMode = "date-asc" | "date-desc" | "title";

export interface CatalogQuery {
  search: string;
  year: string; // "all" or a four-digit year
  contentType: ContentType;
  status: StatusFilter;
  sort: SortMode;
}

export function discYear(disc: Disc): string | null {
  return disc.date ? disc.date.slice(0, 4) : null;
}

/**
 * Card spine label: always the four-digit year so the chronological grid
 * scans uniformly. Issue codes live in the card meta line instead; a
 * hand-entered issue (7.1) on the spine read as a different kind of
 * number than its year neighbors.
 */
export function spineLabel(disc: Disc): string {
  return discYear(disc) ?? "?";
}

/**
 * Issue label for card and list meta lines. Hand-entered issue wins,
 * then the recorded issue code with its provenance, matching the detail
 * page fact grid wording. Null when neither is known.
 */
export function issueMetaLabel(disc: Disc): string | null {
  if (disc.issue) return `Issue ${disc.issue}`;
  if (disc.issue_code) {
    const source =
      disc.issue_code_source === "archive-org"
        ? "from Internet Archive match"
        : "from image filename";
    return `${disc.issue_code} (${source})`;
  }
  return null;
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

/** Approximate sizes transcribed from an archive listing, in MB (MiB). */
export function formatApproxMb(mb: number | null): string {
  if (mb === null) return "Size unknown";
  if (mb < 1024) return `~${Math.round(mb)} MB`;
  return `~${(mb / 1024).toFixed(1)} GB`;
}

export function discSizeLabel(disc: Disc): string {
  if (disc.size_bytes !== null) return formatBytes(disc.size_bytes);
  if (disc.approx_size_mb !== null) return formatApproxMb(disc.approx_size_mb);
  return disc.status === "missing" ? "No copy yet" : "Size unknown";
}

export function hasCatalogedContents(disc: Disc): boolean {
  return disc.demos.length + disc.extras.length + disc.patches.length > 0;
}

/**
 * Effective Demos/Extras/Patches counts for cards, list, and stats.
 * Hand-entered lists (April 2001, November 1996) are authoritative;
 * every other disc uses the lists derived from identified contents.
 * The two are never merged, so a count always has one provenance.
 */
export function contentCounts(disc: Disc): { demos: number; extras: number; patches: number } {
  if (hasCatalogedContents(disc)) {
    return { demos: disc.demos.length, extras: disc.extras.length, patches: disc.patches.length };
  }
  const derived = disc.derived_contents;
  return {
    demos: derived?.demos.length ?? 0,
    extras: derived?.extras.length ?? 0,
    patches: derived?.patches.length ?? 0,
  };
}

export function hasDerivedContents(disc: Disc): boolean {
  const counts = contentCounts(disc);
  return counts.demos + counts.extras + counts.patches > 0;
}

/** Demo titles for card chips: hand list, else derived identifications. */
export function demoPreviewTitles(disc: Disc): string[] {
  if (disc.demos.length > 0) return disc.demos;
  return (disc.derived_contents?.demos ?? []).map((item) => item.title);
}

function searchableText(disc: Disc, contentType: ContentType): string {
  const parts: string[] = [
    discTitle(disc),
    disc.issue ?? "",
    disc.issue_code ?? "",
    disc.date ?? "",
    disc.status,
    disc.format ?? "",
    disc.volume_label ?? "",
    ...disc.image_files.map((file) => file.filename),
  ];
  if (contentType === "all" || contentType === "demos") {
    parts.push(...disc.demos, ...(disc.derived_contents?.demos.map((i) => i.title) ?? []));
  }
  if (contentType === "all" || contentType === "extras") {
    parts.push(...disc.extras, ...(disc.derived_contents?.extras.map((i) => i.title) ?? []));
  }
  if (contentType === "all" || contentType === "patches") {
    parts.push(...disc.patches, ...(disc.derived_contents?.patches.map((i) => i.title) ?? []));
  }
  if (contentType === "all" || contentType === "files") {
    parts.push(...disc.files.map((file) => file.path));
    // The shipped catalog carries top-level contents names; the full
    // per-file paths live in the lazy listing on the detail page.
    parts.push(...(disc.contents_summary?.top_level.map((entry) => entry.name) ?? []));
    parts.push(
      ...(disc.contents_summary?.top_level.flatMap((entry) =>
        entry.description
          ? [entry.description.title, entry.description.kind]
          : entry.on_disc_text
            ? [entry.on_disc_text]
            : [],
      ) ?? []),
    );
    parts.push(...(disc.contents_summary?.categories.map((entry) => entry.category) ?? []));
  }
  return parts.join("\n").toLowerCase();
}

function hasContentType(disc: Disc, contentType: ContentType): boolean {
  switch (contentType) {
    case "demos":
      return contentCounts(disc).demos > 0;
    case "extras":
      return contentCounts(disc).extras > 0;
    case "patches":
      return contentCounts(disc).patches > 0;
    case "files":
      return disc.indexed;
    default:
      return true;
  }
}

export function queryCatalog(discs: Disc[], query: CatalogQuery): Disc[] {
  const terms = query.search.toLowerCase().split(/\s+/).filter(Boolean);
  const filtered = discs.filter((disc) => {
    if (query.year !== "all" && discYear(disc) !== query.year) return false;
    if (query.status !== "all" && disc.status !== query.status) return false;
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
  owned: number;
  missing: number;
  approxTotalMb: number | null;
  demos: number;
  extras: number;
  patches: number;
  filesIndexed: number;
  indexedDiscs: number;
  totalSizeBytes: number | null;
  archiveTotalBytes: number | null;
  isoDiscs: number;
  binCueDiscs: number;
  archiveOrgExactImages: number;
  archiveOrgComparedImages: number;
  years: YearCount[];
}

export interface YearCount {
  year: string;
  count: number;
  owned: number;
  missing: number;
}

export function catalogStats(discs: Disc[]): CatalogStats {
  const knownSizes = discs
    .map((disc) => disc.size_bytes)
    .filter((size): size is number => size !== null);
  const yearCounts = new Map<string, YearCount>();
  for (const disc of discs) {
    const year = discYear(disc);
    if (!year) continue;
    const entry = yearCounts.get(year) ?? { year, count: 0, owned: 0, missing: 0 };
    entry.count += 1;
    entry[disc.status] += 1;
    yearCounts.set(year, entry);
  }
  const approxSizes = discs
    .filter((disc) => disc.status === "owned")
    .map((disc) => disc.approx_size_mb)
    .filter((size): size is number => size !== null);
  return {
    discs: discs.length,
    owned: discs.filter((disc) => disc.status === "owned").length,
    missing: discs.filter((disc) => disc.status === "missing").length,
    approxTotalMb: approxSizes.length
      ? approxSizes.reduce((sum, size) => sum + size, 0)
      : null,
    demos: discs.reduce((sum, disc) => sum + contentCounts(disc).demos, 0),
    extras: discs.reduce((sum, disc) => sum + contentCounts(disc).extras, 0),
    patches: discs.reduce((sum, disc) => sum + contentCounts(disc).patches, 0),
    filesIndexed: discs.reduce(
      (sum, disc) => sum + (disc.files_indexed ?? disc.files.length),
      0,
    ),
    indexedDiscs: discs.filter((disc) => disc.indexed).length,
    totalSizeBytes: knownSizes.length
      ? knownSizes.reduce((sum, size) => sum + size, 0)
      : null,
    archiveTotalBytes: discs.some((disc) => disc.archive !== null)
      ? discs.reduce((sum, disc) => sum + (disc.archive?.archive_bytes ?? 0), 0)
      : null,
    isoDiscs: discs.filter((disc) => disc.format === "iso").length,
    binCueDiscs: discs.filter((disc) => disc.format === "bin-cue").length,
    archiveOrgExactImages: discs.reduce(
      (sum, disc) =>
        sum +
        (disc.archive_org_status?.images ?? []).filter(
          (image) => image.status === "exact-match",
        ).length,
      0,
    ),
    archiveOrgComparedImages: discs.reduce(
      (sum, disc) => sum + (disc.archive_org_status?.images ?? []).length,
      0,
    ),
    years: [...yearCounts.values()].sort((a, b) => a.year.localeCompare(b.year)),
  };
}

export interface TimelineGroups {
  main: YearCount[];
  outliers: YearCount[];
}

/** Rem of timeline bar height per disc, so heights encode counts exactly. */
export const TIMELINE_UNIT_REM = 0.24;

export interface TimelineBarHeights {
  ownedRem: number;
  missingRem: number;
  totalRem: number;
}

/**
 * Stacked bar segment heights for one year: owned discs form the solid
 * segment, missing discs the hollow segment on top, and the total is
 * strictly proportional to the disc count.
 */
export function timelineBarHeights(entry: YearCount): TimelineBarHeights {
  return {
    ownedRem: entry.owned * TIMELINE_UNIT_REM,
    missingRem: entry.missing * TIMELINE_UNIT_REM,
    totalRem: entry.count * TIMELINE_UNIT_REM,
  };
}

/**
 * Split year counts into the main contiguous run and far outliers, so a
 * lone placeholder years after the collection ends (for example a 2005
 * empty folder after a 1995 to 2001 run) does not stretch the timeline.
 */
export function timelineGroups(years: YearCount[]): TimelineGroups {
  if (years.length === 0) return { main: [], outliers: [] };
  const sorted = [...years].sort((a, b) => a.year.localeCompare(b.year));
  const main = [sorted[0] as YearCount];
  const outliers: YearCount[] = [];
  for (const entry of sorted.slice(1)) {
    const previous = main[main.length - 1] as YearCount;
    if (outliers.length === 0 && Number(entry.year) - Number(previous.year) <= 2) {
      main.push(entry);
    } else {
      outliers.push(entry);
    }
  }
  return { main, outliers };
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

/** Exact byte totals shown in GiB with two decimals, for archive stats. */
export function formatGiB(bytes: number | null): string {
  if (bytes === null) return "Unknown";
  return `${(bytes / 1024 ** 3).toFixed(2)} GiB`;
}

export function formatLabel(disc: Disc): string {
  if (disc.format === "iso") return disc.multi_image ? "ISO, two images" : "ISO";
  if (disc.format === "bin-cue") return disc.multi_image ? "BIN/CUE, two pairs" : "BIN/CUE";
  return "Unknown";
}

export function trackLayoutSummary(disc: Disc): string | null {
  if (!disc.track_layout || disc.track_layout.length === 0) return null;
  return disc.track_layout
    .map((layout) => {
      const parts = [`${layout.track_count} track${layout.track_count === 1 ? "" : "s"}`];
      if (layout.data_tracks) parts.push(`${layout.data_tracks} data`);
      if (layout.audio_tracks) parts.push(`${layout.audio_tracks} audio`);
      return parts.join(", ");
    })
    .join("; ");
}

export function archiveOrgStatusLabel(disc: Disc): string | null {
  const status = disc.archive_org_status?.status;
  switch (status) {
    case "exact-match":
      return "Exact match on the Internet Archive";
    case "different-rip":
      return "Same disc there, different rip";
    case "mixed":
      return "One image exact there, one a different rip";
    case "available":
      return "Available on the Internet Archive";
    case "not-found":
      return "Not found on the Internet Archive";
    default:
      return null;
  }
}

/** Short card indicator, or null when there is nothing honest to show. */
export function archiveOrgCardBadge(disc: Disc): string | null {
  switch (disc.archive_org_status?.status) {
    case "exact-match":
      return "IA exact";
    case "different-rip":
      return "IA diff. rip";
    case "mixed":
      return "IA mixed";
    case "available":
      return "IA available";
    default:
      return null;
  }
}

export type CatalogViewMode = "grid" | "list";
export const VIEW_STORAGE_KEY = "cover-disc-catalog-view";

export function loadViewMode(storage: Pick<Storage, "getItem">): CatalogViewMode {
  return storage.getItem(VIEW_STORAGE_KEY) === "list" ? "list" : "grid";
}

export function saveViewMode(
  storage: Pick<Storage, "setItem">,
  mode: CatalogViewMode,
): void {
  storage.setItem(VIEW_STORAGE_KEY, mode);
}

export type DiscTableSortKey =
  | "date"
  | "title"
  | "size"
  | "format"
  | "ratio"
  | "files"
  | "archive-org";
export type SortDirection = "asc" | "desc";

function discTableValue(disc: Disc, key: DiscTableSortKey): string | number | null {
  switch (key) {
    case "date":
      return disc.date;
    case "title":
      return discTitle(disc).toLowerCase();
    case "size":
      return disc.size_bytes;
    case "format":
      return disc.status === "missing" ? null : formatLabel(disc);
    case "ratio":
      return disc.archive?.ratio_pct ?? null;
    case "files":
      return disc.files_indexed ?? null;
    case "archive-org":
      return archiveOrgStatusLabel(disc);
  }
}

/** Sort the filtered discs for the table view; input is not mutated. */
export function sortDiscsForTable(
  discs: Disc[],
  key: DiscTableSortKey,
  direction: SortDirection,
): Disc[] {
  const sign = direction === "asc" ? 1 : -1;
  return [...discs].sort((a, b) => {
    const av = discTableValue(a, key);
    const bv = discTableValue(b, key);
    // Unknown values sort last in both directions, never first.
    if (av === null || bv === null) {
      if (av === bv) return discTitle(a).localeCompare(discTitle(b));
      return av === null ? 1 : -1;
    }
    const compared =
      typeof av === "number" && typeof bv === "number"
        ? av - bv
        : String(av).localeCompare(String(bv));
    return sign * compared || discTitle(a).localeCompare(discTitle(b));
  });
}

export type ListingSortKey = "name" | "size" | "modified" | "category";

/** Sort a full file listing; folders stay distinguishable by name. */
export function sortListingFiles(
  files: CatalogFile[],
  key: ListingSortKey,
  direction: SortDirection,
): CatalogFile[] {
  const sign = direction === "asc" ? 1 : -1;
  const value = (file: CatalogFile): string | number => {
    switch (key) {
      case "name":
        return file.path.toLowerCase();
      case "size":
        return file.size_bytes;
      case "modified":
        return file.modified ?? "";
      case "category":
        return file.is_directory ? "folder" : file.category;
    }
  };
  return [...files].sort((a, b) => {
    const av = value(a);
    const bv = value(b);
    const compared =
      typeof av === "number" && typeof bv === "number"
        ? av - bv
        : String(av).localeCompare(String(bv));
    return sign * compared || a.path.localeCompare(b.path);
  });
}

export interface DiscNeighbors {
  previous: Disc | null;
  next: Disc | null;
}

/** Chronological neighbors, missing placeholders included in sequence. */
export function discNeighbors(discs: Disc[], id: string): DiscNeighbors {
  const ordered = [...discs].sort(
    (a, b) =>
      (a.date ?? "9999").localeCompare(b.date ?? "9999") ||
      discTitle(a).localeCompare(discTitle(b)),
  );
  const index = ordered.findIndex((disc) => disc.id === id);
  if (index === -1) return { previous: null, next: null };
  return {
    previous: ordered[index - 1] ?? null,
    next: ordered[index + 1] ?? null,
  };
}

/** Generated monogram for a title card: initials of the first two
 * significant words, suffixes like demo/trial stripped. No artwork,
 * no logos, just type in the site palette. */
export function monogramInitials(title: string): string {
  const cleaned = title
    .replace(/\b(demo|trial|shareware)\b/gi, " ")
    .replace(/[^A-Za-z0-9 ]/g, " ");
  const words = cleaned.split(/\s+/).filter((word) => word && !/^(the|a|an|of)$/i.test(word));
  if (words.length === 0) return "?";
  return words
    .slice(0, 2)
    .map((word) => (word[0] ?? "?").toUpperCase())
    .join("");
}

/** Deterministic tile color variant (0-5) from the title, stable
 * across renders and visits, within the one site palette. */
export function tileVariant(title: string): number {
  let hash = 0;
  for (let i = 0; i < title.length; i += 1) {
    hash = (hash * 31 + title.charCodeAt(i)) >>> 0;
  }
  return hash % 6;
}
