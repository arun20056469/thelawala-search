"use client";

import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  Filter,
  PackageOpen,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import ProductCard, { ProductGridSkeleton } from "./ProductCard";
import FilterPanel from "./FilterPanel";
import { availabilityLabel, cx, formatCount, formatMoney } from "@/lib/format";
import type {
  Availability,
  CartLine,
  Facets,
  MetaResponse,
  SearchFiltersState,
  SearchResponse,
  SortValue,
} from "@/lib/types";

interface SearchResultsProps {
  meta: MetaResponse | null;
  results: SearchResponse | null;
  facets: Facets | null;
  loading: boolean;
  error: string;
  query: string;
  filters: SearchFiltersState;
  sort: SortValue;
  page: number;
  cart: Record<string, CartLine>;
  mobileFiltersOpen: boolean;
  onOpenFilters: () => void;
  onCloseFilters: () => void;
  onFilterChange: (filters: SearchFiltersState) => void;
  onResetFilters: () => void;
  onSortChange: (sort: SortValue) => void;
  onPageChange: (page: number) => void;
  onOpenProduct: (sku: string) => void;
  onAdd: (product: SearchResponse["results"][number]) => void;
  onSearch: (query: string) => void;
  onHome: () => void;
  onRetry: () => void;
}

const sortLabels: Record<SortValue, string> = {
  relevance: "Best match",
  popular: "Popular",
  price_asc: "Price: low to high",
  price_desc: "Price: high to low",
  name_asc: "Name: A to Z",
};

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function pageNumbers(totalPages: number, current: number): Array<number | "ellipsis"> {
  if (totalPages <= 7) return Array.from({ length: totalPages }, (_, index) => index + 1);
  const numbers: Array<number | "ellipsis"> = [1];
  if (current > 4) numbers.push("ellipsis");
  const start = Math.max(2, current - 1);
  const end = Math.min(totalPages - 1, current + 1);
  for (let page = start; page <= end; page += 1) numbers.push(page);
  if (current < totalPages - 3) numbers.push("ellipsis");
  numbers.push(totalPages);
  return numbers;
}

function ActiveChip({
  label,
  onRemove,
}: {
  label: string;
  onRemove: () => void;
}) {
  return (
    <span className="active-chip">
      {label}
      <button type="button" onClick={onRemove} aria-label={`Remove ${label} filter`}>
        <X size={12} />
      </button>
    </span>
  );
}

export default function SearchResults({
  meta,
  results,
  facets,
  loading,
  error,
  query,
  filters,
  sort,
  page,
  cart,
  mobileFiltersOpen,
  onOpenFilters,
  onCloseFilters,
  onFilterChange,
  onResetFilters,
  onSortChange,
  onPageChange,
  onOpenProduct,
  onAdd,
  onSearch,
  onHome,
  onRetry,
}: SearchResultsProps) {
  const total = results?.total ?? 0;
  const totalPages = results?.total_pages ?? 0;
  const from = total === 0 ? 0 : (page - 1) * (results?.page_size ?? 24) + 1;
  const to = Math.min(page * (results?.page_size ?? 24), total);
  const heading = query
    ? `Results for “${query}”`
    : filters.categories.length === 1
      ? filters.categories[0]
      : "All groceries";
  const interpreted = (results?.interpreted || {}) as Record<string, unknown>;
  const interpretedBrands = asStringArray(interpreted.brands);
  const interpretedCategories = asStringArray(interpreted.categories);
  const interpretedCorrected = asStringArray(interpreted.corrected_terms);
  const interpretedSize = interpreted.size as { display?: string } | null | undefined;
  const prefixFallback = interpreted.fallback === "catalogue_prefix";
  const priceMin = typeof interpreted.price_min === "number" ? interpreted.price_min : null;
  const priceMax = typeof interpreted.price_max === "number" ? interpreted.price_max : null;
  const constraintViolations = Array.isArray(results?.diagnostics?.constraint_violations)
    ? results?.diagnostics.constraint_violations.length || 0
    : 0;

  const activeFilterCount =
    filters.categories.length +
    filters.brands.length +
    filters.availability.length +
    (filters.minPrice ? 1 : 0) +
    (filters.maxPrice ? 1 : 0) +
    (filters.privateOnly ? 1 : 0);

  const examples = meta?.app.examples.slice(0, 4) || ["milk", "atta", "dal", "snacks"];

  return (
    <main id="main-content" className="search-page">
      <div className="search-page__crumbs">
        <button type="button" onClick={onHome}>
          Home
        </button>
        <span>/</span>
        <span>Search</span>
      </div>

      <div className="search-page__intro">
        <div>
          <span className="eyebrow">
            <Sparkles size={12} />
            LIVE CATALOGUE SEARCH
          </span>
          <h1>{heading}</h1>
          <p>
            {loading && !results
              ? "Searching the synthetic catalogue…"
              : results
                ? `${formatCount(total)} product${total === 1 ? "" : "s"} · ${results.search_latency_ms.toFixed(0)} ms search · ${results.latency_ms.toFixed(0)} ms end-to-end`
                : "Enter a product, brand, pack size or budget."}
          </p>
        </div>
        <div className="search-page__status">
          <span>
            <span className="live-dot" />
            Hybrid search online
          </span>
          <span className={cx("safe-badge", constraintViolations > 0 && "is-bad")}>
            <ShieldCheck size={14} />
            {constraintViolations === 0
              ? "0 hard-filter violations"
              : `${constraintViolations} constraint issue${constraintViolations === 1 ? "" : "s"}`}
          </span>
        </div>
      </div>

      {(interpretedBrands.length > 0 ||
        interpretedCategories.length > 0 ||
        interpretedCorrected.length > 0 ||
        interpretedSize?.display ||
        priceMin !== null ||
        priceMax !== null ||
        prefixFallback) && (
        <div className="interpreted-row">
          <span className="interpreted-row__label">
            <Sparkles size={14} />
            Query understood as
          </span>
          {prefixFallback ? (
            <span className="interpreted-chip interpreted-chip--warning">
              Prefix matches, not exact terms
            </span>
          ) : null}
          {priceMax !== null ? <span className="interpreted-chip">Under {formatMoney(priceMax)}</span> : null}
          {priceMin !== null ? <span className="interpreted-chip">From {formatMoney(priceMin)}</span> : null}
          {interpretedSize?.display ? (
            <span className="interpreted-chip">Pack {interpretedSize.display}</span>
          ) : null}
          {interpretedBrands.map((brand) => (
            <span className="interpreted-chip" key={`brand-${brand}`}>
              Brand: {brand}
            </span>
          ))}
          {interpretedCategories.map((category) => (
            <span className="interpreted-chip" key={`category-${category}`}>
              Aisle: {category}
            </span>
          ))}
          {interpretedCorrected.map((term) => (
            <span className="interpreted-chip interpreted-chip--corrected" key={`corrected-${term}`}>
              Did you mean {term}?
            </span>
          ))}
        </div>
      )}

      {activeFilterCount > 0 ? (
        <div className="active-filters">
          <span className="active-filters__label">Active filters</span>
          {filters.categories.map((category) => (
            <ActiveChip
              key={`category-${category}`}
              label={category}
              onRemove={() =>
                onFilterChange({
                  ...filters,
                  categories: filters.categories.filter((item) => item !== category),
                })
              }
            />
          ))}
          {filters.brands.map((brand) => (
            <ActiveChip
              key={`brand-${brand}`}
              label={brand}
              onRemove={() =>
                onFilterChange({
                  ...filters,
                  brands: filters.brands.filter((item) => item !== brand),
                })
              }
            />
          ))}
          {filters.availability.map((value) => (
            <ActiveChip
              key={`availability-${value}`}
              label={availabilityLabel(value as Availability)}
              onRemove={() =>
                onFilterChange({
                  ...filters,
                  availability: filters.availability.filter((item) => item !== value),
                })
              }
            />
          ))}
          {filters.minPrice ? (
            <ActiveChip
              label={`Min ₹${filters.minPrice}`}
              onRemove={() => onFilterChange({ ...filters, minPrice: "" })}
            />
          ) : null}
          {filters.maxPrice ? (
            <ActiveChip
              label={`Max ₹${filters.maxPrice}`}
              onRemove={() => onFilterChange({ ...filters, maxPrice: "" })}
            />
          ) : null}
          {filters.privateOnly ? (
            <ActiveChip
              label="Thelawala Select"
              onRemove={() => onFilterChange({ ...filters, privateOnly: false })}
            />
          ) : null}
          <button type="button" className="active-filters__reset" onClick={onResetFilters}>
            <RotateCcw size={13} />
            Clear all
          </button>
        </div>
      ) : null}

      <div className="search-layout">
        {mobileFiltersOpen ? (
          <button
            type="button"
            className="filters-overlay"
            onClick={onCloseFilters}
            aria-label="Close filters"
          />
        ) : null}

        <FilterPanel
          meta={meta}
          facets={facets}
          filters={filters}
          mobileOpen={mobileFiltersOpen}
          onChange={onFilterChange}
          onReset={onResetFilters}
          onCloseMobile={onCloseFilters}
        />

        <section className={cx("search-results", loading && "is-loading")} aria-busy={loading}>
          <div className="results-toolbar">
            <div className="results-toolbar__summary">
              <strong>
                {loading && !results ? "Searching…" : `${formatCount(total)} result${total === 1 ? "" : "s"}`}
              </strong>
              {results && total > 0 ? (
                <span>
                  Showing {from}–{to} of {formatCount(total)}
                </span>
              ) : (
                <span>Ranked by relevance, stock and category fit</span>
              )}
            </div>
            <div className="results-toolbar__actions">
              <button type="button" className="filter-mobile-button" onClick={onOpenFilters}>
                <Filter size={16} />
                Filters
                {activeFilterCount > 0 ? <span>{activeFilterCount}</span> : null}
              </button>
              <label className="sort-select">
                <span>Sort</span>
                <select
                  value={sort}
                  onChange={(event) => onSortChange(event.target.value as SortValue)}
                  aria-label="Sort products"
                >
                  {(meta?.sort_options || Object.entries(sortLabels).map(([value, label]) => ({ value: value as SortValue, label }))).map(
                    (option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    )
                  )}
                </select>
                <ChevronDown size={15} />
              </label>
            </div>
          </div>

          {error ? (
            <div className="state-card state-card--error">
              <span className="state-card__icon">
                <Search size={24} />
              </span>
              <h2>That search did not complete</h2>
              <p>{error}</p>
              <button type="button" className="button button--primary" onClick={onRetry}>
                Try again
              </button>
            </div>
          ) : loading && !results ? (
            <ProductGridSkeleton count={8} />
          ) : results && total === 0 ? (
            <div className="state-card">
              <span className="state-card__icon">
                <PackageOpen size={26} />
              </span>
              <span className="eyebrow">NO MATCHES</span>
              <h2>Nothing met every constraint</h2>
              <p>
                We do not pad empty results with unrelated products. Try a broader term, a
                different budget, or remove a filter.
              </p>
              <div className="state-card__actions">
                <button type="button" className="button button--primary" onClick={onResetFilters}>
                  Clear filters
                  <RotateCcw size={15} />
                </button>
                <button type="button" className="button button--ghost" onClick={onHome}>
                  Back to home
                  <ArrowLeft size={15} />
                </button>
              </div>
              <div className="state-card__examples">
                <span>Try one of these</span>
                {examples.map((example) => (
                  <button key={example} type="button" onClick={() => onSearch(example)}>
                    {example}
                  </button>
                ))}
              </div>
            </div>
          ) : results ? (
            <>
              {results.truncated ? (
                <div className="results-notice">
                  <ShieldCheck size={15} />
                  The engine capped this candidate set at {formatCount(results.result_cap || 0)} results
                  for predictable latency. Narrow the filters to see a tighter set.
                </div>
              ) : null}

              <div className="product-grid">
                {results.results.map((product, index) => (
                  <ProductCard
                    key={product.sku}
                    product={product}
                    quantity={cart[product.sku]?.quantity || 0}
                    onOpen={onOpenProduct}
                    onAdd={onAdd}
                    compact={index > 11}
                  />
                ))}
              </div>

              {totalPages > 1 ? (
                <nav className="pagination" aria-label="Search result pages">
                  <button
                    type="button"
                    className="pagination__arrow"
                    onClick={() => onPageChange(page - 1)}
                    disabled={page <= 1}
                    aria-label="Previous page"
                  >
                    <ArrowLeft size={16} />
                  </button>
                  {pageNumbers(totalPages, page).map((number, index) =>
                    number === "ellipsis" ? (
                      <span className="pagination__ellipsis" key={`ellipsis-${index}`}>
                        …
                      </span>
                    ) : (
                      <button
                        key={number}
                        type="button"
                        className={cx("pagination__page", number === page && "is-current")}
                        onClick={() => onPageChange(number)}
                        aria-current={number === page ? "page" : undefined}
                      >
                        {number}
                      </button>
                    )
                  )}
                  <button
                    type="button"
                    className="pagination__arrow"
                    onClick={() => onPageChange(page + 1)}
                    disabled={page >= totalPages}
                    aria-label="Next page"
                  >
                    <ArrowRight size={16} />
                  </button>
                  <span className="pagination__meta">
                    Page {page} of {totalPages}
                  </span>
                </nav>
              ) : null}
            </>
          ) : null}
        </section>
      </div>
    </main>
  );
}
