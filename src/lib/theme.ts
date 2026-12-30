/**
 * Light / Dark / Auto theme mode. The stored value is the mode, never the
 * resolved theme, so Auto keeps following the operating system live.
 */

export type ThemeMode = "light" | "dark" | "auto";
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "cover-disc-catalog-theme";
export const THEME_MODES: ThemeMode[] = ["light", "dark", "auto"];

export function isThemeMode(value: string | null): value is ThemeMode {
  return value === "light" || value === "dark" || value === "auto";
}

export function resolveTheme(mode: ThemeMode, systemPrefersDark: boolean): ResolvedTheme {
  if (mode === "auto") return systemPrefersDark ? "dark" : "light";
  return mode;
}

export function loadThemeMode(storage: Pick<Storage, "getItem">): ThemeMode {
  try {
    const stored = storage.getItem(THEME_STORAGE_KEY);
    return isThemeMode(stored) ? stored : "auto";
  } catch {
    return "auto";
  }
}

export function saveThemeMode(storage: Pick<Storage, "setItem">, mode: ThemeMode): void {
  try {
    storage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    // Storage can be unavailable (private mode, quotas). The theme still
    // applies for this visit; it just will not persist.
  }
}
