import type { Availability, SearchFiltersState, SortValue } from "./types";

export const PAGE_SIZE = 24;
export const SORT_VALUES: SortValue[] = [
  "relevance",
  "popular",
  "price_asc",
  "price_desc",
  "name_asc",
];
export const AVAILABILITY_VALUES: Availability[] = [
  "in_stock",
  "unknown",
  "out_of_stock",
];

export function emptyFilters(): SearchFiltersState {
  return {
    categories: [],
    brands: [],
    availability: [],
    minPrice: "",
    maxPrice: "",
    privateOnly: false,
  };
}

export function filtersFromParams(params: URLSearchParams): SearchFiltersState {
  const availability = params
    .getAll("availability")
    .filter((value): value is Availability =>
      AVAILABILITY_VALUES.includes(value as Availability)
    );
  return {
    categories: params.getAll("category").filter(Boolean),
    brands: params.getAll("brand").filter(Boolean),
    availability: Array.from(new Set(availability)),
    minPrice: params.get("min_price") || "",
    maxPrice: params.get("max_price") || "",
    privateOnly: params.get("private_label") === "true",
  };
}

export function sortFromParams(params: URLSearchParams): SortValue {
  const value = params.get("sort") as SortValue | null;
  return value && SORT_VALUES.includes(value) ? value : "relevance";
}

export function pageFromParams(params: URLSearchParams): number {
  const value = Number.parseInt(params.get("page") || "1", 10);
  return Number.isFinite(value) && value > 0 ? value : 1;
}

export function hasFilters(filters: SearchFiltersState): boolean {
  return Boolean(
    filters.categories.length ||
      filters.brands.length ||
      filters.availability.length ||
      filters.minPrice.trim() ||
      filters.maxPrice.trim() ||
      filters.privateOnly
  );
}

export function hasSearchContext(
  params: URLSearchParams,
  pathname: string
): boolean {
  return Boolean(
    pathname.startsWith("/search") ||
      params.get("q")?.trim() ||
      params.get("category") ||
      params.get("brand") ||
      params.get("availability") ||
      params.get("min_price") ||
      params.get("max_price") ||
      params.get("private_label") === "true" ||
      (params.get("sort") && params.get("sort") !== "relevance") ||
      Number.parseInt(params.get("page") || "1", 10) > 1
  );
}

export interface SearchUrlState {
  query: string;
  page: number;
  sort: SortValue;
  filters: SearchFiltersState;
}

export function stateFromParams(params: URLSearchParams): SearchUrlState {
  return {
    query: params.get("q") || "",
    page: pageFromParams(params),
    sort: sortFromParams(params),
    filters: filtersFromParams(params),
  };
}

export function buildSearchPath(state: SearchUrlState): string {
  const params = new URLSearchParams();
  if (state.query.trim()) params.set("q", state.query.trim());
  for (const category of state.filters.categories) params.append("category", category);
  for (const brand of state.filters.brands) params.append("brand", brand);
  for (const availability of state.filters.availability) {
    params.append("availability", availability);
  }
  if (state.filters.minPrice.trim()) params.set("min_price", state.filters.minPrice.trim());
  if (state.filters.maxPrice.trim()) params.set("max_price", state.filters.maxPrice.trim());
  if (state.filters.privateOnly) params.set("private_label", "true");
  if (state.sort !== "relevance") params.set("sort", state.sort);
  if (state.page > 1) params.set("page", String(state.page));
  const serialized = params.toString();
  return serialized ? `/search?${serialized}` : "/search";
}

export function sameFilters(left: SearchFiltersState, right: SearchFiltersState): boolean {
  return (
    left.categories.join("|") === right.categories.join("|") &&
    left.brands.join("|") === right.brands.join("|") &&
    left.availability.join("|") === right.availability.join("|") &&
    left.minPrice === right.minPrice &&
    left.maxPrice === right.maxPrice &&
    left.privateOnly === right.privateOnly
  );
}
