"use client";

import Image from "next/image";
import {
  ArrowRight,
  Clock3,
  CornerDownLeft,
  LoaderCircle,
  Plus,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { fetchSuggestions } from "@/lib/api";
import { availabilityMeta, cx, debounceDelay, priceLabel } from "@/lib/format";
import { productImage } from "@/lib/images";
import type {
  CartLine,
  Category,
  MetaResponse,
  ProductCard,
  RecentSearch,
  SuggestResponse,
} from "@/lib/types";

export interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (value: string) => void;
  onOpenProduct: (sku: string) => void;
  onAddToCart: (product: ProductCard) => void;
  onSelectCategory: (category: string) => void;
  meta: MetaResponse | null;
  featured: ProductCard[];
  recentSearches: RecentSearch[];
  cart: Record<string, CartLine>;
}

function SuggestionProduct({
  product,
  fallback,
  active,
  quantity,
  onOpen,
  onAdd,
}: {
  product: ProductCard;
  fallback?: boolean;
  active: boolean;
  quantity: number;
  onOpen: () => void;
  onAdd: () => void;
}) {
  const stock = availabilityMeta(product);
  return (
    <div
      className={cx("suggest-product", active && "is-active")}
      role="option"
      aria-selected={active}
      onMouseDown={(event) => event.preventDefault()}
    >
      <button className="suggest-product__link" type="button" onClick={onOpen}>
        <span className="suggest-product__image">
          <Image
            src={productImage(product)}
            alt=""
            fill
            sizes="56px"
            className="suggest-product__img"
          />
        </span>
        <span className="suggest-product__copy">
          <span className="suggest-product__eyebrow">
            {product.brand}
            {fallback ? " · Popular pick" : ""}
          </span>
          <strong>{product.name}</strong>
          <span className="suggest-product__meta">
            {product.pack_size}
            <span className={cx("stock-dot", `stock-dot--${stock.tone}`)} />
            {stock.label}
          </span>
        </span>
      </button>
      <div className="suggest-product__buy">
        <span className="suggest-product__price">{priceLabel(product)}</span>
        <button
          type="button"
          className={cx("mini-add", quantity > 0 && "is-added")}
          onClick={onAdd}
          disabled={product.availability === "out_of_stock"}
          aria-label={`Add ${product.name} to basket`}
        >
          {quantity > 0 ? <span>{quantity}</span> : <Plus size={14} strokeWidth={2.5} />}
        </button>
      </div>
    </div>
  );
}

function CategoryMini({
  category,
  onSelect,
}: {
  category: Category;
  onSelect: () => void;
}) {
  return (
    <button type="button" className="suggest-category" onClick={onSelect}>
      <span className="suggest-category__icon" aria-hidden="true">
        {category.icon}
      </span>
      <span>
        <strong>{category.name}</strong>
        <small>{category.count} products</small>
      </span>
      <ArrowRight size={14} />
    </button>
  );
}

export default function SearchBar({
  value,
  onChange,
  onSubmit,
  onOpenProduct,
  onAddToCart,
  onSelectCategory,
  meta,
  featured,
  recentSearches,
  cart,
}: SearchBarProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [focused, setFocused] = useState(false);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<SuggestResponse | null>(null);
  const [error, setError] = useState("");
  const [activeIndex, setActiveIndex] = useState(-1);

  const query = value.trim();

  useEffect(() => {
    if (!focused) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const response = await fetchSuggestions(query, 10, controller.signal);
        setData(response);
        setActiveIndex(-1);
      } catch (fetchError) {
        if (fetchError instanceof DOMException && fetchError.name === "AbortError") return;
        setError("Suggestions are taking a moment. Press Enter to search anyway.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, query ? debounceDelay(query.length) : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [focused, query]);

  useEffect(() => {
    if (!focused) return;
    const handlePointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setFocused(false);
      }
    };
    document.addEventListener("pointerdown", handlePointerDown);
    return () => document.removeEventListener("pointerdown", handlePointerDown);
  }, [focused]);

  useEffect(() => {
    const handleShortcut = (event: globalThis.KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const isTyping =
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA" ||
        target?.isContentEditable;
      if ((event.key === "/" && !isTyping) || ((event.metaKey || event.ctrlKey) && event.key === "k")) {
        event.preventDefault();
        inputRef.current?.focus();
        setFocused(true);
      }
    };
    document.addEventListener("keydown", handleShortcut);
    return () => document.removeEventListener("keydown", handleShortcut);
  }, []);

  const products = useMemo(() => {
    const primary = data?.products || [];
    const seen = new Set(primary.map((product) => product.sku));
    const fallback = featured.filter((product) => !seen.has(product.sku));
    const merged = [...primary, ...fallback].slice(0, 10);
    return merged.map((product) => ({
      product,
      fallback: !seen.has(product.sku),
    }));
  }, [data?.products, featured]);

  const querySuggestions = data?.queries || [];
  const categorySuggestions = data?.categories || [];
  const total = data?.total || 0;
  const showPanel = Boolean(
    focused && (loading || error || query || data || recentSearches.length > 0)
  );
  const panelTitle = query
    ? products.length
      ? `${products.length} instant picks for “${query}”`
      : `No direct products for “${query}” yet`
    : "Trending in Thelawala";

  function submit(nextValue: string) {
    const clean = nextValue.trim();
    setFocused(false);
    inputRef.current?.blur();
    onSubmit(clean);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submit(value);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((current) => Math.min(current + 1, products.length - 1));
      return;
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((current) => Math.max(current - 1, -1));
      return;
    }
    if (event.key === "Escape") {
      setFocused(false);
      inputRef.current?.blur();
      return;
    }
    if (event.key === "Enter" && activeIndex >= 0 && products[activeIndex]) {
      event.preventDefault();
      onOpenProduct(products[activeIndex].product.sku);
      setFocused(false);
    }
  }

  return (
    <div className="search-root" ref={rootRef}>
      <form className={cx("search-shell", focused && "is-focused")} onSubmit={handleSubmit}>
        <Search className="search-shell__icon" size={21} strokeWidth={2.2} />
        <input
          ref={inputRef}
          className="search-shell__input"
          type="text"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onFocus={() => setFocused(true)}
          onKeyDown={handleKeyDown}
          placeholder="Search milk, atta, dal, snacks…"
          aria-label="Search groceries"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showPanel}
          aria-controls="global-suggestions"
          maxLength={100}
          autoComplete="off"
        />
        {value ? (
          <button
            className="search-shell__clear"
            type="button"
            onClick={() => {
              onChange("");
              inputRef.current?.focus();
            }}
            aria-label="Clear search"
          >
            <X size={17} />
          </button>
        ) : (
          <span className="search-shell__shortcut" aria-hidden="true">
            <span>/</span>
          </span>
        )}
        <button className="search-shell__button" type="submit" aria-label="Search">
          <Search size={18} />
        </button>
      </form>

      {showPanel ? (
        <div className="suggest-panel" id="global-suggestions" role="listbox">
          <div className="suggest-panel__head">
            <span className="suggest-panel__spark">
              <Sparkles size={15} />
            </span>
            <div>
              <strong>{panelTitle}</strong>
              <span>
                {query
                  ? total
                    ? `${total} matching products · results update as you type`
                    : "Try a shorter word, a brand, or browse an aisle"
                  : "Ten fast recommendations before you finish typing"}
              </span>
            </div>
            {loading ? <LoaderCircle className="suggest-spinner" size={20} /> : null}
          </div>

          <div className="suggest-panel__body">
            <div className="suggest-products" aria-busy={loading}>
              {loading && products.length === 0
                ? Array.from({ length: 6 }).map((_, index) => (
                    <div className="suggest-skeleton" key={index}>
                      <span className="skeleton skeleton--thumb" />
                      <span className="suggest-skeleton__lines">
                        <span className="skeleton skeleton--line-sm" />
                        <span className="skeleton skeleton--line" />
                      </span>
                    </div>
                  ))
                : products.map(({ product, fallback }, index) => (
                    <SuggestionProduct
                      key={`${product.sku}-${fallback ? "fallback" : "match"}`}
                      product={product}
                      fallback={fallback}
                      active={activeIndex === index}
                      quantity={cart[product.sku]?.quantity || 0}
                      onOpen={() => {
                        onOpenProduct(product.sku);
                        setFocused(false);
                      }}
                      onAdd={() => onAddToCart(product)}
                    />
                  ))}

              {!loading && products.length === 0 ? (
                <div className="suggest-empty">
                  <Search size={20} />
                  <div>
                    <strong>No direct match yet</strong>
                    <span>Try “milk”, “atta”, “dal” or browse a category.</span>
                  </div>
                </div>
              ) : null}
            </div>

            <aside className="suggest-aside">
              {querySuggestions.length > 0 ? (
                <div className="suggest-block">
                  <p className="suggest-block__label">Search ideas</p>
                  {querySuggestions.slice(0, 5).map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      className="suggest-query"
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => submit(suggestion)}
                    >
                      <Search size={13} />
                      <span>{suggestion}</span>
                      <CornerDownLeft size={12} />
                    </button>
                  ))}
                </div>
              ) : null}

              {categorySuggestions.length > 0 ? (
                <div className="suggest-block">
                  <p className="suggest-block__label">Aisles</p>
                  {categorySuggestions.map((category) => (
                    <CategoryMini
                      key={category.name}
                      category={category}
                      onSelect={() => {
                        onSelectCategory(category.name);
                        setFocused(false);
                      }}
                    />
                  ))}
                </div>
              ) : null}

              {!query && recentSearches.length > 0 ? (
                <div className="suggest-block">
                  <p className="suggest-block__label">Recent searches</p>
                  {recentSearches.slice(0, 5).map((item) => (
                    <button
                      key={`${item.query}-${item.at}`}
                      type="button"
                      className="suggest-query"
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => submit(item.query)}
                    >
                      <Clock3 size={13} />
                      <span>{item.query}</span>
                    </button>
                  ))}
                </div>
              ) : null}

              {!query && meta?.app.examples.length ? (
                <div className="suggest-block">
                  <p className="suggest-block__label">Try a smart query</p>
                  <div className="suggest-examples">
                    {meta.app.examples.slice(0, 4).map((example) => (
                      <button key={example} type="button" onClick={() => submit(example)}>
                        {example}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}

              {error ? <p className="suggest-error">{error}</p> : null}

              <button
                type="button"
                className="suggest-all"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => submit(query)}
              >
                <span>
                  {query ? (total ? `Search all ${total} matches` : "Search the catalogue") : "Browse all groceries"}
                </span>
                <ArrowRight size={16} />
              </button>
              <p className="suggest-footnote">Stock, prices and inventory are synthetic demo data.</p>
            </aside>
          </div>

          <div className="suggest-panel__footer">
            <span>
              <kbd>↑</kbd>
              <kbd>↓</kbd> to move
            </span>
            <span>
              <kbd>Enter</kbd> to open or search
            </span>
            <span>
              <kbd>Esc</kbd> to close
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
