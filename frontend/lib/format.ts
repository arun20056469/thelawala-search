import type { Availability, ProductCard } from "./types";

export function cx(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function formatMoney(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: value % 1 === 0 ? 0 : 2,
  }).format(value);
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat("en-IN").format(value);
}

export function formatCompact(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

export function priceLabel(product: Pick<ProductCard, "price" | "price_display">): string {
  return product.price_display || formatMoney(product.price);
}

export function availabilityMeta(product: Pick<ProductCard, "availability" | "stale" | "stock_quantity" | "restock_date">): {
  label: string;
  tone: "good" | "warn" | "bad" | "muted";
  detail: string;
} {
  if (product.availability === "in_stock") {
    const low = product.stock_quantity !== null && product.stock_quantity <= 5;
    return {
      label: low ? "Low stock" : "In stock",
      tone: low ? "warn" : "good",
      detail: low ? `Only ${product.stock_quantity} left` : "Ready to pack",
    };
  }
  if (product.availability === "out_of_stock") {
    return {
      label: "Out of stock",
      tone: "bad",
      detail: product.restock_date ? `Restocks ${product.restock_date}` : "Restock date unavailable",
    };
  }
  return {
    label: "Stock unconfirmed",
    tone: "muted",
    detail: product.stale ? "Inventory may be stale" : "No current inventory row",
  };
}

export function availabilityLabel(value: Availability): string {
  if (value === "in_stock") return "In stock";
  if (value === "out_of_stock") return "Out of stock";
  return "Stock unconfirmed";
}

export function canAdd(product: Pick<ProductCard, "availability">): boolean {
  return product.availability !== "out_of_stock";
}

export function shortPack(pack: string): string {
  return pack.replace(/\s+/g, " ").trim();
}

export function dateLabel(value: string | null | undefined): string {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
  }).format(parsed);
}

export function safeText(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

export function debounceDelay(length: number): number {
  if (length <= 2) return 120;
  if (length <= 5) return 170;
  return 230;
}
