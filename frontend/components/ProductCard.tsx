"use client";

import Image from "next/image";
import { Eye, Plus, ShoppingBag } from "lucide-react";
import { availabilityMeta, canAdd, cx, priceLabel } from "@/lib/format";
import { productImage } from "@/lib/images";
import type { ProductCard as ProductCardType } from "@/lib/types";

interface ProductCardProps {
  product: ProductCardType;
  quantity?: number;
  onOpen: (sku: string) => void;
  onAdd: (product: ProductCardType) => void;
  compact?: boolean;
}

export default function ProductCard({
  product,
  quantity = 0,
  onOpen,
  onAdd,
  compact = false,
}: ProductCardProps) {
  const stock = availabilityMeta(product);
  const addable = canAdd(product);
  const lowStock =
    product.availability === "in_stock" &&
    product.stock_quantity !== null &&
    product.stock_quantity <= 5;

  return (
    <article
      className={cx(
        "product-card",
        compact && "product-card--compact",
        product.availability === "out_of_stock" && "is-unavailable"
      )}
    >
      <div className="product-card__media">
        <button
          type="button"
          className="product-card__image-button"
          onClick={() => onOpen(product.sku)}
          aria-label={`View ${product.name}`}
        >
          <Image
            src={productImage(product)}
            alt={product.name}
            fill
            sizes={compact ? "(max-width: 640px) 45vw, 220px" : "(max-width: 640px) 45vw, (max-width: 1100px) 30vw, 260px"}
            className="product-card__image"
          />
        </button>

        <div className="product-card__badges">
          {product.is_private_label ? (
            <span className="product-badge product-badge--select">
              <ShoppingBag size={11} />
              Thelawala Select
            </span>
          ) : lowStock ? (
            <span className="product-badge product-badge--low">Only {product.stock_quantity} left</span>
          ) : null}
          {product.availability === "out_of_stock" ? (
            <span className="product-badge product-badge--out">Restocking</span>
          ) : null}
        </div>

        <div className="product-card__hover">
          <button type="button" onClick={() => onOpen(product.sku)}>
            <Eye size={15} />
            Quick view
          </button>
        </div>
      </div>

      <div className="product-card__body">
        <p className="product-card__brand">{product.brand}</p>
        <button
          type="button"
          className="product-card__title"
          onClick={() => onOpen(product.sku)}
        >
          {product.name}
        </button>
        <p className="product-card__pack">
          {product.pack_size}
          <span aria-hidden="true">·</span>
          {product.category}
        </p>

        <div className="product-card__price-row">
          <div className="product-card__price">
            <strong>{priceLabel(product)}</strong>
            <span>{product.price_unit}</span>
          </div>
          <span className={cx("stock-pill", `stock-pill--${stock.tone}`)}>
            <span className={cx("stock-dot", `stock-dot--${stock.tone}`)} />
            {stock.label}
          </span>
        </div>

        <div className="product-card__footer">
          <span className="product-card__stock-detail">{stock.detail}</span>
          <button
            type="button"
            className={cx("add-button", quantity > 0 && "is-added")}
            onClick={() => onAdd(product)}
            disabled={!addable}
            aria-label={addable ? `Add ${product.name} to basket` : `${product.name} is out of stock`}
          >
            {quantity > 0 ? <span>{quantity}</span> : <span>Add</span>}
            <Plus size={15} strokeWidth={2.6} />
          </button>
        </div>

        {quantity > 0 ? (
          <span className="product-card__in-basket">
            <span />
            {quantity} in your basket
          </span>
        ) : null}
      </div>
    </article>
  );
}

export function ProductSkeleton() {
  return (
    <div className="product-card product-card--skeleton" aria-hidden="true">
      <div className="skeleton product-card__skeleton-media" />
      <div className="product-card__body">
        <span className="skeleton skeleton--line-xs" />
        <span className="skeleton skeleton--line" />
        <span className="skeleton skeleton--line-sm" />
        <span className="skeleton skeleton--line-xs" />
      </div>
    </div>
  );
}

export function ProductGridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <div className="product-grid" aria-label="Loading products" aria-busy="true">
      {Array.from({ length: count }).map((_, index) => (
        <ProductSkeleton key={index} />
      ))}
    </div>
  );
}
