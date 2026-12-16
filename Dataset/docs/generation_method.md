# InsightDI Synthetic Dataset Generation Methodology

This document outlines the architecture, mathematical formulations, and simulation methodology employed to generate the InsightDI synthetic dataset.

---

## 1. Overall Generation Paradigm

The generator implements a **Rule-Based + Multi-Factor Stochastic Demand Simulation** architecture. Rather than treating tabular rows as independently sampled random variables, entities are generated in explicit dependency order, governed by a central **DemandEngine**.

```
Config & Seeds
     ↓
Static Profiles (Customers & Products)
     ↓
External Environment (Promotions, Competitors & Marketing)
     ↓
Central Demand Simulation Engine
     ↓
Orders & Order Items (with Historical Costs, Returns & Refunds)
     ↓
Inventory Flow Simulation & Daily Reconciliation
     ↓
Multi-Level Validation & Utility Benchmarking
```

---

## 2. Central Demand Simulation Model

The daily demand for product $p$ on date $t$ is computed dynamically:

$$\text{Demand}_{p, t} = \text{BaseLambda}_p \times S(t) \times P(t) \times \left(\frac{P^{\text{net}}_{p, t}}{P^{\text{comp}}_{p, t}}\right)^{\epsilon_p} \times M(t) \times \text{Noise}_{p, t}$$

### Components:
1. **Base Category Demand ($\text{BaseLambda}_p$)**:
   Intrinsic category purchase frequency parameter (e.g. Grocery higher at $3.2$, Sports lower at $1.2$).
2. **Seasonality Multiplier ($S(t)$)**:
   - **Festival Multiplier**: If date $t$ is within a verified Indian festival window (e.g., Diwali $2.20\times$, Navratri $1.70\times$, Independence Day $1.60\times$, Republic Day $1.45\times$).
   - **Day-of-Week Effect**: Weekends (Saturday/Sunday) provide a $1.20\times$ lift; mid-week days (Tuesday/Wednesday) dip by $0.95\times$.
   - **Quarterly Seasonality**: Q4 (October-December) is India's festive shopping quarter with a $1.25\times$ baseline boost.
3. **Promotion Multiplier ($P(t)$)**:
   - Evaluates active promotional campaign discount:
     $$P(t) = 1 + \left(\frac{\text{discount\_pct}}{100}\right) \times 1.6$$
4. **Competitor Relative Price Elasticity ($\epsilon_p$)**:
   - Compares our effective selling price against the observed market competitor price:
     $$\text{PriceRatio} = \frac{P^{\text{our}}_{\text{net}}}{P^{\text{comp}}_{\text{net}}}$$
   - When our price is lower than the competitor ($\text{PriceRatio} < 1.0$), demand increases by $\text{PriceRatio}^{\epsilon_p}$ where $\epsilon_p < 0$.
5. **Marketing Awareness Lift ($M(t)$)**:
   - Aggregates daily multi-channel ad spend to simulate brand awareness and website traffic:
     $$M(t) = 1.0 + 0.18 \times \ln\left(1 + \frac{\text{DailySpend}}{3000}\right)$$
   - Marketing influences customer arrival propensities without equating conversions directly to transactions.
6. **Stochastic Variation ($\text{Noise}_{p, t}$)**:
   - Truncated log-normal random noise $\sim \text{LogNormal}(0, 0.12)$ ensuring natural variance and non-zero probabilities.

---

## 3. Order Generation, Pricing & Lifecycle

For each transaction:
1. **Historical Cost Attribution**:
   The unit `cost_price` from the catalog at purchase time is stamped directly on each record in `order_items`. This ensures historical integrity regardless of later changes in supplier costs.
2. **Order Totals Reconciliation**:
   $$\text{final\_price} = \text{round}\left(\text{unit\_price} \times \left(1 - \frac{\text{discount\_pct}}{100}\right), 2\right)$$
   $$\text{total\_amount} = \sum (\text{final\_price} \times \text{quantity})$$
3. **Returns and Refunds**:
   - Orders assigned status `Returned` simulate physical return requests:
     - `refund_amount = round(total_amount * refund_rate, 2)` ($> 0.0$)
     - `return_date` is generated within a configurable window (2 to 14 days after `order_date`).
   - Orders with statuses other than `Returned` strictly enforce `refund_amount = 0.0` and `return_date = null`.

---

## 4. Inventory Flow & Daily Reconciliation

For each product $p$ and date $t$:
1. Opening stock: $\text{opening\_stock}_{p, t} = \text{closing\_stock}_{p, t-1}$.
2. Actual fulfilled units sold: $\text{actual\_sold}_{p, t} = \min(\text{opening\_stock}_{p, t}, \text{demanded\_units}_{p, t})$.
3. Reorder logic: When remaining stock drops below `reorder_level`:
   $$\text{remaining} = \text{opening\_stock}_{p, t} - \text{actual\_sold}_{p, t}$$
   If $\text{remaining} \le \text{reorder\_level}$, batch replenishment is initiated.
4. Closing stock: $\text{closing\_stock}_{p, t} = \text{remaining} + \text{restocked\_units}_{p, t}$.
5. Stockout indicator: $\text{stockout\_flag}_{p, t} = 1 \iff \text{closing\_stock}_{p, t} == 0$.

---

## 5. Multi-Level Validation Strategy

Validation separates **Mandatory Hard Gates** from **Advisory Benchmarking**:
- **Hard Gates**:
  - Level 1: Schema, column presence, data types, primary key uniqueness.
  - Level 2: Referential integrity, zero orphan foreign keys.
  - Level 3: Accounting invariants (pricing formula, order totals, inventory conservation, non-negativity, return/refund consistency, positive cost prices).
  - *Requirement*: 100% pass; any violation fails generation.
- **Advisory Evaluations**:
  - Level 4-7: Statistical fidelity, customer segment spending separation, festival seasonality lift verification, marketing funnel monotonicity.
