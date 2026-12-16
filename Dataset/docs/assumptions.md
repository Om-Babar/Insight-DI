# InsightDI Synthetic Dataset Assumptions Record

This document records all parameter values, distributions, and assumptions utilized in the InsightDI synthetic dataset generator.

> [!NOTE]
> In accordance with the non-negotiable principles of the InsightDI specification, all synthetic values are explicitly declared as **assumptions** where verified real-world empirical SME statistics are unavailable. These values do not claim to represent any specific real-world company or proprietary commercial secrets.

---

## 1. Calendar & Seasonal Events

| Parameter | Chosen Value / Range | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Reference Year** | 2024 | Standard modern calendar baseline | Verified: 2024 Gregorian calendar |
| **Republic Day Date** | 2024-01-26 | National holiday | Verified: Government of India Gazetted Holiday List 2024 |
| **Holi Date** | 2024-03-25 | Cultural festival | Verified: Government of India Gazetted Holiday List 2024 |
| **Independence Day Date**| 2024-08-15 | National holiday | Verified: Government of India Gazetted Holiday List 2024 |
| **Raksha Bandhan Date** | 2024-08-19 | Cultural festival | Verified: Government of India Gazetted Holiday List 2024 |
| **Dussehra Date** | 2024-10-12 | Cultural festival | Verified: Government of India Gazetted Holiday List 2024 |
| **Diwali Date** | 2024-11-01 | Major festival | Verified: Government of India Gazetted Holiday List 2024 |
| **Festival Lift Multipliers** | $1.30\times - 2.20\times$ | Simulates surge in consumer spending during Indian festival sales | **Assumption**: Modeled based on common retail industry observations |

---

## 2. Customer Demographics & Behavior

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Indian Cities & States** | Tier-1 (50%), Tier-2 (35%), Tier-3 (15%) | Reflects e-commerce penetration across Indian urban tiers | **Assumption**: Geographic division based on Census tier definitions |
| **Customer Segments** | Budget (35%), Regular (30%), Loyal (15%), Occasional (12%), High Value (8%) | Provides realistic behavioral segmentation for AI clustering | **Assumption**: Synthetic modeling distribution |
| **Age Groups** | 18-24 (28%), 25-34 (42%), 35-44 (18%), 45-54 (8%), 55+ (4%) | Skewed toward digital-native working demographics | **Assumption**: Synthetic modeling distribution |
| **Payment Preferences** | UPI (55%), Card (20%), COD (15%), Net Banking (6%), Wallet (4%) | Reflects high domestic UPI adoption and Tier-3 COD demand | **Assumption**: Synthetic distribution informed by public UPI trends |
| **Segment Propensity** | Budget: $0.8\times$ baseline, $2.2\times$ during promos; High Value: $1.8\times$ baseline | Represents price sensitivity differences | **Assumption**: Synthetic behavioral model |

---

## 3. Product Catalog & Pricing

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Categories** | 8 categories: Electronics, Fashion, Home, Beauty, Grocery, Sports, Books, Accessories | Covers diverse e-commerce SME product verticals | Verified design scope |
| **Cost Range by Category** | Log-uniform from 60 INR (Grocery) to 15,000 INR (Electronics) | Log-uniform distribution avoids artificial clustering around extremes | **Assumption**: Modeled SME catalog cost basis |
| **Markup by Category** | $1.10\times - 1.90\times$ depending on vertical (e.g. Beauty higher, Grocery lower) | Reflects typical SME gross margins | **Assumption**: Synthetic pricing rules |
| **Historical Cost in Items**| Linked directly to product cost at transaction time | Ensures reliable profit calculations over time | Verified accounting design |
| **Price Elasticity** | $-0.85$ (Grocery) to $-1.50$ (Fashion) | Necessities less elastic; discretionary items more elastic | **Assumption**: Microeconomic theory applied to synthetic model |
| **Rating Distribution** | Truncated Normal ($\mu = 4.1, \sigma = 0.45$, range $1.0 - 5.0$) | Online reviews typically skew positively | **Assumption**: Synthetic statistical model |

---

## 4. Order Status, Returns & Refunds

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Order Status Distribution** | Delivered (82%), Returned (7%), Cancelled (8%), Pending (3%) | Realistic e-commerce fulfillment and return rates | **Assumption**: Configurable simulation distribution |
| **Return Window** | 2 to 14 days after `order_date` | Simulates typical SME return request and transit period | **Assumption**: Configurable simulation parameter |
| **Refund Policy** | 100% full refund on return (`refund_rate = 1.0`) | Standard customer return reimbursement | **Assumption**: Configurable business policy |

---

## 5. Competitive Intelligence Simulation

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Competitors per Product** | 3 competitor entities per SKU | Provides comparative pricing density | **Assumption**: Synthetic environment parameter |
| **Price Ratio Range** | $0.85 - 1.20\times$ of our product price | Competitors priced near market equilibrium | **Assumption**: Synthetic market model |
| **Competitor Stock Availability** | 92% available, 8% out-of-stock | Simulates real-world supply disruption | **Assumption**: Synthetic market model |

---

## 6. Marketing Funnel Simulation

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Marketing Spend** | 200 - 4,500 INR/day by channel | Plausible daily digital ad budget for an SME | **Assumption**: Configurable simulation parameter |
| **CPM by Channel** | 40 - 320 INR/thousand impressions | Search and Display CPM variation | **Assumption**: Synthetic ad network model |
| **CTR by Channel** | $0.8\% - 6.5\%$ | Email and Search higher; Display lower | **Assumption**: Synthetic ad network model |
| **CR by Channel** | $1.0\% - 5.5\%$ | Conversion rates with festival lifts | **Assumption**: Synthetic attribution signal |
| **Marketing Impact on Orders**| Logarithmic awareness lift factor $1.0\times - 1.45\times$ | Marketing affects traffic probabilistically; not equated directly to orders | **Assumption**: Methodological separation of marketing signals and transactions |

---

## 7. Inventory Flow Simulation

| Parameter | Chosen Value / Distribution | Reason / Logic | Source / Verification Status |
| :--- | :--- | :--- | :--- |
| **Initial Stock** | Above reorder level ($35 - 350$ units by category) | Warehouse initialized with positive working stock | **Assumption**: Synthetic warehouse setup |
| **Restock Multiplier** | $2.5\times - 4.5\times$ reorder level | Batch replenishment restores healthy stock | **Assumption**: Order-up-to inventory policy |
| **Restock Lead Time Arrival**| 85% scheduled fulfillment, 15% delayed | Simulates vendor supply delays leading to stockouts | **Assumption**: Stochastic inventory model |
