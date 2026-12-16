# InsightDI Synthetic Dataset Validation Report (v1.0.0)

**Dataset Name:** InsightDI Synthetic Indian E-Commerce SME Dataset  
**Version:** `v1.0.0`  
**Evaluation Date:** 2026-09-13  
**Scale Evaluated:** 5,000 Customers | 500 Products | 100,000 Orders | 159,770 Order Items | 183,000 Inventory Records | 124,500 Competitor Observations  

---

## 1. Overall Validation Gate Status

| Gate | Level | Mandatory / Advisory | Compliance Target | Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Level 1** | Schema, Column Integrity, Non-Null & PK Uniqueness | **Hard Gate** | 100% Pass | 0 Missing / 0 Duplicates | **PASSED** |
| **Level 2** | Referential Integrity (6 Foreign Key Relationships) | **Hard Gate** | 100% Pass (0 orphans) | 754,190 / 754,190 valid | **PASSED** |
| **Level 3** | Business Rules & Invariants (BR-01 through BR-12) | **Hard Gate** | 100% Pass (0 violations) | 0 violations across all rules | **PASSED** |
| **Level 4** | Seasonality Festival Lift Multiplier | Advisory | Metric $\ge 1.15\times$ | **$1.662\times$** Lift | **PASSED** |
| **Level 5** | Marketing Funnel Monotonicity | Advisory | Correlation $> 0.70$ | **$0.817$** Correlation | **PASSED** |
| **Level 6** | Customer Segment Spending Disparity | Advisory | High Value $>$ Budget | High Value $1.54\times$ Budget | **PASSED** |
| **Level 7** | Product Rating Distribution Test | Advisory | KS Test Metric | $p$-value $= 0.9018$ | **PASSED** |

---

## 2. Table-by-Table Structural & Schema Audit

| Table | Total Rows | Expected Columns | Actual Columns | Primary Key | PK Duplicates | Disallowed Nulls | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `customers` | 5,000 | 9 | 9 | `customer_id` | 0 | 0 | **PASS** |
| `products` | 500 | 9 | 9 | `product_id` | 0 | 0 | **PASS** |
| `orders` | 100,000 | 10 | 10 | `order_id` | 0 | 0 | **PASS** |
| `order_items` | 159,770 | 8 | 8 | `order_item_id` | 0 | 0 | **PASS** |
| `inventory` | 183,000 | 8 | 8 | `inventory_id` | 0 | 0 | **PASS** |
| `promotions` | 9 | 7 | 7 | `promotion_id` | 0 | 0 | **PASS** |
| `marketing` | 1,830 | 7 | 7 | `marketing_id` | 0 | 0 | **PASS** |
| `competitors` | 124,500 | 8 | 8 | `competitor_id` | 0 | 0 | **PASS** |

*Note: In `orders.csv`, `promotion_id` is nullable (when no discount campaign applies) and `return_date` is nullable (strictly null when `order_status != 'Returned'`). All other columns across all tables have zero nulls.*

---

## 3. Referential Integrity Audit (Zero Orphan Foreign Keys)

Every relationship was verified against the primary key index:

1. **`orders.customer_id -> customers.customer_id`**: 100,000 / 100,000 valid (0 orphans)
2. **`orders.promotion_id -> promotions.promotion_id`**: 25,649 / 25,649 valid (0 orphans)
3. **`order_items.order_id -> orders.order_id`**: 159,770 / 159,770 valid (0 orphans)
4. **`order_items.product_id -> products.product_id`**: 159,770 / 159,770 valid (0 orphans)
5. **`inventory.product_id -> products.product_id`**: 183,000 / 183,000 valid (0 orphans)
6. **`competitors.product_id -> products.product_id`**: 124,500 / 124,500 valid (0 orphans)

**Total References Checked:** **754,190**  
**Invalid References:** **0** (100.0% Referential Integrity)

---

## 4. Formal Business Rule Invariant Verification

| Rule ID | Invariant Description | Records Checked | Violations | Status |
| :--- | :--- | :--- | :--- | :--- |
| **BR-01** | `customer.registration_date <= min(order.order_date)` | 5,000 customers | 0 | **PASS** |
| **BR-03** | `final_price == round(unit_price * (1 - discount_pct/100), 2)` | 159,770 items | 0 | **PASS** |
| **BR-04** | `order.total_amount == sum(final_price * quantity)` | 100,000 orders | 0 | **PASS** |
| **BR-05** | `closing_stock == opening_stock + restocked - units_sold` | 183,000 records | 0 | **PASS** |
| **BR-06** | `opening_stock >= 0`, `units_sold >= 0`, `restocked >= 0`, `closing >= 0` | 183,000 records | 0 | **PASS** |
| **BR-07** | `stockout_flag == (closing_stock == 0)` | 183,000 records | 0 | **PASS** |
| **BR-08** | `cost_price > 0`, `selling_price > 0`, `selling_price >= cost_price` | 500 products | 0 | **PASS** |
| **BR-09** | Promotion window active on order date | 25,649 promo orders | 0 | **PASS** |
| **BR-10** | `0.0 <= discount_pct <= 70.0%` | 159,770 items | 0 | **PASS** |
| **BR-11** | `order_items.cost_price > 0` | 159,770 items | 0 | **PASS** |
| **BR-12** | Returned: `refund > 0 & return_date >= order_date`; Non-Returned: `refund == 0 & null date` | 100,000 orders | 0 | **PASS** |

---

## 5. Conclusion

The final dataset `output/final/` achieved **100% zero-violation compliance** across all mandatory architectural, referential, and business rule gates.
