"use client";

import { useEffect, useMemo, useState } from "react";
import { Check, ChevronDown, RotateCcw, Search, SlidersHorizontal, X } from "lucide-react";
import { availabilityLabel, cx, formatCount } from "@/lib/format";
import type {
  Availability,
  Facets,
  MetaResponse,
  SearchFiltersState,
} from "@/lib/types";
import { AVAILABILITY_VALUES, hasFilters } from "@/lib/search";

interface FilterPanelProps {
  meta: MetaResponse | null;
  facets: Facets | null;
  filters: SearchFiltersState;
  mobileOpen: boolean;
  onChange: (filters: SearchFiltersState) => void;
  onReset: () => void;
  onCloseMobile: () => void;
}

function toggleItem<T>(items: T[], value: T): T[] {
  return items.includes(value)
    ? items.filter((item) => item !== value)
    : [...items, value];
}

function FilterCheckbox({
  checked,
  label,
  count,
  onChange,
}: {
  checked: boolean;
  label: string;
  count?: number;
  onChange: () => void;
}) {
  return (
    <label className={cx("filter-check", checked && "is-checked")}>
      <input type="checkbox" checked={checked} onChange={onChange} />
      <span className="filter-check__box" aria-hidden="true">
        {checked ? <Check size={12} strokeWidth={3} /> : null}
      </span>
      <span className="filter-check__label">{label}</span>
      {typeof count === "number" ? (
        <span className="filter-check__count">{formatCount(count)}</span>
      ) : null}
    </label>
  );
}

export default function FilterPanel({
  meta,
  facets,
  filters,
  mobileOpen,
  onChange,
  onReset,
  onCloseMobile,
}: FilterPanelProps) {
  const [priceMin, setPriceMin] = useState(filters.minPrice);
  const [priceMax, setPriceMax] = useState(filters.maxPrice);
  const [brandSearch, setBrandSearch] = useState("");
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [openSections, setOpenSections] = useState({
    category: true,
    brand: true,
    price: true,
    availability: true,
    select: true,
  });

  useEffect(() => {
    setPriceMin(filters.minPrice);
    setPriceMax(filters.maxPrice);
  }, [filters.minPrice, filters.maxPrice]);

  const categoryCounts = useMemo(() => {
    const map = new Map<string, number>();
    for (const facet of facets?.categories || []) map.set(facet.value, facet.count);
    return map;
  }, [facets]);

  const brandCounts = useMemo(() => {
    const map = new Map<string, number>();
    for (const facet of facets?.brands || []) map.set(facet.value, facet.count);
    return map;
  }, [facets]);

  const availabilityCounts = useMemo(() => {
    const map = new Map<string, number>();
    for (const facet of facets?.availability || []) map.set(facet.value, facet.count);
    return map;
  }, [facets]);

  const categories = useMemo(() => {
    const names = meta?.categories.map((category) => category.name) || [];
    return names.map((name) => ({
      name,
      count: categoryCounts.get(name) ?? meta?.categories.find((item) => item.name === name)?.count ?? 0,
    }));
  }, [meta, categoryCounts]);

  const brands = useMemo(() => {
    const names = new Set<string>(meta?.brands.map((brand) => brand.name) || []);
    for (const brand of filters.brands) names.add(brand);
    const query = brandSearch.trim().toLowerCase();
    return Array.from(names)
      .filter((name) => !query || name.toLowerCase().includes(query))
      .map((name) => ({ name, count: brandCounts.get(name) ?? 0 }))
      .sort((left, right) => right.count - left.count || left.name.localeCompare(right.name));
  }, [meta, brandCounts, brandSearch, filters.brands]);

  const visibleBrands = showAllBrands || brandSearch.trim() ? brands : brands.slice(0, 10);
  const activeCount =
    filters.categories.length +
    filters.brands.length +
    filters.availability.length +
    (filters.minPrice ? 1 : 0) +
    (filters.maxPrice ? 1 : 0) +
    (filters.privateOnly ? 1 : 0);

  function update(patch: Partial<SearchFiltersState>) {
    onChange({ ...filters, ...patch });
  }

  function applyPrice() {
    update({ minPrice: priceMin.trim(), maxPrice: priceMax.trim() });
  }

  return (
    <aside className={cx("filters-panel", mobileOpen && "is-mobile-open")} aria-label="Product filters">
      <div className="filters-panel__mobile-head">
        <div>
          <SlidersHorizontal size={18} />
          <strong>Filter groceries</strong>
        </div>
        <button type="button" onClick={onCloseMobile} aria-label="Close filters">
          <X size={20} />
        </button>
      </div>

      <div className="filters-panel__head">
        <div>
          <span className="eyebrow">REFINE</span>
          <h2>Filters</h2>
        </div>
        {activeCount > 0 ? (
          <button type="button" className="filters-reset" onClick={onReset}>
            <RotateCcw size={13} />
            Reset
          </button>
        ) : null}
      </div>

      <div className="filter-section">
        <button
          type="button"
          className="filter-section__head"
          onClick={() => setOpenSections((current) => ({ ...current, category: !current.category }))}
          aria-expanded={openSections.category}
        >
          <span>Category</span>
          <ChevronDown size={16} className={cx(!openSections.category && "is-rotated")} />
        </button>
        {openSections.category ? (
          <div className="filter-section__body filter-section__body--list">
            {categories.map((category) => (
              <FilterCheckbox
                key={category.name}
                checked={filters.categories.includes(category.name)}
                label={category.name}
                count={category.count}
                onChange={() =>
                  update({ categories: toggleItem(filters.categories, category.name) })
                }
              />
            ))}
          </div>
        ) : null}
      </div>

      <div className="filter-section">
        <button
          type="button"
          className="filter-section__head"
          onClick={() => setOpenSections((current) => ({ ...current, brand: !current.brand }))}
          aria-expanded={openSections.brand}
        >
          <span>Brand</span>
          <ChevronDown size={16} className={cx(!openSections.brand && "is-rotated")} />
        </button>
        {openSections.brand ? (
          <div className="filter-section__body">
            <label className="filter-search">
              <Search size={14} />
              <input
                type="search"
                value={brandSearch}
                onChange={(event) => setBrandSearch(event.target.value)}
                placeholder="Find a brand"
                aria-label="Find a brand"
              />
            </label>
            <div className="filter-section__body--list">
              {visibleBrands.map((brand) => (
                <FilterCheckbox
                  key={brand.name}
                  checked={filters.brands.includes(brand.name)}
                  label={brand.name}
                  count={brand.count}
                  onChange={() => update({ brands: toggleItem(filters.brands, brand.name) })}
                />
              ))}
              {visibleBrands.length === 0 ? (
                <p className="filter-empty">No brand matches “{brandSearch}”.</p>
              ) : null}
            </div>
            {!brandSearch && brands.length > 10 ? (
              <button
                type="button"
                className="filter-more"
                onClick={() => setShowAllBrands((current) => !current)}
              >
                {showAllBrands ? "Show fewer brands" : `Show all ${brands.length} brands`}
                <ChevronDown size={14} className={cx(showAllBrands && "is-rotated")} />
              </button>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="filter-section">
        <button
          type="button"
          className="filter-section__head"
          onClick={() => setOpenSections((current) => ({ ...current, price: !current.price }))}
          aria-expanded={openSections.price}
        >
          <span>Price</span>
          <ChevronDown size={16} className={cx(!openSections.price && "is-rotated")} />
        </button>
        {openSections.price ? (
          <div className="filter-section__body">
            <div className="price-range">
              <label>
                <span>Min ₹</span>
                <input
                  type="number"
                  min={0}
                  inputMode="numeric"
                  value={priceMin}
                  onChange={(event) => setPriceMin(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") applyPrice();
                  }}
                  placeholder="0"
                />
              </label>
              <span className="price-range__dash" aria-hidden="true" />
              <label>
                <span>Max ₹</span>
                <input
                  type="number"
                  min={0}
                  inputMode="numeric"
                  value={priceMax}
                  onChange={(event) => setPriceMax(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") applyPrice();
                  }}
                  placeholder="999"
                />
              </label>
            </div>
            <button type="button" className="filter-apply" onClick={applyPrice}>
              Apply price
            </button>
            {facets?.price ? (
              <p className="filter-hint">
                Catalogue range ₹{Math.floor(facets.price.min)}–₹{Math.ceil(facets.price.max)}
              </p>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="filter-section">
        <button
          type="button"
          className="filter-section__head"
          onClick={() =>
            setOpenSections((current) => ({ ...current, availability: !current.availability }))
          }
          aria-expanded={openSections.availability}
        >
          <span>Availability</span>
          <ChevronDown size={16} className={cx(!openSections.availability && "is-rotated")} />
        </button>
        {openSections.availability ? (
          <div className="filter-section__body filter-section__body--list">
            {AVAILABILITY_VALUES.map((value: Availability) => (
              <FilterCheckbox
                key={value}
                checked={filters.availability.includes(value)}
                label={availabilityLabel(value)}
                count={availabilityCounts.get(value)}
                onChange={() =>
                  update({ availability: toggleItem(filters.availability, value) })
                }
              />
            ))}
          </div>
        ) : null}
      </div>

      <div className="filter-section">
        <button
          type="button"
          className="filter-section__head"
          onClick={() => setOpenSections((current) => ({ ...current, select: !current.select }))}
          aria-expanded={openSections.select}
        >
          <span>More ways to shop</span>
          <ChevronDown size={16} className={cx(!openSections.select && "is-rotated")} />
        </button>
        {openSections.select ? (
          <div className="filter-section__body">
            <label className="select-toggle">
              <span>
                <strong>Thelawala Select</strong>
                <small>Private-label products only</small>
              </span>
              <input
                type="checkbox"
                checked={filters.privateOnly}
                onChange={(event) => update({ privateOnly: event.target.checked })}
              />
              <span className="select-toggle__track" aria-hidden="true">
                <span />
              </span>
            </label>
          </div>
        ) : null}
      </div>

      <div className="filters-panel__foot">
        <span>{hasFilters(filters) ? `${activeCount} active filter${activeCount === 1 ? "" : "s"}` : "No filters applied"}</span>
        {hasFilters(filters) ? (
          <button type="button" onClick={onReset}>
            Clear all
          </button>
        ) : null}
      </div>
    </aside>
  );
}
