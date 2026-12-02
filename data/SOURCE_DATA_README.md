# Thelawala Grocery Search — Synthetic Development Data

IMPORTANT: These files are synthetic sample data created for development and testing.
They were NOT supplied by Two Theta and do NOT represent Thelawala's real catalogue,
inventory, prices, customers, or search history.

Files:
- catalog.csv: 1,100 synthetic product records across 11 grocery categories.
- inventory.csv: 1,070 synthetic inventory records; 30 catalogue products have no inventory row.
- search_log.jsonl: 1,000 synthetic search interaction events.

Schemas:
catalog.csv:
product_id, product_name, brand, category, pack_size, price, price_unit,
description, aliases, is_private_label, status

inventory.csv:
product_id, stock_quantity, availability, restock_date, last_updated

search_log.jsonl:
event_id, query, timestamp, result_skus, clicked_sku, purchased_sku, event_type

Important implementation notes:
- Prices are synthetic INR amounts. Do not assume these match supplier price units in the real assignment.
- Search logs are simulated interactions, not evidence of real customer behaviour.
- Missing inventory rows should be handled explicitly by the application.
- Discontinued products are marked in catalog.csv.
- Validate and map the actual schema if Two Theta later provides real files.
