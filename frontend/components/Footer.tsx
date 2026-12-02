"use client";

import { ArrowRight, Leaf, Search } from "lucide-react";
import type { MetaResponse } from "@/lib/types";

interface FooterProps {
  meta: MetaResponse | null;
  onHome: () => void;
  onBrowseAll: () => void;
  onSearch: (query: string) => void;
  onSelectCategory: (category: string) => void;
  onNotify: (message: string) => void;
}

export default function Footer({
  meta,
  onHome,
  onBrowseAll,
  onSearch,
  onSelectCategory,
  onNotify,
}: FooterProps) {
  return (
    <footer className="site-footer">
      <div className="site-footer__top">
        <div className="site-footer__brand">
          <button type="button" className="brand brand--footer" onClick={onHome}>
            <span className="brand__mark">
              <Leaf size={22} strokeWidth={2.5} />
            </span>
            <span className="brand__copy">
              <strong>thelawala</strong>
              <small>smarter grocery search</small>
            </span>
          </button>
          <p>
            A synthetic grocery platform built around a real hybrid search engine. Search,
            facets, stock signals and rule explanations are available to inspect.
          </p>
          <button type="button" className="footer-search" onClick={onBrowseAll}>
            <Search size={16} />
            Browse the catalogue
            <ArrowRight size={15} />
          </button>
        </div>

        <div className="site-footer__links">
          <div>
            <h3>Shop</h3>
            <button type="button" onClick={onBrowseAll}>
              All groceries
            </button>
            <button type="button" onClick={() => onSearch("Thelawala Select")}>
              Thelawala Select
            </button>
            <button type="button" onClick={() => onSearch("milk bread eggs")}>
              Breakfast edit
            </button>
            <button type="button" onClick={() => onSearch("detergent dishwash")}>
              Clean home
            </button>
          </div>
          <div>
            <h3>Aisles</h3>
            {(meta?.categories || []).slice(0, 6).map((category) => (
              <button
                key={category.name}
                type="button"
                onClick={() => onSelectCategory(category.name)}
              >
                {category.name}
              </button>
            ))}
          </div>
          <div>
            <h3>Platform</h3>
            <a href="/api/v1/health/ready" target="_blank" rel="noreferrer">
              API readiness
            </a>
            <a href="/api/v1/meta" target="_blank" rel="noreferrer">
              Catalogue metadata
            </a>
            <a href="https://unsplash.com" target="_blank" rel="noreferrer">
              Photo credits
            </a>
            <button
              type="button"
              onClick={() =>
                onNotify("This demo has no account, payment or order backend connected.")
              }
            >
              Checkout status
            </button>
          </div>
        </div>
      </div>

      <div className="site-footer__bottom">
        <p>
          <strong>Synthetic data notice.</strong> Catalogue, inventory, search logs, ratings-free
          product badges and delivery promises are synthetic. Product photography is illustrative
          and sourced from Unsplash. This is not a real store, not a production checkout and not a
          claim about real Thelawala inventory or customer behaviour.
        </p>
        <div>
          <span>© {new Date().getFullYear()} Thelawala synthetic demo</span>
          <span>Hybrid search · FastAPI · Next.js</span>
        </div>
      </div>
    </footer>
  );
}
