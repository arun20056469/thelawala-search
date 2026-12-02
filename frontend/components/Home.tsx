"use client";

import Image from "next/image";
import {
  ArrowRight,
  BadgeCheck,
  Clock3,
  MapPin,
  PackageCheck,
  ShieldCheck,
  Sparkles,
  Truck,
  Undo2,
  Zap,
} from "lucide-react";
import ProductCard from "./ProductCard";
import { ProductGridSkeleton } from "./ProductCard";
import { formatCount, priceLabel } from "@/lib/format";
import { categoryImage, heroImage, privateLabelImage, productImage } from "@/lib/images";
import type { CartLine, MetaResponse, ProductCard as ProductCardType } from "@/lib/types";

interface HomeProps {
  meta: MetaResponse | null;
  featured: ProductCardType[];
  featuredLoading: boolean;
  cart: Record<string, CartLine>;
  onBrowseAll: () => void;
  onSearch: (query: string) => void;
  onSelectCategory: (category: string) => void;
  onOpenProduct: (sku: string) => void;
  onAdd: (product: ProductCardType) => void;
}

const routines = [
  {
    eyebrow: "MORNING",
    title: "Breakfast, sorted",
    copy: "Milk, bread, eggs and everything before the first meeting.",
    query: "milk bread eggs",
    className: "routine-card--breakfast",
  },
  {
    eyebrow: "CLEAN HOME",
    title: "A fresher reset",
    copy: "Detergents, dishwash and the small stuff that keeps home easy.",
    query: "detergent dishwash",
    className: "routine-card--clean",
  },
  {
    eyebrow: "SNACK DRAWER",
    title: "Better little breaks",
    copy: "Chips, biscuits and tea-time picks for the whole household.",
    query: "biscuits snacks",
    className: "routine-card--snacks",
  },
];

export default function Home({
  meta,
  featured,
  featuredLoading,
  cart,
  onBrowseAll,
  onSearch,
  onSelectCategory,
  onOpenProduct,
  onAdd,
}: HomeProps) {
  const heroProduct =
    featured.find((product) => product.availability === "in_stock") || featured[0] || null;
  const featuredProducts = featured.slice(0, 8);
  const categories = meta?.categories || [];
  const examples = meta?.app.examples.slice(0, 4) || ["milk under 100", "atta 5kg", "dal", "snacks"];

  return (
    <main id="main-content" className="home-page">
      <section className="hero">
        <div className="hero__copy">
          <div className="hero__kicker">
            <span className="hero__kicker-icon">
              <Sparkles size={15} />
            </span>
            HYBRID SEARCH · REAL RETRIEVAL · SYNTHETIC CATALOGUE
          </div>
          <h1>
            The weekly shop,
            <br />
            <em>thought through.</em>
          </h1>
          <p className="hero__lede">
            Search the way you actually speak. Thelawala blends BM25, multilingual embeddings,
            typo-tolerant matching and business rules to find the right pack, at the right price,
            with stock you can trust.
          </p>

          <div className="hero__actions">
            <button type="button" className="button button--primary" onClick={onBrowseAll}>
              Shop all aisles
              <ArrowRight size={17} />
            </button>
            <a className="button button--ghost" href="#todays-picks">
              See today&apos;s picks
            </a>
          </div>

          <div className="hero__quick">
            <span>Try</span>
            {examples.map((example) => (
              <button key={example} type="button" onClick={() => onSearch(example)}>
                {example}
              </button>
            ))}
          </div>

          <div className="hero__stats">
            <div>
              <strong>{meta ? formatCount(meta.catalog.products) : "1,100"}</strong>
              <span>synthetic products</span>
            </div>
            <div>
              <strong>{meta ? formatCount(meta.catalog.categories) : "11"}</strong>
              <span>grocery aisles</span>
            </div>
            <div>
              <strong>10</strong>
              <span>instant picks while typing</span>
            </div>
          </div>
        </div>

        <div className="hero__visual">
          <div className="hero__image-frame">
            <Image
              src={heroImage}
              alt="Fresh groceries arranged in a market basket"
              fill
              priority
              sizes="(max-width: 980px) 100vw, 52vw"
              className="hero__image"
            />
            <div className="hero__image-shade" />
            <div className="hero__image-caption">
              <span className="hero__live-dot" />
              Fresh picks, ready to pack
            </div>
          </div>

          <div className="hero-float hero-float--search">
            <span className="hero-float__icon">
              <Zap size={18} />
            </span>
            <div>
              <strong>10 instant picks</strong>
              <span>before you finish typing</span>
            </div>
            <div className="hero-float__bars" aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
          </div>

          {heroProduct ? (
            <div className="hero-float hero-float--product">
              <div className="hero-float__thumb">
                <Image
                  src={productImage(heroProduct)}
                  alt=""
                  fill
                  sizes="72px"
                  className="hero-float__thumb-img"
                />
              </div>
              <div className="hero-float__product-copy">
                <span>{heroProduct.brand}</span>
                <strong>{heroProduct.name}</strong>
                <small>{heroProduct.pack_size}</small>
              </div>
              <div className="hero-float__buy">
                <strong>{priceLabel(heroProduct)}</strong>
                <button type="button" onClick={() => onAdd(heroProduct)}>
                  Add
                </button>
              </div>
            </div>
          ) : null}

          <div className="hero-float hero-float--delivery">
            <Clock3 size={17} />
            <div>
              <strong>12–20 min</strong>
              <span>demo delivery promise</span>
            </div>
          </div>
        </div>
      </section>

      <section className="section category-section" id="aisles">
        <div className="section-head">
          <div>
            <span className="eyebrow">SHOP BY AISLE</span>
            <h2>A whole store, one tap away</h2>
          </div>
          <button type="button" className="text-link" onClick={onBrowseAll}>
            Browse all groceries
            <ArrowRight size={16} />
          </button>
        </div>

        {meta ? (
          <div className="category-grid">
            {categories.map((category) => (
              <button
                key={category.name}
                type="button"
                className="category-card"
                onClick={() => onSelectCategory(category.name)}
              >
                <span className="category-card__image">
                  <Image
                    src={categoryImage(category.name)}
                    alt=""
                    fill
                    sizes="(max-width: 740px) 34vw, 150px"
                    className="category-card__img"
                  />
                  <span className="category-card__arrow">
                    <ArrowRight size={14} />
                  </span>
                </span>
                <span className="category-card__name">{category.name}</span>
                <span className="category-card__meta">
                  {formatCount(category.count)} products · {formatCount(category.in_stock)} in stock
                </span>
              </button>
            ))}
          </div>
        ) : (
          <div className="category-grid">
            {Array.from({ length: 6 }).map((_, index) => (
              <div className="category-card category-card--skeleton" key={index}>
                <span className="skeleton category-card__image" />
                <span className="skeleton skeleton--line" />
                <span className="skeleton skeleton--line-xs" />
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="section" id="todays-picks">
        <div className="section-head">
          <div>
            <span className="eyebrow">CURATED FOR THE WEEK</span>
            <h2>Today&apos;s smart picks</h2>
            <p>Popular catalogue items across dairy, staples, snacks and home essentials.</p>
          </div>
          <button type="button" className="text-link" onClick={onBrowseAll}>
            View all
            <ArrowRight size={16} />
          </button>
        </div>

        {featuredLoading && featuredProducts.length === 0 ? (
          <ProductGridSkeleton count={8} />
        ) : (
          <div className="product-grid product-grid--home">
            {featuredProducts.map((product) => (
              <ProductCard
                key={product.sku}
                product={product}
                quantity={cart[product.sku]?.quantity || 0}
                onOpen={onOpenProduct}
                onAdd={onAdd}
              />
            ))}
          </div>
        )}
      </section>

      <section className="section">
        <div className="select-banner">
          <div className="select-banner__copy">
            <span className="select-banner__tag">
              <BadgeCheck size={15} />
              THELAWALA SELECT
            </span>
            <h2>Everyday quality. Own-label value.</h2>
            <p>
              Private-label staples come from the same catalogue, with the same honest stock
              signals and no made-up discounts. They rank on relevance, not placement.
            </p>
            <div className="select-banner__actions">
              <button
                type="button"
                className="button button--lime"
                onClick={() => onSearch("Thelawala Select")}
              >
                Shop Thelawala Select
                <ArrowRight size={16} />
              </button>
              <span>{meta ? `${formatCount(meta.catalog.products)} synthetic products` : "Synthetic catalogue"}</span>
            </div>
          </div>
          <div className="select-banner__visual">
            <div className="select-banner__image">
              <Image
                src={privateLabelImage}
                alt="Private-label pantry staple"
                fill
                sizes="(max-width: 900px) 80vw, 420px"
                className="select-banner__img"
              />
            </div>
            <div className="select-banner__stamp">
              <strong>SELECT</strong>
              <span>honest value</span>
            </div>
          </div>
        </div>
      </section>

      <section className="section routine-section">
        <div className="section-head">
          <div>
            <span className="eyebrow">SHOP THE MOMENT</span>
            <h2>Built around your routine</h2>
          </div>
        </div>
        <div className="routine-grid">
          {routines.map((routine) => (
            <button
              key={routine.title}
              type="button"
              className={`routine-card ${routine.className}`}
              onClick={() => onSearch(routine.query)}
            >
              <span className="routine-card__eyebrow">{routine.eyebrow}</span>
              <strong>{routine.title}</strong>
              <span>{routine.copy}</span>
              <span className="routine-card__link">
                Shop the edit
                <ArrowRight size={15} />
              </span>
            </button>
          ))}
        </div>
      </section>

      <section className="section trust-row">
        <div>
          <Truck size={20} />
          <span>
            <strong>12–20 min</strong>
            <small>Demo delivery promise</small>
          </span>
        </div>
        <div>
          <PackageCheck size={20} />
          <span>
            <strong>Honest stock</strong>
            <small>In stock, low, unknown, restock</small>
          </span>
        </div>
        <div>
          <ShieldCheck size={20} />
          <span>
            <strong>Constraint-safe</strong>
            <small>No discontinued items in results</small>
          </span>
        </div>
        <div>
          <Undo2 size={20} />
          <span>
            <strong>Easy substitutions</strong>
            <small>Alternatives are clearly labelled</small>
          </span>
        </div>
      </section>

      <section className="section home-disclaimer">
        <MapPin size={18} />
        <p>
          <strong>Synthetic storefront.</strong> The catalogue, inventory, delivery promise and
          search logs are synthetic. Product photography is illustrative. No orders, payments or
          real customer data are involved.
        </p>
      </section>
    </main>
  );
}
