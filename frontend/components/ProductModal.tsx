"use client";

import Image from "next/image";
import {
  ArrowRight,
  Check,
  Clock3,
  Minus,
  PackageCheck,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  availabilityMeta,
  canAdd,
  cx,
  dateLabel,
  formatMoney,
  priceLabel,
} from "@/lib/format";
import { productImage } from "@/lib/images";
import type { CartLine, ProductCard } from "@/lib/types";

interface ProductModalProps {
  open: boolean;
  loading: boolean;
  product: ProductCard | null;
  quantityInCart: number;
  related: ProductCard[];
  cart: Record<string, CartLine>;
  onClose: () => void;
  onAdd: (product: ProductCard, quantity: number) => void;
  onBuyNow: (product: ProductCard, quantity: number) => void;
  onOpenProduct: (sku: string) => void;
}

export default function ProductModal({
  open,
  loading,
  product,
  quantityInCart,
  related,
  cart,
  onClose,
  onAdd,
  onBuyNow,
  onOpenProduct,
}: ProductModalProps) {
  const [quantity, setQuantity] = useState(1);

  useEffect(() => {
    if (open) setQuantity(1);
  }, [open, product?.sku]);

  if (!open) return null;

  const stock = product ? availabilityMeta(product) : null;
  const addable = product ? canAdd(product) : false;
  const reasons = product?.reasons?.filter(Boolean).slice(0, 4) || [];

  return (
    <div className="modal-layer" role="presentation">
      <button
        type="button"
        className="modal-backdrop"
        onClick={onClose}
        aria-label="Close product details"
      />
      <section
        className="product-modal"
        role="dialog"
        aria-modal="true"
        aria-label={product ? product.name : "Product details"}
      >
        <button type="button" className="product-modal__close" onClick={onClose} aria-label="Close">
          <X size={20} />
        </button>

        {loading || !product ? (
          <div className="product-modal__loading">
            <span className="skeleton product-modal__loading-image" />
            <div>
              <span className="skeleton skeleton--line-xs" />
              <span className="skeleton skeleton--line-lg" />
              <span className="skeleton skeleton--line" />
              <span className="skeleton skeleton--line-sm" />
              <span className="skeleton skeleton--line-lg" />
            </div>
          </div>
        ) : (
          <div className="product-modal__grid">
            <div className="product-modal__visual">
              <div className="product-modal__image">
                <Image
                  src={productImage(product)}
                  alt={product.name}
                  fill
                  sizes="(max-width: 900px) 90vw, 460px"
                  className="product-modal__img"
                  priority
                />
              </div>
              <div className="product-modal__badges">
                {product.is_private_label ? (
                  <span className="product-badge product-badge--select">Thelawala Select</span>
                ) : null}
                {product.availability === "out_of_stock" ? (
                  <span className="product-badge product-badge--out">Restocking</span>
                ) : null}
                {product.availability === "unknown" ? (
                  <span className="product-badge product-badge--unknown">Stock check needed</span>
                ) : null}
              </div>
              <div className="product-modal__visual-foot">
                <span>
                  <PackageCheck size={15} />
                  {product.pack_size}
                </span>
                <span>
                  <ShieldCheck size={15} />
                  0 hard-filter violations
                </span>
              </div>
            </div>

            <div className="product-modal__details">
              <div className="product-modal__eyebrow">
                <span>{product.brand}</span>
                <span aria-hidden="true">·</span>
                <span>{product.category}</span>
              </div>
              <h2>{product.name}</h2>
              <p className="product-modal__pack">
                {product.pack_size_display || product.pack_size} · {product.price_unit}
              </p>

              <div className="product-modal__price-row">
                <div className="product-modal__price">
                  <strong>{priceLabel(product)}</strong>
                  <span>{product.price_unit}</span>
                </div>
                <span className={cx("stock-pill", `stock-pill--${stock?.tone}`)}>
                  <span className={cx("stock-dot", `stock-dot--${stock?.tone}`)} />
                  {stock?.label}
                </span>
              </div>

              <p className="product-modal__description">
                {product.description || "No catalogue description is available for this synthetic product."}
              </p>

              <div className="product-modal__facts">
                <div>
                  <Clock3 size={16} />
                  <span>
                    <strong>{stock?.detail}</strong>
                    <small>Inventory signal</small>
                  </span>
                </div>
                <div>
                  <RefreshCw size={16} />
                  <span>
                    <strong>
                      {product.restock_date
                        ? dateLabel(product.restock_date)
                        : product.last_updated
                          ? dateLabel(product.last_updated)
                          : "Not reported"}
                    </strong>
                    <small>{product.restock_date ? "Restock date" : "Last inventory update"}</small>
                  </span>
                </div>
                <div>
                  <ShieldCheck size={16} />
                  <span>
                    <strong>{product.is_private_label ? "Private label" : "Branded product"}</strong>
                    <small>Synthetic catalogue record</small>
                  </span>
                </div>
              </div>

              {reasons.length > 0 ? (
                <div className="product-modal__reasons">
                  <span>
                    <Sparkles size={14} />
                    Why it surfaced
                  </span>
                  <div>
                    {reasons.map((reason) => (
                      <span key={reason} className="reason-chip">
                        {reason.replace(/_/g, " ")}
                      </span>
                    ))}
                  </div>
                  <small>Rule and retrieval explanations are shown for spot-checking.</small>
                </div>
              ) : null}

              <div className="product-modal__buy">
                <div className="quantity-stepper" aria-label="Choose quantity">
                  <button
                    type="button"
                    onClick={() => setQuantity((current) => Math.max(1, current - 1))}
                    aria-label="Decrease quantity"
                  >
                    <Minus size={15} />
                  </button>
                  <span>{quantity}</span>
                  <button
                    type="button"
                    onClick={() => setQuantity((current) => Math.min(20, current + 1))}
                    aria-label="Increase quantity"
                  >
                    <Plus size={15} />
                  </button>
                </div>
                <button
                  type="button"
                  className="button button--primary product-modal__add"
                  disabled={!addable}
                  onClick={() => onAdd(product, quantity)}
                >
                  {addable ? (
                    <>
                      <Plus size={17} />
                      Add {quantity > 1 ? `${quantity} ` : ""}to basket
                    </>
                  ) : (
                    "Out of stock"
                  )}
                </button>
              </div>

              <button
                type="button"
                className="button button--ghost product-modal__buy-now"
                disabled={!addable}
                onClick={() => onBuyNow(product, quantity)}
              >
                Buy now in demo
                <ArrowRight size={16} />
              </button>

              {quantityInCart > 0 ? (
                <p className="product-modal__in-cart">
                  <Check size={14} />
                  {quantityInCart} already in your basket
                </p>
              ) : null}

              <p className="product-modal__note">
                Synthetic product. Prices, stock and delivery promises are illustrative; no real
                order or payment is created. SKU {product.sku}.
              </p>
            </div>
          </div>
        )}

        {product && related.length > 0 ? (
          <div className="product-modal__related">
            <div className="product-modal__related-head">
              <div>
                <span className="eyebrow">KEEP SHOPPING</span>
                <h3>More from {product.category}</h3>
              </div>
            </div>
            <div className="related-row">
              {related.slice(0, 4).map((item) => (
                <button
                  key={item.sku}
                  type="button"
                  className="related-card"
                  onClick={() => onOpenProduct(item.sku)}
                >
                  <span className="related-card__image">
                    <Image
                      src={productImage(item)}
                      alt=""
                      fill
                      sizes="64px"
                      className="related-card__img"
                    />
                  </span>
                  <span className="related-card__copy">
                    <strong>{item.name}</strong>
                    <small>{item.pack_size}</small>
                  </span>
                  <span className="related-card__price">{formatMoney(item.price)}</span>
                  {cart[item.sku]?.quantity ? (
                    <span className="related-card__qty">{cart[item.sku].quantity}</span>
                  ) : null}
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </section>
    </div>
  );
}
