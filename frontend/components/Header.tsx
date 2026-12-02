"use client";

import {
  ChevronDown,
  Leaf,
  MapPin,
  Menu,
  ShoppingBag,
  UserRound,
} from "lucide-react";
import { cx, formatCount } from "@/lib/format";
import type { MetaResponse } from "@/lib/types";
import SearchBar, { type SearchBarProps } from "./SearchBar";

export interface HeaderProps extends SearchBarProps {
  meta: MetaResponse | null;
  cartCount: number;
  activeCategory: string | null;
  onOpenCart: () => void;
  onHome: () => void;
  onNotify: (message: string) => void;
}

export default function Header(props: HeaderProps) {
  const {
    meta,
    cartCount,
    activeCategory,
    onOpenCart,
    onHome,
    onNotify,
    onSelectCategory,
    ...searchProps
  } = props;

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <div className="announcement">
        <div className="announcement__inner">
          <span className="announcement__tag">
            <Leaf size={13} />
            SYNTHETIC DEMO
          </span>
          <span className="announcement__message">
            A realistic grocery platform powered by a synthetic catalogue and a real hybrid search engine.
          </span>
          <span className="announcement__promise">Free delivery over ₹499 · 12–20 min demo promise</span>
        </div>
      </div>

      <header className="site-header">
        <div className="header-main">
          <button className="brand" type="button" onClick={onHome} aria-label="Thelawala home">
            <span className="brand__mark">
              <Leaf size={22} strokeWidth={2.5} />
            </span>
            <span className="brand__copy">
              <strong>thelawala</strong>
              <small>smarter grocery search</small>
            </span>
          </button>

          <button
            className="location-pill"
            type="button"
            onClick={() => onNotify("Address selection is disabled in this synthetic demo.")}
          >
            <span className="location-pill__icon">
              <MapPin size={17} />
            </span>
            <span>
              <small>Deliver to</small>
              <strong>Bengaluru 560001</strong>
            </span>
            <ChevronDown size={15} />
          </button>

          <SearchBar {...searchProps} meta={meta} onSelectCategory={onSelectCategory} />

          <div className="header-actions">
            <button
              className="header-action header-action--account"
              type="button"
              onClick={() => onNotify("Accounts and saved addresses are disabled in this demo.")}
            >
              <UserRound size={21} />
              <span>
                <small>Hello, sign in</small>
                <strong>Account</strong>
              </span>
            </button>
            <button className="header-action header-action--cart" type="button" onClick={onOpenCart}>
              <span className="cart-icon-wrap">
                <ShoppingBag size={22} />
                {cartCount > 0 ? <span className="cart-count">{cartCount > 99 ? "99+" : cartCount}</span> : null}
              </span>
              <span>
                <small>Your basket</small>
                <strong>{cartCount ? `${formatCount(cartCount)} item${cartCount === 1 ? "" : "s"}` : "Empty"}</strong>
              </span>
            </button>
          </div>
        </div>

        <nav className="category-nav" aria-label="Grocery categories">
          <div className="category-nav__inner">
            <button
              type="button"
              className={cx("nav-chip", !activeCategory && "is-active")}
              onClick={onHome}
            >
              <Menu size={15} />
              All groceries
            </button>
            {(meta?.categories || []).map((category) => (
              <button
                key={category.name}
                type="button"
                className={cx("nav-chip", activeCategory === category.name && "is-active")}
                onClick={() => onSelectCategory(category.name)}
              >
                <span className="nav-chip__emoji" aria-hidden="true">
                  {category.icon}
                </span>
                {category.name}
              </button>
            ))}
          </div>
        </nav>
      </header>
    </>
  );
}
