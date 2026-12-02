export type Availability = "in_stock" | "unknown" | "out_of_stock";

export type SortValue =
  | "relevance"
  | "popular"
  | "price_asc"
  | "price_desc"
  | "name_asc";

export interface ProductCard {
  rank: number | null;
  sku: string;
  name: string;
  brand: string;
  category: string;
  category_icon?: string;
  pack_size: string;
  price: number;
  price_display: string;
  price_unit: string;
  availability: Availability;
  availability_label?: string;
  stock_quantity: number | null;
  restock_date: string | null;
  score: number | null;
  reasons: string[];
  score_breakdown: Record<string, number>;
  is_private_label: boolean;
  status: string;
  stale: boolean;
  description?: string;
  aliases?: string[];
  pack_size_display?: string;
  last_updated?: string | null;
  raw_availability?: string | null;
}

export interface Category {
  name: string;
  count: number;
  in_stock: number;
  icon: string;
}

export interface Brand {
  name: string;
}

export interface SortOption {
  value: SortValue;
  label: string;
}

export interface MetaResponse {
  app: {
    title: string;
    examples: string[];
    api_version: string;
  };
  catalog: {
    products: number;
    brands: number;
    categories: number;
    availability: Record<string, number>;
    missing_inventory: number;
    discontinued: number;
    price_min: number;
    price_max: number;
  };
  categories: Category[];
  brands: Brand[];
  sort_options: SortOption[];
  availability_labels: Record<Availability, string>;
  synthetic: boolean;
  disclaimer: string;
}

export interface FacetValue {
  value: string;
  count: number;
}

export interface PriceFacet {
  min: number;
  max: number;
}

export interface Facets {
  categories: FacetValue[];
  brands: FacetValue[];
  availability: FacetValue[];
  price: PriceFacet;
  private_label: FacetValue[];
}

export interface SearchResponse {
  mode: "search" | "browse";
  query: string;
  sort: SortValue;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  results: ProductCard[];
  facets: Facets;
  interpreted: Record<string, unknown> | null;
  diagnostics: {
    constraint_violations?: string[];
    total_eligible?: number;
    candidate_counts?: Record<string, number>;
    retriever_status?: Record<string, string>;
    interpreted?: Record<string, unknown>;
    [key: string]: unknown;
  };
  latency_ms: number;
  search_latency_ms: number;
  truncated: boolean;
  result_cap: number | null;
  synthetic: boolean;
  disclaimer: string;
  request_id: string;
}

export interface SuggestResponse {
  query: string;
  products: ProductCard[];
  queries: string[];
  categories: Category[];
  total: number;
  took_ms: number;
  cached: boolean;
  request_id?: string;
}

export interface SearchFiltersState {
  categories: string[];
  brands: string[];
  availability: Availability[];
  minPrice: string;
  maxPrice: string;
  privateOnly: boolean;
}

export interface CartLine {
  product: ProductCard;
  quantity: number;
}

export interface RecentSearch {
  query: string;
  at: number;
}

export interface ApiErrorPayload {
  detail?: string;
}
