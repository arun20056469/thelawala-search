import type {
  MetaResponse,
  ProductCard,
  SearchFiltersState,
  SearchResponse,
  SortValue,
  SuggestResponse,
} from "./types";

const API_ROOT = "/api/v1";

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_ROOT}${path}`, {
    signal,
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    let message = `Request failed with ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) message = payload.detail;
    } catch {
      // Keep the status-based message.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export function fetchMeta(signal?: AbortSignal): Promise<MetaResponse> {
  return requestJson<MetaResponse>("/meta", signal);
}

export interface SearchQuery {
  query: string;
  page: number;
  pageSize: number;
  filters: SearchFiltersState;
  sort: SortValue;
}

export async function fetchSearch(
  input: SearchQuery,
  signal?: AbortSignal
): Promise<SearchResponse> {
  const params = new URLSearchParams();
  if (input.query.trim()) params.set("q", input.query.trim());
  params.set("page", String(input.page));
  params.set("page_size", String(input.pageSize));
  params.set("sort", input.sort);
  for (const category of input.filters.categories) params.append("category", category);
  for (const brand of input.filters.brands) params.append("brand", brand);
  for (const availability of input.filters.availability) {
    params.append("availability", availability);
  }
  if (input.filters.minPrice.trim()) params.set("min_price", input.filters.minPrice.trim());
  if (input.filters.maxPrice.trim()) params.set("max_price", input.filters.maxPrice.trim());
  if (input.filters.privateOnly) params.set("private_label", "true");
  return requestJson<SearchResponse>(`/search?${params.toString()}`, signal);
}

export function fetchSuggestions(
  query: string,
  limit = 10,
  signal?: AbortSignal
): Promise<SuggestResponse> {
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
  });
  return requestJson<SuggestResponse>(`/suggest?${params.toString()}`, signal);
}

export async function fetchProduct(
  sku: string,
  signal?: AbortSignal
): Promise<ProductCard | null> {
  try {
    return await requestJson<ProductCard>(`/products/${encodeURIComponent(sku)}`, signal);
  } catch (error) {
    if (error instanceof Error && error.message.includes("404")) return null;
    throw error;
  }
}
