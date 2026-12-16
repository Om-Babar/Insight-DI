# InsightDI data integration pipeline

**Team guide · Data Sources · All six development phases**

- **Purpose.** Turn separate business exports into reliable, connected records that analytics and forecasting can query.
- **What “heterogeneous” means.** Two systems can describe the same sale with different filenames, column names, date formats and identifiers.
- **What we store.** Eight related business tables in PostgreSQL. Each table keeps its own level of detail.
- **How to read this guide.** Follow the diagram and example first. Sections 1–8 explain each decision in processing order. The final checklist connects the six development phases to their tests.
- **Scope.** This guide covers the [Data Sources page](frontend/src/routes/data-sources.tsx) and its [snapshot API](backend/app/api/v1/endpoints/snapshot.py). The offline validator and older individual-file API have different behavior.

## The whole workflow

```mermaid
flowchart TD
    A["Drop files or select a folder"] --> B["Read each file and inspect columns and values"]
    B --> C["Match columns using rules, samples and source history"]
    C --> D{"One complete schema?"}
    D -->|No| Q["Isolate unsupported file or invalid rows"]
    D -->|Yes| E["Remove duplicates and standardize values"]
    E --> F["Resolve IDs and apply saved aliases"]
    F --> G["Combine incoming and waiting records"]
    G --> H["Check stored IDs, versions, references and business rules"]
    H -->|Invalid| Q
    H -->|Missing related data| W["Defer affected rows"]
    H -->|Valid| I["Plan inserts, updates and skips"]
    Q --> J["Build import report"]
    W --> J
    I --> J
    J --> K{"Preview only?"}
    K -->|Yes| L["Show proposed results without saving"]
    K -->|No| M["Write records, quarantine, aliases and learning history in one transaction"]
    M -->|Success| N[("PostgreSQL")]
    M -->|Database failure| O["Roll back transaction"]
    O -->|Deadlock or serialization conflict| R["Retry within the attempt limit"]
    R --> B
    N --> P["Analytics, forecasting and decision support"]
    N -->|Next upload| B
```

- **In plain words.** Read the files, understand each column, clean values, connect records, check correctness and save the safe changes. Keep incomplete records for later.
- **Preview** shows what would happen. **Select folder and integrate** and the drop zone save automatically. A successful import can include both saved and isolated records.
- **Development order differs from execution order.** Phase 6 contributes early during matching and again at the end when the database saves evidence.

## One sale, from CSV to dashboard

- A customer file contains buyer C01. The order file contains invoice O17 for C01, dated 04-12-26. A product file lists a tote and a journal.
- The matcher converts BuyerCode to customer_id, Invoice No to order_id and SKU to product_id.
- The date becomes 2026-12-04 under the day-first rule. The importer reads INR 700 as the number 700.
- Invoice O17 has two lines. One tote costs ₹500 and one journal costs ₹200. Their sum equals the ₹700 order total.
- If the lines arrive first, the system holds them. When the order, customer and products are available, it checks the complete invoice and saves the connected rows.
- **Why keep tables separate?** Joining O17 to both lines repeats the ₹700 header twice. Summing that column would incorrectly report ₹1,400. Sum order totals once per order, or calculate revenue from line quantities and net unit prices.

## 1. Read and profile the data

- **Frontend.** React and TypeScript collect the files. FastAPI receives them at `POST /api/v1/datasources/snapshot`.
- **File readers.** Pandas reads CSV and the first XLSX sheet. JSON must be a flat list of records. Each file becomes a DataFrame, a table in memory.
- **Preserve identifiers.** CSV and spreadsheet fields are initially read as text. Keep codes such as 00042 as text in the source. A spreadsheet that already saved 42 has lost the leading zeros.
- **Limits.** Send one file per business table, up to eight tables and an optional crosswalk.csv. The combined upload limit is 80 MiB. Each XLSX workbook has a 128 MiB expanded-size limit.
- **Profiling happens in stages.** Before matching, the system reads headers and samples values. During cleaning it counts duplicates and missing values. After validation it reports accepted rows, mappings, changes and issues.
- **Source label.** Use a consistent label such as North Shop for recurring exports with changing filenames. Without a label, the filename without its extension identifies the source. The business table is also part of the learning key.
- **Important boundary.** A source label separates schema history. All sources still share a business database and identifier space. Use this setup for one business with consistent IDs.

### What each table represents

| Table | One row represents | Primary key | Links to |
|---|---|---|---|
| customers | One customer | customer_id | Referenced by orders |
| products | One catalog product | product_id | Referenced by lines, inventory and competitors |
| promotions | One promotional event | promotion_id | Optionally referenced by orders |
| orders | One invoice or purchase | order_id | Customer and optional promotion |
| order_items | One line on an invoice | order_item_id | Order and product |
| inventory | One product on one date | inventory_id | Product |
| marketing | One advertising channel on one date | marketing_id | Aggregate by date for sales comparisons |
| competitors | One competitor’s observation for one product on one date | competitor_id | Product |

- A **schema** lists the fields and meanings a table expects. A **canonical field** is the standard name used inside InsightDI.
- Partial uploads can omit entire tables. Each supplied table still needs its required fields. Orders can omit promotion_id and return_date.
- The [schema dictionary](backend/app/source_schema.py) lists all standard fields and known aliases.

## 2. Identify the dataset and match columns

### Rules used by the live matcher

- **Header normalization.** Lowercase the name and remove characters outside a–z and 0–9. Customer ID, customer_id and Customer-ID become customerid.
- **Exact and dictionary matches.** Compare the result against each table’s standard fields and known aliases. For example, SKU maps to product_id. Generic names such as Revenue are too ambiguous to assume they mean the billed order total.
- **Schema signatures.** Each table supplies a candidate set of fields. At least two required fields must match directly before the matcher tries domain or spelling inference.
- **Domain terms.** Split a header into words, including camel case, translate known business terms and compare sorted terms with approved concepts. Shopper Identifier becomes customer + id.
- **One-to-one assignment.** Exactly one candidate table must cover every required field. Two columns targeting the same field, such as Qty and quantity, cause a conflict. An unsupported or ambiguous file is isolated.
- **Value compatibility.** For inferred mappings, inspect nonblank values in the first 100 rows. At least 80% must resemble the expected type. A column named Quanity containing London fails the numeric check. The full table still goes through validation.

### Spelling similarity with SequenceMatcher

- Python’s SequenceMatcher finds matching blocks of characters. The score is `2 × matching characters / combined length of both names`.
- Compare names of at least six normalized characters whose lengths differ by at most two. Skip uncertain generic names and excessively long inputs.
- Rank candidate fields by their best matching label. The best score must beat the runner-up by at least 0.08.
- A score of 0.90 or higher can pass the spelling rule. For Quanity versus Quantity, seven matching characters give `14 / 15 ≈ 0.933`.
- Scores from 0.84 up to 0.90 also need agreement from the semantic algorithm. These thresholds are engineering rules, not measured probabilities.

### Semantic matching with LSA, IDF, SVD and cosine similarity

- **Latent Semantic Analysis (LSA)** represents words in a smaller space built from our local field names and synonyms. It helps when several words appear in related descriptions.
- **Binary term matrix.** Each row represents a field and its aliases. Each column represents a word. A 1 means the word appears in that field’s description.
- **Inverse document frequency (IDF).** Rare terms receive more weight. For N field descriptions and df descriptions containing the word, the weight is `log((1 + N) / (1 + df)) + 1`. This reduces the influence of frequent terms such as ID.
- **Normalization.** Scale each weighted row to length one so long descriptions do not win simply by containing more words.
- **Singular Value Decomposition (SVD).** NumPy factors the matrix as `A = U × Σ × Vᵀ`. The matcher keeps up to 40 leading directions and projects both field descriptions and incoming headers into that space.
- **Cosine similarity.** Compute `dot(a,b) / (length(a) × length(b))`. The semantic suggestion needs a score of at least 0.45 and a lead greater than 0.10 over the next candidate when present.
- **Limit.** Unseen words outside the vocabulary contribute no semantic signal. The live matcher uses this score to support borderline spelling matches.
- **Separate helper.** The codebase also contains a three-nearest-neighbours suggestion function. It breaks names into overlapping three-character groups, scores shared groups with Jaccard similarity `intersection size / union size`, and weights the top three votes with scores of at least 0.25. The current snapshot matcher does not call that helper.

## 3. Standardize and recover values

- **Exact duplicate removal.** Keep one copy of identical input rows. Repeated primary keys with different values are conflicts. The system cannot safely choose a winner based on file order.
- **Dates.** Parse ISO dates, supported ISO timestamps and day-first dates using slashes or dashes, including two-digit years. Prefer four-digit years. A date such as 04/05/2026 means 4 May. Impossible dates are isolated.
- **Money.** Remove supported INR or ₹ prefixes from monetary fields. No exchange-rate conversion happens. Supply rupee amounts without thousands separators.
- **Percentages.** A discount of 10% becomes 10 percentage points. The price formula divides by 100.
- **Numbers.** Reject invalid, negative or non-finite values in numeric fields. Counts must be whole numbers. Quantity must be positive and stockout flags must be 0 or 1.
- **Categories.** Trim surrounding spaces. Normalize order status casing and convert Canceled to Cancelled.
- **Missing data.** An empty promotion or return date can be meaningful. A missing mandatory customer ID is a failed record. The pipeline avoids inventing identifiers or financial amounts.

## 4. Resolve identities and connect tables

### Entity resolution asks whether two IDs mean the same thing

- **Explicit crosswalk.** Supply a file named crosswalk.csv when the business already knows the ID translation. A rule applies to one table and field. Duplicate source rules and mappings that collapse separate master keys are rejected.

```csv
table,field,source_id,canonical_id
orders,customer_id,BUYER007,CUST00007
order_items,product_id,SKU123,PROD0123
```

- **Customer matching.** Optional email and phone fields provide stronger evidence. Email is trimmed and case-folded. Common phone separators are removed. Both must pass format checks. Matching demographics alone never trigger a merge.
- **HMAC-SHA256.** A secret key converts the normalized email and phone pair into a repeatable comparison token. The identity index stores the token. Keep the secret stable. This protection only covers the index. Quarantined inputs and additional fields can contain sensitive data.
- **Product blocking.** First group candidates by normalized brand, category, cost and selling price. Comparing smaller groups avoids testing every product against every other product.
- **Product similarity.** Normalize Unicode and case. Exact names can match. Fuzzy names need at least 12 characters, matching word counts, matching short codes and numbers, a score of at least 0.96 and a lead of at least 0.08 over a second candidate.
- **Example.** Wireless Headphones 200 and a small spelling variation may match when the remaining attributes agree. Model 201 stays separate.
- **Conflict protection.** The remaining master attributes must agree. A conflicting contact or product value is isolated. Successful alternate IDs become saved aliases that later orders and stock records can reuse.

### Relationship discovery asks which records belong together

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    PROMOTIONS o|--o{ ORDERS : applies
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : identifies
    PRODUCTS ||--o{ INVENTORY : tracks
    PRODUCTS ||--o{ COMPETITORS : compares
```

- **Primary key.** A unique identifier in a parent table, such as customers.customer_id.
- **Foreign key.** A reference in another table, such as orders.customer_id. Multiple orders may reference the same customer. That makes this a one-to-many relationship.
- **Inclusion dependency.** Remove blanks and repeated child IDs. Check whether every remaining value occurs in a candidate parent key. The code uses `pd.Index(values).isin(ids).all()`.
- **Example.** Orders contain C1, C1, C2. Customers contain C1, C2, C3. Both distinct order references exist, giving 2/2 or 100% coverage. C4 would be missing.
- **Guard against coincidence.** Complete coverage identifies a candidate link. The declared field names and database constraints determine which links are used. The report counts verified declared links for the records available.
- **Marketing.** Sales channels and advertising channels have different meanings. Aggregate each dataset to one row per date before comparing daily totals. Date alone cannot prove which advertisement caused a purchase.

## 5. Validate the business rules and handle partial uploads

### What makes a record safe to save?

| Check | Rule | Example |
|---|---|---|
| Discounted unit price | Unit price × (1 − discount / 100), within ₹0.02 | ₹500 at 10% off becomes ₹450 |
| Order amount | Sum of quantity × final unit price, within ₹0.05 | Two units at ₹450 total ₹900 |
| Inventory balance | Opening stock + restocked − sold = closing stock | 20 + 5 − 8 = 17 |
| Chronology | Registration on or before purchase, return on or after purchase | A return before purchase fails |
| Daily uniqueness | One product/day for inventory, channel/day for marketing, competitor/product/day for competition | Two different counts for the same stock observation conflict |
| References | Every required parent must exist in this upload or in storage | Product P7 must exist before its inventory can be published |

### Four outcomes worth distinguishing

- **Saved.** The row passed its checks. Independent valid rows can save even if other rows fail.
- **Skipped.** An identical input duplicate or unchanged stored record needs no additional business row.
- **Waiting.** A dependency can arrive later. The pipeline keeps the standardized row and retries it when the next batch arrives. An invoice whose lines total less than the order amount can wait for more lines. If the total itself is wrong, this may remain unresolved.
- **Quarantined.** A row has invalid or conflicting data, or an entire file has an unsupported schema. The system retains the source and reason. One unreadable file counts as one quarantined item. Permanent errors need corrected input before they can be accepted.

### Example of files arriving out of order

| Step | What arrives | Newly saved | Still waiting |
|---|---|---:|---:|
| 1 | Three orders | 0 | 3 |
| 2 | Six order lines | 0 | 9 |
| 3 | Three customers | 3 | 9 |
| 4 | Two products | 5 | 6 |
| 5 | One promotion | 7 | 0 |

- At step 4, one order and its two lines become complete along with the two products. The other orders require a promotion.
- At step 5, the promotion unlocks the remaining two orders and four lines. **Recovered rows are included in the saved count.**
- Previously stored master records are fetched by referenced ID. Pending rows are combined with new ones before checking totals again.
- One invalid order line can isolate its order and sibling lines. That prevents an incomplete invoice from appearing as valid revenue.
- Warnings about a single stockout class or differences between inventory and delivered quantities can accompany a successful import. These warnings matter for downstream model training.

## 6. Decide what changed and write it safely

### Incremental processing

- The system compares incoming primary keys with stored records in groups of 2,000. It compares field values, treating matching blanks as equal.
- **New key.** Insert the record. **Identical values.** Skip the business write. **Changed values.** Apply the version rules below or quarantine the conflict.
- Marketing, inventory and competitor observations support an optional positive integer `source_version` of up to nine digits. Maintain a separate sequence for each record ID.
- Other tables accept new rows and skip exact repeats. Existing values are protected from automatic replacement. Omitting a row never deletes it.
- The importer keeps dates, channels, product references and competitor names fixed where they identify an observation.

| Incoming record for marketing ID M1 | Result |
|---|---|
| Version 1, spend ₹100, new ID | Insert and establish version 1 |
| Version 1, spend ₹100 again | Skip |
| Version 2, spend ₹175 | Update spend and save version 2 |
| Version 1 arrives late | Quarantine as stale |
| Version 2, spend ₹999 | Quarantine conflicting values |
| Version 3, spend ₹175 | Advance the checkpoint without rewriting the business values |

- When an existing unversioned row gets its first version, its values must match the stored row. This establishes a safe baseline.
- **Idempotency** means a repeated valid import leaves the same business records in place. Full replays still read and validate the submitted files. For faster updates, send only changed rows.

### Transaction and failure protection

- **SHA-256 digest.** Hash the source label, sorted filenames and their content hashes. A preview followed by explicit import must present the matching digest. If the files change, preview them again.
- **Automatic import.** The frontend sends one request using `commit=auto`. The backend validates and saves within that request.
- **Concurrency.** A PostgreSQL transaction-level advisory lock serializes snapshot imports. Row locks protect existing records during comparison.
- **Write order.** Customers, products, promotions, orders, order items, inventory, marketing and competitors. Parent records are available before child inserts.
- **Bulk loading.** The PostgreSQL psycopg2 path uses COPY for batches of up to 2,000 inserts. SQLAlchemy handles updates, transactions and the fallback insert path.
- **Atomic commit.** Accepted business rows, quarantine entries, identity links, revision checkpoints, learning records and upload history share a transaction. A database failure rolls back that transaction.
- **Bounded retry.** Deadlocks and serialization failures allow up to three total attempts, with waits of 0.1 and 0.2 seconds. Other database errors return a failure.
- **Scalability limit.** Writes are batched, but DataFrames and the pending backlog still use memory. The upload limit and the size of that backlog affect performance.

## 7. Learn mappings and detect schema drift

- **Schema drift** means a source changes the structure or representation of its data. Examples include renaming spend, adding tax, removing clicks or formatting numbers as rupee strings.
- **Fingerprinting.** For each recognized source and table, the pipeline samples the first 256 rows to identify field representations. It hashes the sorted field descriptions and mappings using SHA-256. Reordering columns alone does not create a new version.
- **Version comparison.** A different accepted fingerprint creates the next schema version. A rejected upload may display a proposed version. It does not replace the last accepted baseline.
- **Historical mapping memory.** Once a majority of required fields identifies a candidate schema, the importer can consult saved mapping evidence. Canonical and known alias matches take priority.
- **Learning a new name.** The overlap rule needs an existing schema, one missing required non-ID field, one eligible unfamiliar column and a recognized primary key. It checks up to 256 input rows against stored records. At least three distinct non-empty reference values must be present and every sampled overlap must agree.
- **Evidence score.** For inferred mappings, the displayed score is `(successes + 1) / (successes + failures + 2)`. The added counts prevent a single success from showing 100%. Consecutive identical batches do not add votes. The score summarizes evidence, not a probability of correctness.
- **Negative feedback.** When a learned field fails its type check, a committed failure can suspend that mapping. A later export with sufficient verified overlap can restore it. An unrelated row error should not penalize every column.
- **Additional fields.** Accepted rows can retain unmatched columns in separate storage. They do not become analytics columns automatically.
- **Learning boundary.** This is source-specific mapping memory. It does not retrain a language model. Preview never writes learning evidence. If too few fields are recognizable, the system may quarantine the file without a detailed drift comparison.

### Example of a source changing over time

- **Upload 1.** A marketing export contains spend values 110, 127 and 144. The system saves those records and accepts schema v1.
- **Upload 2.** The same IDs and amounts return under BudgetDraw. The overlap check verifies the renamed field and accepts v2. No extra marketing rows are inserted.
- **Upload 3.** A new record uses BudgetDraw. The mapping method now reads **learned**.
- **Upload 4.** The source adds region_code and formats money as INR 110. The report highlights both changes and accepts v3 if validation succeeds.
- **Upload 5.** The source removes clicks. The file is isolated and the last accepted version stays at v3.

### Where the pipeline keeps its supporting data

| PostgreSQL table | Purpose |
|---|---|
| upload_metadata | Import history and profiles for tables with inserted or updated rows |
| integration_quarantine | Failed files, invalid records and retryable pending rows |
| integration_identity_keys | Customer comparison tokens |
| integration_entity_aliases | External-to-canonical ID links |
| integration_source_revisions | Latest row versions for supported observations |
| integration_schema_versions | Accepted schema signatures and changes |
| integration_mapping_evidence | Source-specific mapping successes and failures |
| integration_extra_fields | Additional field values stored outside the business tables |

- A **schema version** describes a file structure. A **source version** describes one observation. A file can change structure without changing any stored business values.

## 8. Read the results and use the data

- **New, updated and unchanged** describe the database actions. **Duplicates** describe repeated input rows. **Waiting** and **quarantined** explain why some records are unavailable.
- **Entity matches** explain reused identities. Expand a file to inspect its original headers, standard fields and matching methods.
- **Delivered sales** use delivered orders joined to line items and products. Sum quantity × final price. The snapshot summary covers the processed records, including recovered rows, and is not a lifetime database total.
- **Downstream modules** query the connected tables for different tasks. Demand forecasting can aggregate daily units by product. Inventory planning can combine forecasts with current stock and supplier lead time when available. Root cause analysis can compare promotions, pricing and stock movements.
- Integration establishes consistency. A matching ID does not prove a real-world identity, and a price change that coincides with a sales drop does not prove causation.

## Team walkthrough and tests

- Open [Data Sources](http://localhost:5173/data-sources) in the running local app. Use a test database. Drop one numbered step folder at a time. Leave the source label empty for the supplied kit.
- Follow the [35-case manual testing guide](Pipeline-Tests/START-HERE.md). Run steps within each phase in order. The numbers below assume the sample IDs have not already been imported.

| Phase | What to demonstrate | Expected result |
|---|---|---|
| [1. Recovery](Pipeline-Tests/01-Recovery) | Import the broken order | 27 saved and 3 isolated |
| [2. Schema matching](Pipeline-Tests/02-Schema-matching) | Upload renamed CSV and JSON fields | 30 saved, six verified links and ₹3,040 delivered sales |
| [3. Partial integration](Pipeline-Tests/03-Partial) | Upload orders before their dependencies | Nine waiting after step 2 and zero after step 5 |
| [4. Identity resolution](Pipeline-Tests/04-Identity) | Upload alternate IDs | Two matches and no new master rows |
| [5. Incremental processing](Pipeline-Tests/05-Incremental) | Replay 10,000 records | All 10,000 unchanged |
| [6. Learning and drift](Pipeline-Tests/06-Learning) | Rename a field, suspend and restore it | Mapping reused and schema v4 accepted after recovery |

### Code map

- [Frontend workflow](frontend/src/routes/data-sources.tsx) and [API client](frontend/src/lib/api.ts) handle file selection, preview and status messages.
- [Snapshot endpoint](backend/app/api/v1/endpoints/snapshot.py) handles request limits, hashes, transaction control, sales summaries and retries.
- [Schema definitions](backend/app/source_schema.py) and [matcher](backend/app/schema_matcher.py) contain the vocabulary, similarity calculations and classification rules.
- [Integration](backend/app/integration.py) contains readers, type conversion, crosswalks, validation and relationship discovery.
- [Recovery](backend/app/recovery.py) coordinates row isolation, pending data and final checks.
- [Entity resolution](backend/app/entity_resolution.py), [incremental processing](backend/app/incremental.py) and [schema learning](backend/app/schema_learning.py) implement the specialized decisions.
- [Supporting database models](backend/app/models/upload.py) define the persistent history and evidence tables.
- [Backend API tests](backend/tests/test_snapshot_api.py), [validation tests](backend/tests/test_integration_snapshot.py) and [frontend tests](frontend/src/test/snapshot.test.tsx) show executable examples.
- [Integration reference](backend/INTEGRATION.md) covers operational details. The command-line validator expects a complete snapshot and does not reproduce database-backed learning or partial recovery.
