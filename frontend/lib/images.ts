import type { ProductCard } from "./types";

const images: Record<string, string[]> = {
  milk: ["milk-1", "milk-2", "milk-3"],
  bread: ["bread-1", "bread-2"],
  rice: ["rice-1", "rice-2"],
  spices: ["spices-1", "spices-2"],
  oil: ["oil-1", "oil-2"],
  honey: ["honey"],
  ghee: ["ghee"],
  vegetables: ["vegetables-1", "vegetables-2"],
  fruits: ["fruits-1", "fruits-2"],
  snacks: ["snacks-1", "snacks-2"],
  biscuits: ["biscuits"],
  cleaning: ["cleaning-1", "cleaning-2"],
  care: ["care-1", "care-2"],
  soap: ["soap"],
  eggs: ["eggs-1", "eggs-2", "eggs-3"],
  paneer: ["paneer"],
  butter: ["butter"],
  coffee: ["coffee"],
  tea: ["tea"],
  juice: ["juice-1", "juice-2"],
  chips: ["chips"],
  pasta: ["pasta"],
  noodles: ["noodles"],
  samosa: ["samosa"],
  indian: ["indian-food"],
  flour: ["flour-1", "flour-2"],
  lentils: ["lentils"],
  dal: ["dal"],
};

const categoryGroups: Record<string, string> = {
  "Atta & Flour": "flour",
  Beverages: "juice",
  "Dairy & Eggs": "milk",
  "Fruits & Vegetables": "vegetables",
  "Household Cleaning": "cleaning",
  "Oils & Ghee": "oil",
  "Packaged Foods": "pasta",
  "Personal Care": "care",
  "Rice & Dal": "rice",
  "Snacks & Biscuits": "biscuits",
  "Spices & Masala": "spices",
};

const rules: Array<[RegExp, string]> = [
  [/paneer|cottage cheese/i, "paneer"],
  [/butter|makhan/i, "butter"],
  [/ghee/i, "ghee"],
  [/curd|yogurt|dahi/i, "milk"],
  [/\begg(s)?\b|\banda\b/i, "eggs"],
  [/sunflower|mustard|olive|coconut oil|rice bran|edible oil|\boil\b/i, "oil"],
  [/atta|flour|maida|sooji|semolina|besan/i, "flour"],
  [/basmati|sona masoori|kolam|rice|poha|puffed/i, "rice"],
  [/toor|urad|moong|chana|rajma|lentil|dal|gram/i, "dal"],
  [/masala|spice|turmeric|chilli|chili|cumin|coriander|garam|pepper|cardamom|clove/i, "spices"],
  [/coffee/i, "coffee"],
  [/tea|chai/i, "tea"],
  [/juice|drink|beverage|cola|soda|water|lassi|buttermilk/i, "juice"],
  [/biscuit|cookie|cracker|rusk/i, "biscuits"],
  [/chips|crisp|namkeen|mixture|bhujia|snack/i, "chips"],
  [/pasta|macaroni|penne|fusilli/i, "pasta"],
  [/noodle|vermicelli|sewai/i, "noodles"],
  [/samosa|pakora|frozen snack/i, "samosa"],
  [/detergent|dishwash|clean|phenyl|bleach|surf|harpic|lizol|scourer/i, "cleaning"],
  [/soap|handwash|sanitizer/i, "soap"],
  [/shampoo|conditioner|face|cream|lotion|toothpaste|brush|razor|hair|body wash|skin|care/i, "care"],
  [/honey|jam|spread/i, "honey"],
  [/bread|bun|pav|bakery/i, "bread"],
  [/apple|banana|mango|orange|grape|pomegranate|papaya|guava|fruit/i, "fruits"],
  [/tomato|onion|potato|spinach|carrot|cabbage|cauliflower|peas|beans|ginger|garlic|lemon|vegetable/i, "vegetables"],
  [/milk|dairy|doodh|paalu/i, "milk"],
  [/sugar|jaggery|salt|oats|cereal|soup|instant|ready|ketchup|sauce|indian/i, "indian"],
];

function hashSku(sku: string): number {
  let hash = 0;
  for (let index = 0; index < sku.length; index += 1) {
    hash = (hash * 31 + sku.charCodeAt(index)) >>> 0;
  }
  return hash;
}

function pathForGroup(group: string, sku: string): string {
  const list = images[group] || images.milk;
  return `/images/catalog/${list[hashSku(sku) % list.length]}.jpg`;
}

export function productImage(product: Pick<ProductCard, "sku" | "name" | "brand" | "category">): string {
  // Category names are broad ("Dairy & Eggs") and should not force an image
  // group. Match the product/brand first, then fall back to the category.
  const haystack = `${product.name} ${product.brand}`;
  for (const [pattern, group] of rules) {
    if (pattern.test(haystack)) {
      return pathForGroup(group, product.sku);
    }
  }
  return pathForGroup(categoryGroups[product.category] || "milk", product.sku);
}

export function categoryImage(category: string): string {
  const group = categoryGroups[category] || "vegetables";
  return `/images/catalog/${images[group][0]}.jpg`;
}

export const heroImage = "/images/catalog/hero-market.jpg";
export const heroProduceImage = "/images/catalog/hero-produce.jpg";
export const privateLabelImage = "/images/catalog/ghee.jpg";
