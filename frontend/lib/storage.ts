import type { CartLine, RecentSearch } from "./types";

const CART_KEY = "thelawala_next_cart_v1";
const RECENT_KEY = "thelawala_next_recent_v1";

export function readCart(): Record<string, CartLine> {
  if (typeof window === "undefined") return {};
  try {
    const raw = window.localStorage.getItem(CART_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, CartLine>;
    if (!parsed || typeof parsed !== "object") return {};
    return parsed;
  } catch {
    return {};
  }
}

export function writeCart(cart: Record<string, CartLine>): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(CART_KEY, JSON.stringify(cart));
  } catch {
    // Local storage can be unavailable in private mode; the cart still works in memory.
  }
}

export function readRecentSearches(): RecentSearch[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(RECENT_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as RecentSearch[];
    return Array.isArray(parsed)
      ? parsed.filter((item) => item && typeof item.query === "string").slice(0, 8)
      : [];
  } catch {
    return [];
  }
}

export function writeRecentSearches(items: RecentSearch[]): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(RECENT_KEY, JSON.stringify(items.slice(0, 8)));
  } catch {
    // Best effort only.
  }
}
