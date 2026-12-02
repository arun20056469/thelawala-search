"use client";

import Image from "next/image";
import {
  ArrowRight,
  LockKeyhole,
  Minus,
  Plus,
  ShoppingBag,
  Trash2,
  Truck,
  X,
} from "lucide-react";
import { availabilityMeta, cx, formatMoney, priceLabel } from "@/lib/format";
import { productImage } from "@/lib/images";
import type { CartLine } from "@/lib/types";

interface CartDrawerProps {
  open: boolean;
  lines: CartLine[];
  subtotal: number;
  onClose: () => void;
  onQuantity: (sku: string, quantity: number) => void;
  onRemove: (sku: string) => void;
  onCheckout: () => void;
  onShop: () => void;
}

const FREE_DELIVERY = 499;

export default function CartDrawer({
  open,
  lines,
  subtotal,
  onClose,
  onQuantity,
  onRemove,
  onCheckout,
  onShop,
}: CartDrawerProps) {
  const itemCount = lines.reduce((total, line) => total + line.quantity, 0);
  const delivery = subtotal >= FREE_DELIVERY || subtotal === 0 ? 0 : 49;
  const total = subtotal + delivery;
  const remaining = Math.max(0, FREE_DELIVERY - subtotal);
  const progress = Math.min(100, (subtotal / FREE_DELIVERY) * 100);

  return (
    <>
      <button
        type="button"
        className={cx("drawer-overlay", open && "is-open")}
        onClick={onClose}
        aria-label="Close basket"
        tabIndex={open ? 0 : -1}
      />

      <aside
        className={cx("cart-drawer", open && "is-open")}
        role="dialog"
        aria-modal="true"
        aria-label="Your basket"
        aria-hidden={!open}
      >
        <div className="cart-drawer__head">
          <div>
            <span className="eyebrow">YOUR BASKET</span>
            <h2>
              {itemCount ? `${itemCount} item${itemCount === 1 ? "" : "s"}` : "Basket"}
            </h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close basket">
            <X size={20} />
          </button>
        </div>

        {lines.length === 0 ? (
          <div className="cart-empty">
            <span className="cart-empty__icon">
              <ShoppingBag size={30} />
            </span>
            <h3>Your basket is empty</h3>
            <p>Build a basket from the aisles, or start with one of the smart picks on the home page.</p>
            <button
              type="button"
              className="button button--primary"
              onClick={() => {
                onShop();
                onClose();
              }}
            >
              Start shopping
              <ArrowRight size={16} />
            </button>
            <small>This cart is browser-local. No account or checkout is connected.</small>
          </div>
        ) : (
          <>
            <div className="cart-delivery">
              <div className="cart-delivery__row">
                <span>
                  <Truck size={15} />
                  {remaining > 0 ? `${formatMoney(remaining)} away from free delivery` : "Free delivery unlocked"}
                </span>
                <strong>{subtotal >= FREE_DELIVERY ? "₹0" : "₹49"}</strong>
              </div>
              <div className="cart-delivery__track" aria-hidden="true">
                <span style={{ width: `${progress}%` }} />
              </div>
            </div>

            <div className="cart-lines">
              {lines.map((line) => {
                const product = line.product;
                const stock = availabilityMeta(product);
                return (
                  <article className="cart-line" key={product.sku}>
                    <div className="cart-line__image">
                      <Image
                        src={productImage(product)}
                        alt=""
                        fill
                        sizes="78px"
                        className="cart-line__img"
                      />
                    </div>
                    <div className="cart-line__body">
                      <span className="cart-line__brand">{product.brand}</span>
                      <strong>{product.name}</strong>
                      <small>
                        {product.pack_size}
                        <span aria-hidden="true">·</span>
                        {stock.label}
                      </small>
                      {product.availability === "unknown" ? (
                        <span className="cart-line__note">Stock will be checked before checkout.</span>
                      ) : null}
                      <div className="cart-line__bottom">
                        <div className="cart-line__stepper" aria-label={`Quantity for ${product.name}`}>
                          <button
                            type="button"
                            onClick={() => onQuantity(product.sku, line.quantity - 1)}
                            aria-label={`Decrease ${product.name} quantity`}
                          >
                            <Minus size={13} />
                          </button>
                          <span>{line.quantity}</span>
                          <button
                            type="button"
                            onClick={() => onQuantity(product.sku, line.quantity + 1)}
                            aria-label={`Increase ${product.name} quantity`}
                          >
                            <Plus size={13} />
                          </button>
                        </div>
                        <strong>{formatMoney(product.price * line.quantity)}</strong>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="cart-line__remove"
                      onClick={() => onRemove(product.sku)}
                      aria-label={`Remove ${product.name} from basket`}
                    >
                      <Trash2 size={15} />
                    </button>
                  </article>
                );
              })}
            </div>

            <div className="cart-summary">
              <div>
                <span>Subtotal</span>
                <strong>{formatMoney(subtotal)}</strong>
              </div>
              <div>
                <span>Delivery</span>
                <strong>{delivery === 0 ? "Free" : formatMoney(delivery)}</strong>
              </div>
              <div className="cart-summary__total">
                <span>Total</span>
                <strong>{formatMoney(total)}</strong>
              </div>
              <button type="button" className="button button--primary cart-checkout" onClick={onCheckout}>
                <LockKeyhole size={16} />
                Checkout demo
              </button>
              <p className="cart-summary__note">
                Synthetic basket only. No payment, order or delivery is created.
              </p>
            </div>
          </>
        )}
      </aside>
    </>
  );
}
