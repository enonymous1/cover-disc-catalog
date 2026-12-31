import { useEffect, useMemo, useRef, useState, type ReactElement } from "react";
import {
  archiveOrgCardBadge,
  archiveOrgStatusLabel,
  catalogStats,
  discNeighbors,
  discSizeLabel,
  discTitle,
  formatBytes,
  formatGiB,
  formatLabel,
  formatDate,
  contentCounts,
  demoPreviewTitles,
  hasCatalogedContents,
  hasDerivedContents,
  issueMetaLabel,
  loadViewMode,
  monogramInitials,
  parseRoute,
  queryCatalog,
  saveViewMode,
  sortDiscsForTable,
  sortListingFiles,
  spineLabel,
  timelineBarHeights,
  tileVariant,
  timelineGroups,
  trackLayoutSummary,
  type Catalog,
  type CatalogFile,
  type CatalogViewMode,
  type DiscTableSortKey,
  type ListingSortKey,
  type SortDirection,
  type ContentType,
  type DerivedItem,
  type Disc,
  type SortMode,
  type StatusFilter,
} from "./lib/catalog";
import {
  loadThemeMode,
  resolveTheme,
  saveThemeMode,
  THEME_MODES,
  type ThemeMode,
} from "./lib/theme";

const CATALOG_URL = `${import.meta.env.BASE_URL}catalog.json?v=0.6.1`;

function ThemeIcon({ mode }: { mode: ThemeMode }) {
  if (mode === "light") {
    return (
      <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none"
        stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
      </svg>
    );
  }
  if (mode === "dark") {
    return (
      <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none"
        stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none" />
    </svg>
  );
}

function ThemeControl() {
  const [mode, setMode] = useState<ThemeMode>(() => loadThemeMode(window.localStorage));
  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      document.documentElement.dataset.theme = resolveTheme(mode, media.matches);
      document.documentElement.dataset.themeMode = mode;
    };
    apply();
    saveThemeMode(window.localStorage, mode);
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [mode]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const labels: Record<ThemeMode, string> = { light: "Light", dark: "Dark", auto: "Auto" };
  return (
    <div className="theme-control" ref={menuRef}>
      <button
        type="button"
        className="theme-button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Theme: ${labels[mode]}. Change theme`}
        onClick={() => setOpen((value) => !value)}
      >
        <ThemeIcon mode={mode} />
      </button>
      {open && (
        <div className="theme-menu" role="menu" aria-label="Theme">
          {THEME_MODES.map((option) => (
            <button
              key={option}
              type="button"
              role="menuitemradio"
              aria-checked={mode === option}
              className="theme-option"
              onClick={() => {
                setMode(option);
                setOpen(false);
              }}
            >
              <ThemeIcon mode={option} />
              <span>{labels[option]}</span>
              {mode === option && (
                <span className="theme-check" aria-hidden="true">
                  ✓
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function DiscCard({ disc }: { disc: Disc }) {
  const demoTitles = demoPreviewTitles(disc);
  const preview = demoTitles.slice(0, 4);
  const remaining = demoTitles.length - preview.length;
  const counts = contentCounts(disc);
  const missing = disc.status === "missing";
  return (
    <article className={missing ? "disc-card is-missing" : "disc-card"}>
      <div className="disc-spine" aria-hidden="true">
        <span>{spineLabel(disc)}</span>
      </div>
      <div className="disc-card-body">
        <p className="disc-date">
          {formatDate(disc.date)}
          {missing && <span className="status-badge">Missing</span>}
          {archiveOrgCardBadge(disc) && (
            <span className="status-badge ia-badge">{archiveOrgCardBadge(disc)}</span>
          )}
        </p>
        <h3>
          <a href={`#/disc/${disc.id}`}>{discTitle(disc)}</a>
        </h3>
        <p className="disc-counts">
          {missing
            ? "Empty archive folder: missing or wanted placeholder"
            : hasDerivedContents(disc)
              ? `${counts.demos} demo${counts.demos === 1 ? "" : "s"} · ${counts.extras} extra${counts.extras === 1 ? "" : "s"} · ${counts.patches} patch${counts.patches === 1 ? "" : "es"} · ${formatLabel(disc)} · ${discSizeLabel(disc)}`
              : disc.indexed
                ? `Contents indexed · ${formatLabel(disc)} · ${discSizeLabel(disc)}`
                : `Contents not cataloged yet · ${formatLabel(disc)} · ${discSizeLabel(disc)}`}
          {!missing &&
            (disc.indexed
              ? ` · ${(disc.files_indexed ?? disc.files.length).toLocaleString()} entries indexed`
              : disc.image_files.length > 0
                ? ` · ${disc.image_files.length} image file${disc.image_files.length === 1 ? "" : "s"}`
                : " · not indexed yet")}
          {issueMetaLabel(disc) ? ` · ${issueMetaLabel(disc)}` : ""}
        </p>
        {preview.length > 0 && (
          <ul className="chip-list" aria-label="Some demos on this disc">
            {preview.map((demo) => (
              <li key={demo} className="chip">
                {demo}
              </li>
            ))}
            {remaining > 0 && <li className="chip chip-more">+{remaining} more</li>}
          </ul>
        )}
      </div>
    </article>
  );
}

type TitleCardKind = "demo" | "extra" | "patch" | "video" | "tool" | "other";

function KindIcon({ kind }: { kind: TitleCardKind }) {
  const paths: Record<TitleCardKind, ReactElement> = {
    demo: <path d="M8 5v14l11-7z" fill="currentColor" stroke="none" />,
    video: (
      <>
        <rect x="3" y="6" width="18" height="12" rx="2" />
        <path d="M10 9.5v5l4.5-2.5z" fill="currentColor" stroke="none" />
      </>
    ),
    tool: <path d="M14.5 6.5a4 4 0 0 1 5.2-3.8l-2.6 2.6 1 2.4 2.4 1a4 4 0 0 1-5 4L7 21.2a2 2 0 0 1-2.8-2.8l8.5-8.5a4 4 0 0 1 1.8-3.4z" />,
    patch: (
      <>
        <rect x="3" y="8" width="18" height="8" rx="4" transform="rotate(-30 12 12)" />
        <circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none" />
      </>
    ),
    extra: <path d="M12 3l2.2 5.3L20 9l-4.2 3.9 1.1 5.8L12 15.9l-4.9 2.8 1.1-5.8L4 9l5.8-.7z" />,
    other: <circle cx="12" cy="12" r="8" />,
  };
  return (
    <svg
      className="kind-icon"
      viewBox="0 0 24 24"
      width="15"
      height="15"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinejoin="round"
    >
      {paths[kind]}
    </svg>
  );
}

interface TitleCardProps {
  title: string;
  kind: TitleCardKind;
  kindLabel: string;
  confidence?: "confirmed" | "likely";
  sourceName?: string | undefined;
  link?: { url: string; source: string } | undefined;
  subline?: string;
}

function TitleCard({ title, kind, kindLabel, confidence, sourceName, link, subline }: TitleCardProps) {
  const body = (
    <>
      <span className={`monogram-tile tile-${tileVariant(title)}`} aria-hidden="true">
        {monogramInitials(title)}
      </span>
      <span className="title-card-body">
        <span className="title-card-header">
          {title}
          {link && <span aria-hidden="true"> ↗</span>}
        </span>
        <span className="title-card-meta">
          <KindIcon kind={kind} />
          <span className="description-kind">{kindLabel}</span>
          {confidence === "likely" && <span className="confidence-label">likely</span>}
          {sourceName && <span className="title-card-source">{sourceName}</span>}
          {subline && <span className="mono derived-name">{subline}</span>}
        </span>
      </span>
    </>
  );
  return (
    <li>
      {link ? (
        <a
          className="title-card is-linked"
          href={link.url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`${title} on ${link.source} (opens in a new tab)`}
        >
          {body}
        </a>
      ) : (
        <div className="title-card">{body}</div>
      )}
    </li>
  );
}

function ContentSection({
  title,
  items,
  kind,
}: {
  title: string;
  items: string[];
  kind: TitleCardKind;
}) {
  if (items.length === 0) return null;
  return (
    <section className="detail-section" aria-label={title}>
      <h3>
        {title} <span className="section-count">({items.length})</span>
      </h3>
      <ul className="title-card-grid">
        {items.map((item) => (
          <TitleCard key={item} title={item} kind={kind} kindLabel={kind} />
        ))}
      </ul>
    </section>
  );
}

function derivedCardKind(item: DerivedItem): TitleCardKind {
  if (item.kind === "demo" || item.kind === "full game") return "demo";
  if (item.kind === "patch") return "patch";
  if (item.kind === "video") return "video";
  return "tool";
}

function DerivedSection({ title, items }: { title: string; items: DerivedItem[] }) {
  if (items.length === 0) return null;
  return (
    <section className="detail-section" aria-label={title}>
      <h3>
        {title} <span className="section-count">({items.length})</span>
      </h3>
      <ul className="title-card-grid">
        {items.map((item) => (
          <TitleCard
            key={`${item.name}-${item.title}`}
            title={item.title}
            kind={derivedCardKind(item)}
            kindLabel={item.kind}
            confidence={item.confidence}
            sourceName={item.link?.source}
            link={item.link}
            subline={item.name}
          />
        ))}
      </ul>
    </section>
  );
}

interface ListingPayload {
  disc_id: string;
  total_entries: number;
  files: CatalogFile[];
}

const LISTING_RENDER_CAP = 500;

function LazyListing({ disc }: { disc: Disc }) {
  const [listing, setListing] = useState<ListingPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState("");
  const sort = useSortState<ListingSortKey>("name");

  const load = () => {
    if (!disc.listing_file || loading) return;
    setLoading(true);
    fetch(`${import.meta.env.BASE_URL}${disc.listing_file}?v=0.6.1`)
      .then((response) => {
        if (!response.ok) throw new Error(`listing returned ${response.status}`);
        return response.json() as Promise<ListingPayload>;
      })
      .then((data) => setListing(data))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Could not load the listing."),
      )
      .finally(() => setLoading(false));
  };

  if (!listing) {
    return (
      <>
        <p className="hint">
          The full listing for this disc (
          {(disc.files_indexed ?? 0).toLocaleString()} entries) is a separate data file so
          the catalog itself stays small. It loads only when asked.
        </p>
        <button type="button" className="archive-link listing-button" onClick={load} disabled={loading}>
          {loading ? "Loading listing..." : "Load full file listing"}
        </button>
        {error && (
          <p className="warning-note" role="alert">
            The listing could not be loaded ({error}).
          </p>
        )}
      </>
    );
  }

  const terms = filter.toLowerCase().split(/\s+/).filter(Boolean);
  const matches = listing.files.filter(
    (file) =>
      terms.length === 0 || terms.every((term) => file.path.toLowerCase().includes(term)),
  );
  const sorted = sortListingFiles(matches, sort.key, sort.direction);
  const shown = sorted.slice(0, LISTING_RENDER_CAP);
  const header = (label: string, key: ListingSortKey, className?: string) => (
    <SortableHeader
      label={label}
      sortKey={key}
      activeKey={sort.key}
      direction={sort.direction}
      onSort={sort.onSort}
      className={className}
    />
  );
  return (
    <>
      <div className="control listing-filter">
        <label htmlFor="listing-filter">Filter listing</label>
        <input
          id="listing-filter"
          type="search"
          value={filter}
          placeholder="setup, directx, .avi"
          onChange={(event) => setFilter(event.target.value)}
        />
      </div>
      <p className="result-count" role="status">
        {matches.length.toLocaleString()} of {listing.total_entries.toLocaleString()} entries
        {matches.length > shown.length
          ? `, showing the first ${shown.length} (filter to narrow)`
          : ""}
      </p>
      <div className="table-wrap">
        <table className="listing-table">
          <caption className="visually-hidden">
            Full file listing in a sortable table. Activate a column heading to sort.
          </caption>
          <thead>
            <tr>
              {header("Name", "name")}
              {header("Size", "size", "col-size")}
              {header("Modified", "modified", "col-modified")}
              {header("Category", "category", "col-category")}
            </tr>
          </thead>
          <tbody>
            {shown.map((file) => (
              <tr key={`${file.source_image ?? ""}:${file.path}`}>
                <td className="mono">
                  {file.is_directory ? "Folder: " : ""}
                  {file.path}
                  {file.is_directory ? "/" : ""}
                  {file.description_text && (
                    <span className="description-basis">{file.description_text}</span>
                  )}
                </td>
                <td className="col-size">
                  {file.is_directory ? "folder" : formatBytes(file.size_bytes)}
                </td>
                <td className="col-modified">{file.modified ? file.modified.slice(0, 10) : ""}</td>
                <td className="col-category">{file.is_directory ? "folder" : file.category}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function CopyHashButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="copy-button"
      aria-label={`Copy ${label}`}
      onClick={() => {
        void navigator.clipboard?.writeText(value).then(() => {
          setCopied(true);
          window.setTimeout(() => setCopied(false), 2000);
        });
      }}
    >
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

function SortableHeader<K extends string>({
  label,
  sortKey,
  activeKey,
  direction,
  onSort,
  className,
}: {
  label: string;
  sortKey: K;
  activeKey: K;
  direction: SortDirection;
  onSort: (key: K) => void;
  className?: string | undefined;
}) {
  const active = activeKey === sortKey;
  return (
    <th
      scope="col"
      className={className}
      aria-sort={active ? (direction === "asc" ? "ascending" : "descending") : undefined}
    >
      <button type="button" className="sort-button" onClick={() => onSort(sortKey)}>
        {label}
        <span aria-hidden="true">{active ? (direction === "asc" ? " ↑" : " ↓") : ""}</span>
      </button>
    </th>
  );
}

function useSortState<K extends string>(initialKey: K) {
  const [key, setKey] = useState<K>(initialKey);
  const [direction, setDirection] = useState<SortDirection>("asc");
  const onSort = (next: K) => {
    if (next === key) {
      setDirection(direction === "asc" ? "desc" : "asc");
    } else {
      setKey(next);
      setDirection("asc");
    }
  };
  return { key, direction, onSort };
}

function DiscTable({ discs }: { discs: Disc[] }) {
  const sort = useSortState<DiscTableSortKey>("date");
  const rows = useMemo(
    () => sortDiscsForTable(discs, sort.key, sort.direction),
    [discs, sort.key, sort.direction],
  );
  const header = (label: string, key: DiscTableSortKey, className?: string) => (
    <SortableHeader
      label={label}
      sortKey={key}
      activeKey={sort.key}
      direction={sort.direction}
      onSort={sort.onSort}
      className={className}
    />
  );
  return (
    <div className="table-wrap">
      <table className="disc-table">
        <caption className="visually-hidden">
          Discs in a sortable table. Activate a column heading to sort.
        </caption>
        <thead>
          <tr>
            {header("Date", "date")}
            {header("Title", "title")}
            {header("Size", "size", "col-size")}
            {header("Format", "format", "col-format")}
            {header("Archive ratio", "ratio", "col-ratio")}
            {header("Entries indexed", "files", "col-files")}
            {header("Archive.org", "archive-org", "col-ia")}
          </tr>
        </thead>
        <tbody>
          {rows.map((disc) => (
            <tr key={disc.id} className={disc.status === "missing" ? "is-missing" : undefined}>
              <td className="cell-date">{formatDate(disc.date)}</td>
              <td>
                <a href={`#/disc/${disc.id}`}>{discTitle(disc)}</a>
                {disc.status === "missing" && <span className="status-badge">Missing</span>}
                <span className="cell-sub">
                  {formatLabel(disc)}
                  {disc.archive?.ratio_pct != null ? ` · ${disc.archive.ratio_pct}% archive` : ""}
                  {disc.files_indexed != null
                    ? ` · ${disc.files_indexed.toLocaleString()} entries`
                    : ""}
                  {archiveOrgCardBadge(disc) ? ` · ${archiveOrgCardBadge(disc)}` : ""}
                  {issueMetaLabel(disc) ? ` · ${issueMetaLabel(disc)}` : ""}
                </span>
              </td>
              <td className="col-size">{discSizeLabel(disc)}</td>
              <td className="col-format">
                {disc.status === "missing" ? "No copy yet" : formatLabel(disc)}
              </td>
              <td className="col-ratio">
                {disc.archive?.ratio_pct != null ? `${disc.archive.ratio_pct}%` : "None yet"}
              </td>
              <td className="col-files">
                {disc.files_indexed != null ? disc.files_indexed.toLocaleString() : "Not indexed"}
              </td>
              <td className="col-ia">{archiveOrgStatusLabel(disc) ?? "Not compared"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const TOP_LEVEL_PAGE = 15;

function ContentsSummarySection({ disc }: { disc: Disc }) {
  const summary = disc.contents_summary;
  const [category, setCategory] = useState<string>("all");
  const [showAll, setShowAll] = useState(false);
  if (!summary) return null;
  const rows =
    category === "all"
      ? summary.top_level
      : summary.top_level.filter((entry) =>
          (entry.categories ?? []).includes(category),
        );
  const shown = showAll ? rows : rows.slice(0, TOP_LEVEL_PAGE);
  return (
    <>
      <p className="hint">
        Grouped summary from the 2026-12-31 indexer scan: category totals and one row per
        top-level folder or root file. Categories are a heuristic guess from file names and
        extensions. Identified folders show a display title with its confidence; unidentified
        folders keep their on-disc name only. The full per-file listing loads below on request.
      </p>
      <div className="chip-list" role="group" aria-label="Filter contents by file category">
        <button
          type="button"
          className={category === "all" ? "chip chip-button is-active" : "chip chip-button"}
          aria-pressed={category === "all"}
          onClick={() => setCategory("all")}
        >
          all: {summary.total_files.toLocaleString()} files
        </button>
        {summary.categories.map((entry) => (
          <button
            key={entry.category}
            type="button"
            className={
              category === entry.category ? "chip chip-button is-active" : "chip chip-button"
            }
            aria-pressed={category === entry.category}
            onClick={() => setCategory(category === entry.category ? "all" : entry.category)}
          >
            {entry.category}: {entry.files.toLocaleString()} · {formatBytes(entry.bytes)}
          </button>
        ))}
      </div>
      <p className="result-count" role="status">
        {rows.length} of {summary.top_level.length} top-level entries
        {category !== "all" ? ` containing ${category} files` : ""}
      </p>
      <ul className="file-list top-level-list">
        {shown.map((entry) => (
          <li key={`${entry.name}-${entry.source_images.join(",")}`}>
            <span className="top-level-name">
              {entry.description ? (
                <>
                  {entry.description.link ? (
                    <a
                      className="title-link"
                      href={entry.description.link.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={`${entry.description.title} on ${entry.description.link.source} (opens in a new tab)`}
                    >
                      <strong>{entry.description.title}</strong>{" "}
                      <span aria-hidden="true">↗</span>
                    </a>
                  ) : (
                    <strong>{entry.description.title}</strong>
                  )}{" "}
                  <span className="mono">
                    {entry.name}
                    {entry.kind === "folder" ? "/" : ""}
                  </span>{" "}
                  <span className="description-kind">{entry.description.kind}</span>
                  {entry.description.confidence !== "confirmed" && (
                    <span className="confidence-label">{entry.description.confidence}</span>
                  )}
                  <span className="description-basis">{entry.description.basis}</span>
                </>
              ) : (
                <>
                  <span className="mono">
                    {entry.name}
                    {entry.kind === "folder" ? "/" : ""}
                  </span>
                  {entry.on_disc_text && (
                    <span className="description-basis">
                      On-disc readme: {entry.on_disc_text}
                    </span>
                  )}
                </>
              )}
            </span>
            <span className="file-meta">
              {entry.files.toLocaleString()} file{entry.files === 1 ? "" : "s"} ·{" "}
              {formatBytes(entry.bytes)}
              {disc.multi_image && entry.source_images.length > 0
                ? ` · ${entry.source_images.join(", ")}`
                : ""}
            </span>
          </li>
        ))}
      </ul>
      {rows.length > TOP_LEVEL_PAGE && (
        <button
          type="button"
          className="archive-link listing-button"
          aria-expanded={showAll}
          onClick={() => setShowAll(!showAll)}
        >
          {showAll ? "Show fewer entries" : `Show all ${rows.length} entries`}
        </button>
      )}
    </>
  );
}

function DiscDetail({ disc, discs }: { disc: Disc; discs: Disc[] }) {
  const neighbors = discNeighbors(discs, disc.id);
  const archiveSha = disc.archive?.sha256 ?? disc.sha256;
  return (
    <main className="page">
      <nav className="disc-nav" aria-label="Disc navigation">
        <a href="#/" className="back-link">
          ← All discs
        </a>
        <span className="disc-nav-neighbors">
          {neighbors.previous ? (
            <a href={`#/disc/${neighbors.previous.id}`} rel="prev">
              ← {discTitle(neighbors.previous)}
            </a>
          ) : (
            <span aria-hidden="true" />
          )}
          {neighbors.next && (
            <a href={`#/disc/${neighbors.next.id}`} rel="next">
              {discTitle(neighbors.next)} →
            </a>
          )}
        </span>
      </nav>
      <header className="detail-header">
        <p className="disc-date">
          {formatDate(disc.date)}
          {disc.issue ? ` · Issue ${disc.issue}` : ""}
        </p>
        <h2>{discTitle(disc)}</h2>
        <dl className="fact-grid">
          <div>
            <dt>Status</dt>
            <dd>{disc.status === "missing" ? "Missing (empty folder)" : "Owned"}</dd>
          </div>
          <div>
            <dt>Disc size</dt>
            <dd>
              {discSizeLabel(disc)}
              {disc.size_bytes === null && disc.approx_size_mb !== null
                ? " (approximate, from earlier archive listing)"
                : ""}
            </dd>
          </div>
          <div>
            <dt>Image format</dt>
            <dd>{disc.status === "missing" ? "No copy yet" : formatLabel(disc)}</dd>
          </div>
          <div>
            <dt>Issue code</dt>
            <dd>
              {disc.issue_code
                ? `${disc.issue_code} (${disc.issue_code_source === "archive-org" ? "from Internet Archive match" : "from image filename"})`
                : disc.issue
                  ? `Issue ${disc.issue}`
                  : "Not recorded"}
            </dd>
          </div>
          <div>
            <dt>Per-disc archive</dt>
            <dd>
              {disc.archive
                ? `${formatBytes(disc.archive.archive_bytes)} (${disc.archive.ratio_pct ?? "?"}% of source, test ${disc.archive.test_result ?? "unknown"})`
                : "None yet"}
            </dd>
          </div>
          <div className="fact-wide">
            <dt>Archive SHA-256</dt>
            <dd className="hash-value">
              <span className="mono">{archiveSha ?? "Not recorded yet"}</span>
              {archiveSha && <CopyHashButton value={archiveSha} label="archive SHA-256" />}
            </dd>
          </div>
          <div>
            <dt>Volume label</dt>
            <dd>{disc.volume_label ?? "Not indexed yet"}</dd>
          </div>
          <div>
            <dt>Entries indexed</dt>
            <dd>
              {disc.indexed && disc.contents_summary
                ? `${disc.contents_summary.total_entries.toLocaleString()} entries (${disc.contents_summary.total_files.toLocaleString()} files + ${disc.contents_summary.total_directories.toLocaleString()} folders)`
                : disc.indexed
                  ? `${(disc.files_indexed ?? disc.files.length).toLocaleString()} entries`
                  : "Not indexed yet"}
            </dd>
          </div>
          <div>
            <dt>Track layout</dt>
            <dd>
              {trackLayoutSummary(disc) ??
                (disc.status === "missing"
                  ? "No copy yet"
                  : disc.format === "bin-cue"
                    ? "Not indexed yet"
                    : "Single data track (ISO)")}
            </dd>
          </div>
          <div className="fact-wide">
            <dt>Internet Archive match</dt>
            <dd>
              {archiveOrgStatusLabel(disc) ?? "Not compared yet"}
              {disc.archive_org_status?.checked
                ? ` (checked ${disc.archive_org_status.checked} by size and CRC32)`
                : ""}
            </dd>
          </div>
        </dl>
        {disc.duplicate_hash && (
          <p className="warning-note">
            This disc has the same SHA-256 as another catalog entry. Both entries are kept;
            one of them is likely a duplicate rip.
          </p>
        )}
        {disc.scan_errors && disc.scan_errors.length > 0 && (
          <p className="warning-note">Scan notes: {disc.scan_errors.join("; ")}</p>
        )}
        {disc.notes && <p className="disc-notes">{disc.notes}</p>}
        {disc.archive_url && (
          <p>
            <a
              className="archive-link"
              href={disc.archive_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              {disc.archive_org_status?.identifier
                ? "This disc on the Internet Archive ↗"
                : "Find this disc on the Internet Archive ↗"}
            </a>
          </p>
        )}
        {disc.archive_org_status &&
          disc.archive_org_status.status !== "unknown" && (
            <div className="ia-status">
              {(disc.archive_org_status.images ?? []).length > 0 ? (
                <ul className="file-list">
                  {(disc.archive_org_status.images ?? []).map((image) => (
                    <li key={image.filename}>
                      <span className="mono">{image.filename}</span>
                      <span className="file-meta">
                        {image.status === "exact-match"
                          ? "Exact match"
                          : image.status === "different-rip"
                            ? "Different rip"
                            : "Not found"}
                        {image.their_filename ? (
                          <>
                            {" · theirs: "}
                            <span className="mono">{image.their_filename}</span>
                          </>
                        ) : (
                          ""
                        )}
                        {image.their_size_bytes !== null
                          ? ` · ${formatBytes(image.their_size_bytes)}`
                          : ""}
                        {image.their_crc32 ? ` · CRC32 ${image.their_crc32}` : ""}
                        {image.url && image.identifier ? (
                          <>
                            {" · "}
                            <a href={image.url} target="_blank" rel="noopener noreferrer">
                              {image.identifier} ↗
                            </a>
                          </>
                        ) : (
                          ""
                        )}
                        {image.note ? (
                          <>
                            <br />
                            {image.note}
                          </>
                        ) : (
                          ""
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : disc.archive_org_status.their_filename ? (
                <p className="file-meta">
                  Theirs: <span className="mono">{disc.archive_org_status.their_filename}</span>
                  {disc.archive_org_status.their_size_bytes != null
                    ? ` · ${formatBytes(disc.archive_org_status.their_size_bytes)}`
                    : ""}
                  {disc.archive_org_status.their_crc32
                    ? ` · CRC32 ${disc.archive_org_status.their_crc32}`
                    : ""}
                  {disc.archive_org_status.note ? (
                    <>
                      <br />
                      {disc.archive_org_status.note}
                    </>
                  ) : (
                    ""
                  )}
                </p>
              ) : null}
            </div>
          )}
      </header>

      {disc.image_files.length > 0 && (
        <section className="detail-section" aria-label="Disc image files">
          <h3>
            Disc image files <span className="section-count">({disc.image_files.length})</span>
          </h3>
          <ul className="file-list">
            {disc.image_files.map((file) => (
              <li key={file.filename}>
                <span className="mono">{file.filename}</span>
                <span className="file-meta">
                  {formatBytes(file.size_bytes)}
                  {file.crc32 ? ` · CRC32 ${file.crc32}` : ""}
                  {file.modified ? ` · ${file.modified.slice(0, 10)}` : ""}
                  {file.accounting
                    ? ` · ${formatBytes(file.accounting.file_bytes_on_disc)} of files, ${formatBytes(file.accounting.padding_bytes)} padding, ${file.accounting.sector_count.toLocaleString()} sectors`
                    : ""}
                  {file.sha256 ? (
                    <>
                      <br />
                      <span className="mono">SHA-256 {file.sha256}</span>
                    </>
                  ) : (
                    ""
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {hasCatalogedContents(disc) ? (
        <>
          <ContentSection title="Demos" items={disc.demos} kind="demo" />
          <ContentSection title="Extras" items={disc.extras} kind="extra" />
          <ContentSection title="Patches" items={disc.patches} kind="patch" />
          <p className="hint">
            Hand-entered lists for this disc, kept as the authoritative record. Identified
            contents below mostly duplicate them, so no derived list is shown alongside.
          </p>
        </>
      ) : (
        disc.derived_contents && (
          <>
            <DerivedSection title="Demos" items={disc.derived_contents.demos} />
            <DerivedSection title="Extras" items={disc.derived_contents.extras} />
            <DerivedSection title="Patches" items={disc.derived_contents.patches} />
            <p className="hint">
              Derived from identified top-level contents: {disc.derived_contents.identified}{" "}
              of {disc.derived_contents.top_level_total} top-level entries identified
              (confirmed or likely). Unidentified entries are excluded, so these lists are a
              floor, not a complete inventory. Confirmed titles link to MobyGames,
              PCGamingWiki, or Wikipedia where a page was verified.
            </p>
          </>
        )
      )}

      <section className="detail-section" aria-label="Contents">
        <h3>
          Contents{" "}
          {disc.contents_summary && (
            <span className="section-count">
              ({disc.contents_summary.total_files.toLocaleString()} files in{" "}
              {disc.contents_summary.top_level.length} top-level entries)
            </span>
          )}
        </h3>
        {disc.contents_summary ? (
          <ContentsSummarySection disc={disc} />
        ) : (
          <p className="empty-state">
            {disc.status === "missing"
              ? "No copy of this disc in the archive yet, so there is nothing to catalog. The empty folder is kept as a placeholder."
              : "Contents are not cataloged yet for this disc. An indexer run over the extracted disc image will fill this in. An empty list here means unknown, not an empty disc."}
          </p>
        )}
      </section>

      <section className="detail-section" aria-label="File listing">
        <h3>Full file listing</h3>
        {disc.listing_file ? (
          <LazyListing disc={disc} />
        ) : (
          <p className="empty-state">
            No file listing yet. Run the indexer over the ISO copy of this disc and the full
            directory tree will appear here.
          </p>
        )}
      </section>
    </main>
  );
}

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  const [search, setSearch] = useState("");
  const [year, setYear] = useState("all");
  const [contentType, setContentType] = useState<ContentType>("all");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [sort, setSort] = useState<SortMode>("date-asc");
  const [viewMode, setViewMode] = useState<CatalogViewMode>(() =>
    loadViewMode(window.localStorage),
  );
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    fetch(CATALOG_URL)
      .then((response) => {
        if (!response.ok) throw new Error(`catalog.json returned ${response.status}`);
        return response.json() as Promise<Catalog>;
      })
      .then((data) => {
        if (!cancelled) setCatalog(data);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setLoadError(error instanceof Error ? error.message : "Could not load the catalog.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      setRoute(parseRoute(window.location.hash));
      scrollRef.current?.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const discs = useMemo(() => catalog?.discs ?? [], [catalog]);
  const stats = useMemo(() => catalogStats(discs), [discs]);
  const results = useMemo(
    () => queryCatalog(discs, { search, year, contentType, status, sort }),
    [discs, search, year, contentType, status, sort],
  );
  const timeline = useMemo(() => timelineGroups(stats.years), [stats.years]);

  const detailDisc =
    route.view === "disc" ? discs.find((disc) => disc.id === route.id) : undefined;

  return (
    <div className="app">
      <header className="top-bar">
        <a href="#/" className="brand">
          Cover Disc Catalog
        </a>
        <ThemeControl />
      </header>

      <div className="app-scroll" ref={scrollRef}>
        {loadError && (
          <main className="page">
            <p className="empty-state" role="alert">
              The catalog could not be loaded ({loadError}). If you are running this locally,
              build it first with the indexer, then reload.
            </p>
          </main>
        )}

        {!catalog && !loadError && (
          <main className="page">
            <p className="empty-state">Loading the catalog...</p>
          </main>
        )}

        {catalog && route.view === "disc" && detailDisc && <DiscDetail disc={detailDisc} discs={discs} />}

        {catalog && route.view === "disc" && !detailDisc && (
          <main className="page">
            <p className="empty-state">
              No disc with that id is in the catalog. <a href="#/">Back to all discs</a>
            </p>
          </main>
        )}

        {catalog && route.view === "home" && (
          <main className="page">
            <section className="hero">
              <p className="hero-kicker">Magazine cover discs, indexed</p>
              <h1>What was on that demo disc?</h1>
              <p className="hero-copy">
                A searchable catalog of a personal PC Gamer cover-disc stash: which discs are
                owned, which are still missing, and what was on each one, down to the file
                listing. Downloads live on the Internet Archive; this site hosts metadata
                and links only.
              </p>
              <dl className="stats-row" aria-label="Catalog statistics">
                <div>
                  <dt>Discs owned</dt>
                  <dd>{stats.owned}</dd>
                </div>
                <div>
                  <dt>Missing</dt>
                  <dd>{stats.missing}</dd>
                </div>
                <div>
                  <dt>Entries listed</dt>
                  <dd>{stats.filesIndexed.toLocaleString()}</dd>
                </div>
                <div>
                  <dt>Exact total size</dt>
                  <dd>{formatGiB(stats.totalSizeBytes)}</dd>
                </div>
                <div>
                  <dt>Per-disc archives</dt>
                  <dd>{formatGiB(stats.archiveTotalBytes)}</dd>
                </div>
                {stats.archiveOrgComparedImages > 0 && (
                  <div className="stat-ia">
                    <dt>Archive.org exact</dt>
                    <dd>
                      {stats.archiveOrgExactImages}/{stats.archiveOrgComparedImages}
                    </dd>
                  </div>
                )}
              </dl>
              {timeline.main.length > 0 && (
                <div className="timeline" aria-label="Discs by year">
                  {timeline.main.map((entry) => {
                    const heights = timelineBarHeights(entry);
                    return (
                      <button
                        key={entry.year}
                        type="button"
                        className={year === entry.year ? "timeline-bar is-active" : "timeline-bar"}
                        aria-pressed={year === entry.year}
                        aria-label={`${entry.year} ${entry.count} disc${entry.count === 1 ? "" : "s"}: ${entry.owned} owned, ${entry.missing} missing, filter by this year`}
                        onClick={() => setYear(year === entry.year ? "all" : entry.year)}
                      >
                        <span className="timeline-stack" aria-hidden="true">
                          {entry.missing > 0 && (
                            <span
                              className="timeline-missing"
                              style={{ height: `${heights.missingRem}rem` }}
                            />
                          )}
                          <span
                            className="timeline-owned"
                            style={{ height: `${heights.ownedRem}rem` }}
                          />
                        </span>
                        <span className="timeline-year">{entry.year}</span>{" "}
                        <span className="timeline-count">
                          {entry.count} disc{entry.count === 1 ? "" : "s"}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
              {timeline.main.length > 0 && (
                <p className="timeline-outliers">
                  <span className="timeline-legend" aria-hidden="true">
                    <span className="legend-swatch legend-owned" /> owned
                    <span className="legend-swatch legend-missing" /> missing
                  </span>
                  {timeline.outliers.length > 0 && <span>Later placeholder:</span>}
                  {timeline.outliers.map((entry) => (
                    <button
                      key={entry.year}
                      type="button"
                      className={year === entry.year ? "outlier-chip is-active" : "outlier-chip"}
                      aria-pressed={year === entry.year}
                      onClick={() => setYear(year === entry.year ? "all" : entry.year)}
                    >
                      {entry.year}: {entry.count} disc{entry.count === 1 ? "" : "s"}
                    </button>
                  ))}
                </p>
              )}
            </section>

            <section className="controls" aria-label="Search and filter">
              <div className="control control-search">
                <label htmlFor="search">Search</label>
                <input
                  id="search"
                  type="search"
                  value={search}
                  aria-label="Search discs, demos, extras, patches, and file paths"
                  placeholder="Fallout, DirectX, Coconut Monkey"
                  onChange={(event) => setSearch(event.target.value)}
                />
              </div>
              <div className="control">
                <label htmlFor="year">Year</label>
                <select id="year" value={year} onChange={(event) => setYear(event.target.value)}>
                  <option value="all">All years</option>
                  {stats.years.map((entry) => (
                    <option key={entry.year} value={entry.year}>
                      {entry.year}
                    </option>
                  ))}
                </select>
              </div>
              <div className="control">
                <label htmlFor="content-type">Content type</label>
                <select
                  id="content-type"
                  value={contentType}
                  onChange={(event) => setContentType(event.target.value as ContentType)}
                >
                  <option value="all">Everything</option>
                  <option value="demos">Demos</option>
                  <option value="extras">Extras</option>
                  <option value="patches">Patches</option>
                  <option value="files">Indexed file listings</option>
                </select>
              </div>
              <div className="control">
                <label htmlFor="status">Status</label>
                <select
                  id="status"
                  value={status}
                  onChange={(event) => setStatus(event.target.value as StatusFilter)}
                >
                  <option value="all">Owned + missing</option>
                  <option value="owned">Owned</option>
                  <option value="missing">Missing</option>
                </select>
              </div>
              <div className="control">
                <label htmlFor="sort">Sort</label>
                <select
                  id="sort"
                  value={sort}
                  onChange={(event) => setSort(event.target.value as SortMode)}
                >
                  <option value="date-asc">Date, oldest first</option>
                  <option value="date-desc">Date, newest first</option>
                  <option value="title">Title</option>
                </select>
              </div>
            </section>

            <div className="results-bar">
              <p className="result-count" role="status">
                {results.length} of {discs.length} discs
              </p>
              <div className="view-toggle" role="group" aria-label="Catalog view">
                <button
                  type="button"
                  aria-pressed={viewMode === "grid"}
                  className={viewMode === "grid" ? "is-active" : undefined}
                  onClick={() => {
                    setViewMode("grid");
                    saveViewMode(window.localStorage, "grid");
                  }}
                >
                  Grid
                </button>
                <button
                  type="button"
                  aria-pressed={viewMode === "list"}
                  className={viewMode === "list" ? "is-active" : undefined}
                  onClick={() => {
                    setViewMode("list");
                    saveViewMode(window.localStorage, "list");
                  }}
                >
                  List
                </button>
              </div>
            </div>

            {results.length === 0 ? (
              <p className="empty-state">
                Nothing matches that search. Try fewer words, or clear the year, content
                type, and status filters.
              </p>
            ) : viewMode === "list" ? (
              <DiscTable discs={results} />
            ) : (
              <div className="disc-grid">
                {results.map((disc) => (
                  <DiscCard key={disc.id} disc={disc} />
                ))}
              </div>
            )}
          </main>
        )}

        <section className="provenance" aria-label="About this catalog">
          <p>
            {catalog?.source === "collection"
              ? `Catalog from the owner archive listing and per-disc recompress manifest dated 2026-12-30, Internet Archive status checked 2026-12-31 by size and CRC32 (29 of 42 images exact there, 13 the same disc in a different rip, all 5 missing discs available there), and a full indexer scan of the extracted images dated 2026-12-31: 40 discs indexed, ${(catalog?.scan?.files_listed ?? stats.filesIndexed).toLocaleString()} file entries listed, ${(catalog?.scan?.duplicates?.shared_contents ?? 0).toLocaleString()} file contents shared across discs. The catalog carries grouped contents summaries; each full listing loads on request from its detail page.`
              : "Catalog generated by the disc-catalog indexer from disc image files."}{" "}
            No disc images are hosted here. Game and magazine names belong to their owners;
            this is a personal index with links to the{" "}
            <a
              href="https://archive.org/details/pc-gamer-demo-disc-collection"
              target="_blank"
              rel="noopener noreferrer"
            >
              Internet Archive collection
            </a>
            .
          </p>
        </section>
      </div>

      <footer className="site-footer">
        <span className="footer-counts">
          {catalog ? `${stats.owned} owned · ${stats.missing} missing` : "Cover disc catalog"}
        </span>
        <span className="footer-note">No disc images hosted here</span>
        <a
          href="https://archive.org/details/pc-gamer-demo-disc-collection"
          target="_blank"
          rel="noopener noreferrer"
        >
          Internet Archive collection ↗
        </a>
      </footer>
    </div>
  );
}
