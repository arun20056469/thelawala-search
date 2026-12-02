"use client";

import { AlertCircle, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import CartDrawer from "./CartDrawer";
import Footer from "./Footer";
import Header from "./Header";
import Home from "./Home";
import ProductModal from "./ProductModal";
import SearchResults from "./SearchResults";
import Toast, { type ToastMessage } from "./Toast";
import { fetchMeta, fetchProduct, fetchSearch } from "@/lib/api";
import {
  buildSearchPath,
  emptyFilters,
  hasSearchContext,
  PAGE_SIZE,
  stateFromParams,
} from "@/lib/search";
import {
  readCart,
  readRecentSearches,
  writeCart,
  writeRecentSearches,
} from "@/lib/storage";
import type {
  CartLine,
  MetaResponse,
  ProductCard,
  RecentSearch,
  SearchFiltersState,
  SearchResponse,
  SortValue,
} from "@/lib/types";

type View = "home" | "search";

function friendlyError(error: unknown): string {
  const message = error instanceof Error ? error.message : "The request did not complete.";
  if (/503|warming|not ready|unavailable/i.test(message)) {
    return "The search engine is still warming up. Give it a few seconds, then retry.";
  }
  return message;
}

export default function Storefront() {
  const [hydrated, setHydrated] = useState(false);
  const [view, setView] = useState<View>("home");
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [featured, setFeatured] = useState<ProductCard[]>([]);
  const [featuredLoading, setFeaturedLoading] = useState(true);
  const [bootError, setBootError] = useState("");
  const [bootToken, setBootToken] = useState(0);

  const [inputValue, setInputValue] = useState("");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<SearchFiltersState>(emptyFilters);
  const [sort, setSort] = useState<SortValue>("relevance");
  const [page, setPage] = useState(1);
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [resultsLoading, setResultsLoading] = useState(false);
  const [resultsError, setResultsError] = useState("");
  const [retryToken, setRetryToken] = useState(0);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const [cart, setCart] = useState<Record<string, CartLine>>({});
  const [recentSearches, setRecentSearches] = useState<RecentSearch[]>([]);
  const [cartOpen, setCartOpen] = useState(false);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const [modalSku, setModalSku] = useState<string | null>(null);
  const [modalProduct, setModalProduct] = useState<ProductCard | null>(null);
  const [modalLoading, setModalLoading] = useState(false);
  const modalRequestRef = useRef(0);

  function notify(message: string, tone: ToastMessage["tone"] = "info") {
    setToast({ id: Date.now(), message, tone });
  }

  useEffect(() => {
    setCart(readCart());
    setRecentSearches(readRecentSearches());
    const params = new URLSearchParams(window.location.search);
    const initial = stateFromParams(params);
    setInputValue(initial.query);
    setQuery(initial.query);
    setFilters(initial.filters);
    setSort(initial.sort);
    setPage(initial.page);
    setView(hasSearchContext(params, window.location.pathname) ? "search" : "home");
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    const controller = new AbortController();
    setBootError("");
    fetchMeta(controller.signal)
      .then((response) => setMeta(response))
      .catch((error) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setBootError(friendlyError(error));
      });
    return () => controller.abort();
  }, [hydrated, bootToken]);

  useEffect(() => {
    if (!hydrated) return;
    const controller = new AbortController();
    setFeaturedLoading(true);
    fetchSearch(
      {
        query: "",
        page: 1,
        pageSize: 12,
        filters: emptyFilters(),
        sort: "popular",
      },
      controller.signal
    )
      .then((response) => {
        setFeatured(response.results);
      })
      .catch((error) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setBootError(friendlyError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setFeaturedLoading(false);
      });
    return () => controller.abort();
  }, [hydrated, bootToken]);

  useEffect(() => {
    if (!hydrated || view !== "search") return;
    const controller = new AbortController();
    setResultsLoading(true);
    setResultsError("");
    fetchSearch(
      {
        query,
        page,
        pageSize: PAGE_SIZE,
        filters,
        sort,
      },
      controller.signal
    )
      .then((response) => setResults(response))
      .catch((error) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setResultsError(friendlyError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setResultsLoading(false);
      });
    return () => controller.abort();
  }, [hydrated, view, query, page, filters, sort, retryToken]);

  useEffect(() => {
    if (!hydrated) return;
    const path =
      view === "search"
        ? buildSearchPath({ query, page, sort, filters })
        : "/";
    window.history.replaceState({}, "", path);
  }, [hydrated, view, query, page, sort, filters]);

  useEffect(() => {
    if (!hydrated) return;
    writeCart(cart);
  }, [cart, hydrated]);

  useEffect(() => {
    if (!hydrated) return;
    writeRecentSearches(recentSearches);
  }, [recentSearches, hydrated]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!cartOpen && !modalSku) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (modalSku) closeProduct();
      else setCartOpen(false);
    };
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", handleEscape);
    };
  }, [cartOpen, modalSku]);

  useEffect(() => {
    const handlePop = () => {
      const params = new URLSearchParams(window.location.search);
      const next = stateFromParams(params);
      setInputValue(next.query);
      setQuery(next.query);
      setFilters(next.filters);
      setSort(next.sort);
      setPage(next.page);
      setView(hasSearchContext(params, window.location.pathname) ? "search" : "home");
      setMobileFiltersOpen(false);
    };
    window.addEventListener("popstate", handlePop);
    return () => window.removeEventListener("popstate", handlePop);
  }, []);

  const cartLines = useMemo(() => Object.values(cart), [cart]);
  const cartCount = useMemo(
    () => cartLines.reduce((total, line) => total + line.quantity, 0),
    [cartLines]
  );
  const subtotal = useMemo(
    () => cartLines.reduce((total, line) => total + line.product.price * line.quantity, 0),
    [cartLines]
  );

  const relatedProducts = useMemo(() => {
    if (!modalProduct) return [];
    const scene = results?.results?.length ? results.results : featured;
    return scene
      .filter(
        (product) =>
          product.sku !== modalProduct.sku &&
          product.category === modalProduct.category &&
          product.availability !== "out_of_stock"
      )
      .slice(0, 4);
  }, [modalProduct, results?.results, featured]);

  function rememberSearch(nextQuery: string) {
    const clean = nextQuery.trim();
    if (!clean) return;
    setRecentSearches((current) => {
      const next = [
        { query: clean, at: Date.now() },
        ...current.filter((item) => item.query.toLowerCase() !== clean.toLowerCase()),
      ].slice(0, 8);
      return next;
    });
  }

  function scrollTop() {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleSearch(nextQuery: string) {
    setInputValue(nextQuery);
    setQuery(nextQuery.trim());
    setPage(1);
    setView("search");
    setMobileFiltersOpen(false);
    rememberSearch(nextQuery);
    scrollTop();
  }

  function handleBrowseAll() {
    setInputValue("");
    setQuery("");
    setFilters(emptyFilters());
    setSort("relevance");
    setPage(1);
    setView("search");
    setMobileFiltersOpen(false);
    scrollTop();
  }

  function handleHome() {
    setInputValue("");
    setQuery("");
    setFilters(emptyFilters());
    setSort("relevance");
    setPage(1);
    setView("home");
    setMobileFiltersOpen(false);
    scrollTop();
  }

  function handleSelectCategory(category: string) {
    setInputValue("");
    setQuery("");
    setFilters({ ...emptyFilters(), categories: [category] });
    setSort("relevance");
    setPage(1);
    setView("search");
    setMobileFiltersOpen(false);
    scrollTop();
  }

  function handleFilterChange(nextFilters: SearchFiltersState) {
    setFilters(nextFilters);
    setPage(1);
    setView("search");
  }

  function handleResetFilters() {
    setFilters(emptyFilters());
    setPage(1);
  }

  function handleSortChange(nextSort: SortValue) {
    setSort(nextSort);
    setPage(1);
  }

  function handlePageChange(nextPage: number) {
    setPage(nextPage);
    window.scrollTo({ top: 220, behavior: "smooth" });
  }

  function addToCart(product: ProductCard, quantity = 1) {
    if (product.availability === "out_of_stock") {
      notify(`${product.name} is out of stock.`, "error");
      return;
    }
    const existing = cart[product.sku]?.quantity || 0;
    const max = product.stock_quantity ?? 20;
    if (existing >= max) {
      notify(`Only ${max} of ${product.name} are available in this synthetic inventory.`, "info");
      return;
    }
    setCart((current) => {
      const currentLine = current[product.sku];
      const currentQuantity = currentLine?.quantity || 0;
      const currentMax = product.stock_quantity ?? 20;
      return {
        ...current,
        [product.sku]: {
          product,
          quantity: Math.min(currentQuantity + quantity, currentMax),
        },
      };
    });
    if (existing + quantity > max) {
      notify(`Only ${max} of ${product.name} are available in this synthetic inventory.`, "info");
    } else {
      notify(`${product.name} added to your basket.`, "success");
    }
  }

  function setCartQuantity(sku: string, quantity: number) {
    setCart((current) => {
      const line = current[sku];
      if (!line) return current;
      if (quantity <= 0) {
        const next = { ...current };
        delete next[sku];
        return next;
      }
      const max = line.product.stock_quantity ?? 20;
      return {
        ...current,
        [sku]: {
          product: line.product,
          quantity: Math.min(quantity, max),
        },
      };
    });
  }

  function removeFromCart(sku: string) {
    setCart((current) => {
      const next = { ...current };
      delete next[sku];
      return next;
    });
    notify("Item removed from your basket.", "info");
  }

  function openProduct(sku: string) {
    const immediate =
      results?.results.find((product) => product.sku === sku) ||
      featured.find((product) => product.sku === sku) ||
      cart[sku]?.product ||
      null;
    const requestId = modalRequestRef.current + 1;
    modalRequestRef.current = requestId;
    setModalSku(sku);
    setModalProduct(immediate);
    setModalLoading(!immediate);
    if (immediate) return;

    fetchProduct(sku)
      .then((product) => {
        if (modalRequestRef.current !== requestId) return;
        if (!product) {
          notify("That product is no longer available.", "error");
          setModalSku(null);
          return;
        }
        setModalProduct(product);
      })
      .catch((error) => {
        if (modalRequestRef.current !== requestId) return;
        notify(friendlyError(error), "error");
        setModalSku(null);
      })
      .finally(() => {
        if (modalRequestRef.current === requestId) setModalLoading(false);
      });
  }

  function closeProduct() {
    modalRequestRef.current += 1;
    setModalSku(null);
    setModalProduct(null);
    setModalLoading(false);
  }

  function buyNow(product: ProductCard, quantity: number) {
    addToCart(product, quantity);
    closeProduct();
    setCartOpen(true);
  }

  return (
    <>
      <Header
        value={inputValue}
        onChange={setInputValue}
        onSubmit={handleSearch}
        onOpenProduct={openProduct}
        onAddToCart={addToCart}
        onSelectCategory={handleSelectCategory}
        meta={meta}
        featured={featured}
        recentSearches={recentSearches}
        cart={cart}
        cartCount={cartCount}
        activeCategory={filters.categories.length === 1 ? filters.categories[0] : null}
        onOpenCart={() => setCartOpen(true)}
        onHome={handleHome}
        onNotify={notify}
      />

      {bootError ? (
        <div className="boot-banner" role="status">
          <AlertCircle size={17} />
          <span>
            <strong>Search service is not ready.</strong> {bootError}
          </span>
          <button
            type="button"
            onClick={() => {
              setBootToken((current) => current + 1);
              setRetryToken((current) => current + 1);
            }}
          >
            <RefreshCw size={14} />
            Retry
          </button>
        </div>
      ) : null}

      {view === "home" ? (
        <Home
          meta={meta}
          featured={featured}
          featuredLoading={featuredLoading}
          cart={cart}
          onBrowseAll={handleBrowseAll}
          onSearch={handleSearch}
          onSelectCategory={handleSelectCategory}
          onOpenProduct={openProduct}
          onAdd={addToCart}
        />
      ) : (
        <SearchResults
          meta={meta}
          results={results}
          facets={results?.facets || null}
          loading={resultsLoading}
          error={resultsError}
          query={query}
          filters={filters}
          sort={sort}
          page={page}
          cart={cart}
          mobileFiltersOpen={mobileFiltersOpen}
          onOpenFilters={() => setMobileFiltersOpen(true)}
          onCloseFilters={() => setMobileFiltersOpen(false)}
          onFilterChange={handleFilterChange}
          onResetFilters={handleResetFilters}
          onSortChange={handleSortChange}
          onPageChange={handlePageChange}
          onOpenProduct={openProduct}
          onAdd={addToCart}
          onSearch={handleSearch}
          onHome={handleHome}
          onRetry={() => setRetryToken((current) => current + 1)}
        />
      )}

      <Footer
        meta={meta}
        onHome={handleHome}
        onBrowseAll={handleBrowseAll}
        onSearch={handleSearch}
        onSelectCategory={handleSelectCategory}
        onNotify={notify}
      />

      <CartDrawer
        open={cartOpen}
        lines={cartLines}
        subtotal={subtotal}
        onClose={() => setCartOpen(false)}
        onQuantity={setCartQuantity}
        onRemove={removeFromCart}
        onCheckout={() => {
          notify("Checkout is disabled in this synthetic demo. No order or payment is created.", "info");
        }}
        onShop={handleBrowseAll}
      />

      <ProductModal
        open={Boolean(modalSku)}
        loading={modalLoading}
        product={modalProduct}
        quantityInCart={modalProduct ? cart[modalProduct.sku]?.quantity || 0 : 0}
        related={relatedProducts}
        cart={cart}
        onClose={closeProduct}
        onAdd={(product, quantity) => addToCart(product, quantity)}
        onBuyNow={buyNow}
        onOpenProduct={openProduct}
      />

      <Toast toast={toast} onClose={() => setToast(null)} />
    </>
  );
}
