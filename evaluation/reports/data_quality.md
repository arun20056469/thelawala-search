# Synthetic data-quality report

> **Synthetic data only.** This report describes generated files in `data/raw/`.

## Source counts

| Item | Value |
|---|---:|
| Catalogue rows | 1100 |
| Inventory rows | 1070 |
| Inventory rows joined | 1070 |
| Products without inventory | 30 |
| Discontinued products | 20 |
| Active products | 1080 |
| Private-label products | 200 |
| Stale inventory rows | 0 |
| Brands | 42 |
| Categories | 11 |
| Search events | 1000 |
| Unique search queries | 25 |
| Price range | ₹5-₹2035 |

## Availability

| Status | Products |
|---|---:|
| in_stock | 856 |
| out_of_stock | 195 |
| unknown | 49 |

## Pack formats

| Unit | Products |
|---|---:|
| g | 754 |
| ml | 302 |
| pcs | 44 |

## Most frequent synthetic search events

| Query | Events |
|---|---:|
| tomato | 55 |
| godavari milk | 52 |
| rice | 51 |
| kandi pappu | 48 |
| doodh under 60 | 48 |
| shampoo | 46 |
| washing powder | 46 |
| groundnut oil | 45 |
| tea 500g | 42 |
| panner | 41 |

## Products without inventory rows

These SKUs are kept in the catalogue but reported as `unknown` availability.

SKU0004, SKU0052, SKU0112, SKU0184, SKU0201, SKU0218, SKU0243, SKU0272, SKU0273, SKU0287, SKU0351, SKU0388, SKU0391, SKU0426, SKU0444, SKU0466, SKU0583, SKU0652, SKU0653, SKU0677, SKU0701, SKU0755, SKU0875, SKU0877, SKU0886, SKU0893, SKU0925, SKU0976, SKU0985, SKU1035

## Known synthetic-data quirks

- No egg products exist, despite `Dairy & Eggs` being a category.
- All ghee products are filed under `Dairy & Eggs`, not `Oils & Ghee`.
- Peanut butter is filed under `Packaged Foods`.
- Fortune has no groundnut oil; Saffola has no sunflower oil.
- Search-log vocabulary is thin: 1,000 events contain only 25 unique queries.
- Some price ranges overlap heavily across brands and pack sizes.
- Content filters are hard; brand and pack-size preferences are soft boosts.

## Integrity checks

- Duplicate SKUs: none
- Invalid pack sizes: 0
- Invalid catalogue rows: 0
- Invalid search events: 0
