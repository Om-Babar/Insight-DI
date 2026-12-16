# InsightDI Synthetic Dataset: Demographic, Representation & Bias Audit

**Audit Version:** `v1.0.0`  
**Dataset Analyzed:** `output/final/` (5,000 Customers, 500 Products, 100,000 Orders)  

> [!WARNING]
> **Dataset Representation Disclaimer**:  
> This dataset is synthetically generated using parameterized assumptions. It is **NOT** claimed to be "bias-free", nor does it pretend to be an exact census-grade replica of the entire Indian population or macroeconomic retail sector. Distributions reflect an urban and semi-urban e-commerce customer base.

---

## 1. Demographic & Geographic Representation

### Geographic Distribution (Shannon Diversity Index: 0.939 State / 0.972 City)
The customer base spans 19 Indian States and 33 Cities stratified by urbanization tiers:
- **Tier-1 Metros (50% target allocation)**:
  - Top States: Maharashtra (13.40%), Gujarat (11.32%), Tamil Nadu (9.50%), Karnataka (7.52%).
  - Top Cities: Hyderabad (5.16%), Chennai (5.04%), Pune (4.70%), Bengaluru (4.70%), Kolkata (4.70%), Ahmedabad (4.62%), Delhi (4.46%), Mumbai (4.24%).
- **Tier-2 Hubs (35% target allocation)**:
  - Lucknow (3.68%), Bhopal (3.66%), Visakhapatnam (3.60%), Patna (3.60%), Guwahati (3.60%), Surat (3.38%), Kochi (3.34%), Vadodara (3.32%), Indore (3.28%), Jaipur (3.14%), Chandigarh (3.14%), Nagpur (3.14%), Coimbatore (3.12%), Bhubaneswar (3.00%).
- **Tier-3 Cities (15% target allocation)**:
  - Agra (1.54%), Raipur (1.50%), Udaipur (1.50%), Mysuru (1.50%), Jodhpur (1.46%), Ranchi (1.40%), Madurai (1.34%), Varanasi (1.34%), Mangaluru (1.32%), Nashik (1.32%), Dehradun (1.16%).

### Age & Gender Distribution
- **Age Groups**:
  - `25-34`: 41.72%
  - `18-24`: 28.84%
  - `35-44`: 17.90%
  - `45-54`: 7.68%
  - `55+`: 3.86%
  *(Digital Skew: Ages 18-34 represent 70.56% of simulated customers, reflecting digital-native shoppers).*
- **Gender**:
  - `Male`: 51.44%
  - `Female`: 46.64%
  - `Other / Prefer not to say`: 1.92%

---

## 2. Commercial & Channel Representation

### Customer Segments & Loyalty
- **Segments**:
  - `Budget / Price Sensitive`: 35.32%
  - `Regular`: 28.72%
  - `Loyal`: 15.24%
  - `Occasional`: 12.14%
  - `High Value`: 8.58%
- **Loyalty Status**:
  - `Bronze`: 63.02%
  - `Silver`: 23.28%
  - `Gold`: 11.02%
  - `Platinum`: 2.68%

### Channels & Payment Instruments
- **Sales Channels**:
  - `Direct Website`: 49.90%
  - `Mobile App`: 37.91%
  - `Social Commerce`: 12.20%
- **Payment Methods**:
  - `UPI`: 46.89%
  - `Card`: 20.16%
  - `Cash on Delivery`: 17.32%
  - `Net Banking`: 8.13%
  - `Wallet`: 7.50%

---

## 3. Outcome Disparities & Cross-Tabulations

### Average Spending by Customer Segment
- `High Value`: **4,084.16 INR** / order
- `Loyal`: **4,012.02 INR** / order
- `Regular`: **2,818.57 INR** / order
- `Budget / Price Sensitive`: **2,660.43 INR** / order
- `Occasional`: **2,600.18 INR** / order
*(High Value customers spend $1.54\times$ more per order than Budget customers, driven by multi-item baskets and higher ticket preferences).*

### Spending by Demographics
- **By Gender**:
  - Male: 3,298.30 INR | Female: 3,247.90 INR | Other: 3,067.97 INR
- **By Age Group**:
  - `18-24`: 3,257.93 INR | `25-34`: 3,294.55 INR | `35-44`: 3,207.19 INR | `45-54`: 3,313.57 INR | `55+`: 3,312.76 INR
  *(Demographic spending parity is well-maintained across genders and age brackets).*

### Return Rates by Channel
- `Direct Website`: 6.85%
- `Mobile App`: 6.99%
- `Social Commerce`: 7.02%

### Revenue by Product Category
1. **Electronics**: 84,595,827.77 INR
2. **Fashion**: 58,943,450.01 INR
3. **Sports**: 36,042,881.56 INR
4. **Home & Kitchen**: 27,917,579.51 INR
5. **Accessories**: 24,584,022.72 INR
6. **Beauty & Personal Care**: 17,319,215.30 INR
7. **Grocery**: 12,748,952.78 INR
8. **Books**: 6,027,463.40 INR

---

## 4. Generator Assumptions and Transparency Warnings

1. **Digital-Native Age Bias**:
   - *Observation*: Shoppers aged 18–34 account for 70.56% of customers.
   - *Rationale*: Models internet and smartphone-driven e-commerce adoption in India, rather than nationwide census demographics.
2. **Urban Tier Weighting**:
   - *Observation*: Metros (Tier-1) and industrial hubs (Tier-2) represent 85% of transactions.
   - *Rationale*: Reflects active logistics and delivery fulfillment footprints of Indian SMEs.
3. **UPI Payment Dominance**:
   - *Observation*: Digital UPI comprises 46.89% of orders.
   - *Rationale*: Aligns with observed domestic consumer payment trends.
4. **Intentional Segment Disparity**:
   - *Observation*: High Value customers spend substantially more per order.
   - *Rationale*: Required to support meaningful RFM segmentation, customer lifetime value (CLV), and recommendation algorithms.
