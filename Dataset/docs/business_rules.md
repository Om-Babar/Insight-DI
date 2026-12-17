# InsightDI Business Rules and Integrity Constraints

This document details all business rules, mathematical equations, and consistency constraints enforced during dataset generation and validated by the automated verification framework.

---

## Hard Gate Invariants (Mandatory 100% Pass)

### Rule BR-01: Customer Registration Precedes First Order
- **Definition**: A customer cannot place an order before they have registered with the platform.
- **Invariant**:
  $$\text{registration\_date}_c \le \min_{o \in \text{Orders}(c)} (\text{order\_date}_o)$$
- **Enforcement**: Orders are sampled exclusively from customers whose registration date is on or before the transaction date.

### Rule BR-02: Zero Orphan Foreign Keys (Referential Integrity)
- **Definition**: Every foreign key in a child table must resolve to an existing primary key in the parent table.
- **Invariants**:
  1. $\forall o \in \text{orders}: o.\text{customer\_id} \in \text{customers}.\text{customer\_id}$
  2. $\forall i \in \text{order\_items}: i.\text{order\_id} \in \text{orders}.\text{order\_id}$
  3. $\forall i \in \text{order\_items}: i.\text{product\_id} \in \text{products}.\text{product\_id}$
  4. $\forall v \in \text{inventory}: v.\text{product\_id} \in \text{products}.\text{product\_id}$
  5. $\forall c \in \text{competitors}: c.\text{product\_id} \in \text{products}.\text{product\_id}$
  6. $\forall o \in \text{orders}, o.\text{promotion\_id} \neq \text{null}: o.\text{promotion\_id} \in \text{promotions}.\text{promotion\_id}$

### Rule BR-03: Order Item Price Reconciliation
- **Definition**: The net unit price for each item line must strictly equal the unit price discounted by the applied percentage.
- **Invariant**:
  $$\text{final\_price}_{i} = \text{round}\left(\text{unit\_price}_{i} \times \left(1 - \frac{\text{discount\_pct}_{i}}{100}\right), 2\right)$$
- **Tolerance**: Verified within $\pm 0.02$ INR rounding threshold.

### Rule BR-04: Order Total Amount Reconciliation
- **Definition**: The total amount billed on an order must strictly equal the sum of its order line items.
- **Invariant**:
  $$\text{total\_amount}_{o} = \text{round}\left(\sum_{i \in \text{Items}(o)} (\text{final\_price}_{i} \times \text{quantity}_{i}), 2\right)$$
- **Tolerance**: Verified within $\pm 0.05$ INR rounding threshold.

### Rule BR-05: Inventory Flow Conservation Equation
- **Definition**: Physical stock movements must obey the fundamental inventory conservation balance.
- **Invariant**:
  $$\text{closing\_stock}_{p, t} = \text{opening\_stock}_{p, t} + \text{restocked\_units}_{p, t} - \text{units\_sold}_{p, t}$$
  where $\text{opening\_stock}_{p, t+1} = \text{closing\_stock}_{p, t}$.

### Rule BR-06: Non-Negative Balances & Feasibility
- **Definition**: Physical quantities, prices, and stock balances cannot be negative.
- **Invariants**:
  $$\text{opening\_stock} \ge 0, \quad \text{units\_sold} \ge 0, \quad \text{restocked\_units} \ge 0, \quad \text{closing\_stock} \ge 0$$
  $$\text{cost\_price} > 0, \quad \text{selling\_price} > 0, \quad \text{quantity} > 0$$

### Rule BR-07: Stockout Flag Alignment
- **Definition**: The stockout flag must accurately record warehouse exhaustion.
- **Invariant**:
  $$\text{stockout\_flag}_{p, t} = 1 \iff \text{closing\_stock}_{p, t} = 0$$

### Rule BR-08: Product Cost & Selling Price Bounds
- **Definition**: Products are priced for sustainable gross margins unless designated as loss-leaders.
- **Invariant**:
  $$\text{selling\_price}_{p} \ge \text{cost\_price}_{p} > 0$$

### Rule BR-09: Promotion Temporal Validity
- **Definition**: Promotions must have valid chronological windows, and orders referencing a promotion must occur while the campaign is active.
- **Invariants**:
  $$\text{start\_date}_{\text{promo}} \le \text{end\_date}_{\text{promo}}$$
  $$\text{start\_date}_{\text{promo}} \le \text{order\_date}_{o} \le \text{end\_date}_{\text{promo}}$$

### Rule BR-10: Discount Percentage Bounds
- **Definition**: Commercial discounts cannot be negative or exceed the maximum allowed margin cap.
- **Invariant**:
  $$0.0 \le \text{discount\_pct} \le 70.0$$

### Rule BR-11: Order Item Historical Cost Price Validity
- **Definition**: Every order item must record the unit cost price historically associated with the item at transaction time.
- **Invariant**:
  $$\forall i \in \text{order\_items}: i.\text{cost\_price} > 0.0$$

### Rule BR-12: Return and Refund Consistency
- **Definition**: Return lifecycle fields must maintain strict relational and accounting consistency without requiring a separate returns table.
- **Invariants**:
  - If $\text{order\_status} == \text{"Returned"}$:
    $$\text{refund\_amount} > 0.0 \quad \text{and} \quad \text{return\_date} \ge \text{order\_date}$$
  - If $\text{order\_status} \neq \text{"Returned"}$:
    $$\text{refund\_amount} == 0.0 \quad \text{and} \quad \text{return\_date} \text{ is null}$$

---

## Downstream Profitability Calculation (Analytics Layer)

In compliance with clean relational database normalization, derived analytical metrics (gross profit, profit margins, customer lifetime value, AOV) are **not stored as redundant columns in the raw data**. Instead, the InsightDI analytics and AI layer computes them dynamically:

$$\text{Revenue}_{i} = \text{final\_price}_{i} \times \text{quantity}_{i}$$
$$\text{Cost}_{i} = \text{cost\_price}_{i} \times \text{quantity}_{i}$$
$$\text{Gross Profit}_{i} = \text{Revenue}_{i} - \text{Cost}_{i}$$
$$\text{Profit Margin}_{i} = \frac{\text{Gross Profit}_{i}}{\text{Revenue}_{i}}$$

For an order $o$:
$$\text{Order Revenue}_{o} = \sum_{i \in \text{Items}(o)} \text{Revenue}_{i}$$
$$\text{Order Cost}_{o} = \sum_{i \in \text{Items}(o)} \text{Cost}_{i}$$
$$\text{Net Realized Revenue}_{o} = \begin{cases} \text{Order Revenue}_{o} - \text{refund\_amount}_{o} & \text{if Returned} \\ \text{Order Revenue}_{o} & \text{otherwise} \end{cases}$$

### Inventory timing for new simulations

Cancelled orders never consume stock. Pending orders reserve stock. Returned
orders consume stock on the order date. Issued units come back at the end of
the return date, before the reorder decision. Only in-period receipts count.
The simulator assumes all returned items are resellable. The existing
restocked_units column combines customer returns and supplier receipts.
The archived output/final CSVs retain their historical checkout-based rules.
New final runs default to output/final_v2.
