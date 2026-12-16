# InsightDI Synthetic Dataset Schema Documentation

This document describes the frozen relational schema for the 8 core tables of the InsightDI synthetic dataset.

---

## 1. `customers` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `customer_id` | String | Unique customer identifier (e.g. `CUST00001`) | Sequential formatted ID | SME customer record | Primary Key, Non-null, Unique |
| `age_group` | String | Customer demographic age bucket | Categorical distribution | Target customer demographic | One of: `18-24`, `25-34`, `35-44`, `45-54`, `55+` |
| `gender` | String | Customer gender | Categorical distribution | Demographic segmentation | One of: `Male`, `Female`, `Other / Prefer not to say` |
| `city` | String | Indian city name | Tier-weighted location sampling | Delivery geographic location | Valid Indian city |
| `state` | String | Indian state name | Correlated with city | Geographic state grouping | Valid Indian state |
| `customer_segment` | String | Synthetic customer behavioral tier | Configurable multinomial distribution | Purchasing behavior & sensitivity | One of: `Budget / Price Sensitive`, `Regular`, `Loyal`, `Occasional`, `High Value` |
| `loyalty_status` | String | SME loyalty membership tier | Segment-conditional categorical sampling | Customer retention status | One of: `Bronze`, `Silver`, `Gold`, `Platinum` |
| `preferred_payment_method` | String | Default payment instrument | Location-conditional categorical sampling | Payment checkout preference | One of: `UPI`, `Card`, `Cash on Delivery`, `Net Banking`, `Wallet` |
| `registration_date` | String | ISO 8601 registration date (`YYYY-MM-DD`) | Historical date sampling | Account creation date | Must be $\le$ first `order_date` |

---

## 2. `products` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `product_id` | String | Unique product identifier (e.g. `PROD0001`) | Sequential formatted ID | Catalog SKU | Primary Key, Non-null, Unique |
| `product_name` | String | Human-readable product name | Brand + Category item pool | Catalog title | Non-null |
| `category` | String | Plausible e-commerce category | Stratified sampling | Product department | One of 8 verified SME categories |
| `brand` | String | Synthetic brand name | Category brand pool sampling | Brand identity | Non-null |
| `cost_price` | Float | Unit acquisition / manufacturing cost (INR) | Log-uniform category sampling | Current SME cost basis | $> 0.00$ |
| `selling_price` | Float | Base catalog listing price (INR) | Category markup applied to cost | Baseline retail price | $\ge \text{cost\_price} > 0.00$ |
| `current_stock` | Integer | End-of-period closing inventory | Updated from inventory flow | On-hand warehouse stock | $\ge 0$ |
| `reorder_level` | Integer | Stock threshold triggering replenishment | Category reorder range | Inventory threshold | $\ge 0$ |
| `rating` | Float | Customer satisfaction rating (1.0 - 5.0) | Truncated normal ($4.1 \pm 0.45$) | Social proof rating | $1.0 \le \text{rating} \le 5.0$ |

---

## 3. `orders` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `order_id` | String | Unique order identifier (e.g. `ORD0000001`) | Sequential formatted ID | Customer transaction | Primary Key, Non-null, Unique |
| `customer_id` | String | Foreign key to `customers.customer_id` | Propensity-weighted customer selection | Purchasing customer | Foreign Key, Non-null, Valid customer |
| `order_date` | String | ISO 8601 order date (`YYYY-MM-DD`) | Central Demand Engine arrival rate | Transaction date | Must be $\ge$ customer `registration_date` |
| `order_status` | String | Fulfillment status | Categorical distribution | Lifecycle status | One of: `Delivered`, `Returned`, `Cancelled`, `Pending` |
| `channel` | String | Purchase channel | Configurable distribution | Channel attribution | One of: `Direct Website`, `Mobile App`, `Social Commerce` |
| `payment_method` | String | Instrument used for transaction | Preferred payment with variation | Payment settlement | One of: `UPI`, `Card`, `Cash on Delivery`, `Net Banking`, `Wallet` |
| `promotion_id` | String | Foreign key to `promotions.promotion_id` | Active promotional attribution | Applied discount campaign | Nullable Foreign Key; active on `order_date` |
| `total_amount` | Float | Reconciled order total (INR) | $\sum (\text{final\_price} \times \text{quantity})$ | Final customer invoice | Reconciles to order_items within 0.05 INR |
| `refund_amount` | Float | Amount refunded to customer (INR) | Configured refund rate if `Returned` else 0.0 | Customer refund amount | $> 0.0$ if Returned; strictly $0.0$ if not Returned |
| `return_date` | String | ISO 8601 date of return (`YYYY-MM-DD`) | Order date + return window (2-14 days) | Date item was returned | Non-null and $\ge \text{order\_date}$ if Returned; null otherwise |

---

## 4. `order_items` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `order_item_id` | String | Unique item line identifier | Sequential formatted ID | Line item detail | Primary Key, Non-null, Unique |
| `order_id` | String | Foreign key to `orders.order_id` | Relational order association | Parent transaction | Foreign Key, Non-null |
| `product_id` | String | Foreign key to `products.product_id` | Demand-weighted product selection | Purchased product | Foreign Key, Non-null |
| `quantity` | Integer | Number of units purchased | Truncated basket distribution | Unit count | $> 0$ (typically $1 - 3$) |
| `unit_price` | Float | Base product price at purchase (INR) | Looked up from `products.selling_price` | Pre-discount price | $> 0.00$ |
| `cost_price` | Float | Historical unit cost price at purchase (INR)| Looked up from `products.cost_price` | Historical item cost | $> 0.00$ |
| `discount_pct` | Float | Applied item discount percentage | Promotion discount or routine deal | Promotional reduction | $0.0 \le \text{discount\_pct} \le 70.0$ |
| `final_price` | Float | Effective net price per unit (INR) | $\text{unit\_price} \times (1 - \text{discount\_pct}/100)$ | Effective unit price | Equal to formula within 0.02 INR |

> [!NOTE]
> Downstream profitability metrics are **not stored as raw columns** in accordance with normalization standards. They are computed dynamically by the InsightDI analytics/AI layer:
> - $\text{Revenue} = \text{final\_price} \times \text{quantity}$
> - $\text{Cost} = \text{cost\_price} \times \text{quantity}$
> - $\text{Gross Profit} = \text{Revenue} - \text{Cost}$
> - $\text{Profit Margin} = \frac{\text{Gross Profit}}{\text{Revenue}}$

---

## 5. `inventory` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `inventory_id` | String | Unique inventory snapshot identifier | Sequential formatted ID | Daily inventory state | Primary Key, Non-null, Unique |
| `product_id` | String | Foreign key to `products.product_id` | Product catalog linkage | Warehouse SKU | Foreign Key, Non-null |
| `date` | String | ISO 8601 date (`YYYY-MM-DD`) | Daily time series progression | Balance date | Within dataset date range |
| `opening_stock` | Integer | Beginning inventory on hand | Prior day's `closing_stock` | Starting daily stock | $\ge 0$ |
| `units_sold` | Integer | Units fulfilled on this date | Reconciled with `order_items.quantity` | Outgoing daily demand | $\ge 0$, $\le \text{opening\_stock}$ |
| `restocked_units` | Integer | Stock replenished from suppliers | Triggered when stock $\le$ reorder level | Incoming replenishment | $\ge 0$ |
| `closing_stock` | Integer | End-of-day stock balance | $\text{opening} + \text{restocked} - \text{units\_sold}$ | Ending stock balance | Reconciles strictly; $\ge 0$ |
| `stockout_flag` | Integer | Stockout indicator (1 or 0) | $1 \iff \text{closing\_stock} == 0$ | Stockout event flag | $0$ or $1$ |

---

## 6. `promotions` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `promotion_id` | String | Unique promotion identifier (e.g. `PROM001`) | Sequential formatted ID | Marketing promotion | Primary Key, Non-null, Unique |
| `promotion_name` | String | Promotional campaign title | Verified festival calendar mapping | Campaign title | Non-null |
| `start_date` | String | ISO 8601 campaign start date | Verified Indian festival calendar 2024 | Promotional window start | $\le \text{end\_date}$ |
| `end_date` | String | ISO 8601 campaign end date | Verified Indian festival calendar 2024 | Promotional window end | $\ge \text{start\_date}$ |
| `discount_pct` | Float | Base discount offered by campaign | Verified range with slight variance | Promotional incentive | $5.0 \le \text{discount\_pct} \le 70.0$ |
| `promotion_type` | String | Category of promotional campaign | Festival calendar mapping | Strategic intent | E.g. `National Event`, `Major Festival` |
| `festival` | String | Normalized festival / event key | Calendar mapping | Festival tag | E.g. `diwali`, `republic_day` |

---

## 7. `marketing` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `marketing_id` | String | Unique marketing log identifier | Sequential formatted ID | Ad campaign daily log | Primary Key, Non-null, Unique |
| `date` | String | ISO 8601 marketing spend date | Daily time series progression | Ad expenditure date | Non-null |
| `channel` | String | Digital acquisition channel | Configurable channels list | Ad channel | One of: `Search`, `Social Media`, `Email`, `Display`, `Affiliate` |
| `spend` | Float | Ad budget spent on date (INR) | Baseline spend $\times$ festival/weekend lift | Media spend | $> 0.00$ |
| `impressions` | Integer | Ad impressions served | $(\text{spend} / \text{cpm}) \times 1000$ with noise | Ad visibility | $\ge 0$ |
| `clicks` | Integer | Ad clicks generated | $\text{impressions} \times \text{CTR}$ | Ad engagement | $\ge 0$, $\le \text{impressions}$ |
| `conversions` | Integer | Attributed ad conversions | $\text{clicks} \times \text{CR}$ | Synthetic attribution signal | $\ge 0$, $\le \text{clicks}$ |

---

## 8. `competitors` Table

| Column Name | Data Type | Description | Generation Method | Business Meaning | Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `competitor_id` | String | Unique competitor observation ID | Sequential formatted ID | Market intelligence log | Primary Key, Non-null, Unique |
| `date` | String | ISO 8601 observation date | Sampled periodically + festival windows | Observation timestamp | Non-null |
| `product_id` | String | Foreign key to `products.product_id` | Matched competitor product SKU | Monitored SKU | Foreign Key, Non-null |
| `competitor_name` | String | Synthetic competitor seller name | Synthetic competitor name pool | Marketplace competitor | Non-null |
| `competitor_price` | Float | Observed competitor gross price (INR) | Our price $\times$ relative ratio range | Competitor listing price | $> 0.00$ |
| `competitor_discount` | Float | Competitor advertised discount % | Promotional boost during festivals | Competitor discount | $\ge 0.0$ |
| `competitor_rating` | Float | Competitor marketplace rating | Market baseline normal distribution | Competitor rating | $1.0 \le \text{rating} \le 5.0$ |
| `availability` | String | Stock status on competitor portal | Stochastic availability ($92\%$ in stock) | Competitor stock status | `In Stock` or `Out of Stock` |
