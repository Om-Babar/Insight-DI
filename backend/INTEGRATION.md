# Business snapshot integration

Run from the backend directory. Without --output this only validates and prints a JSON report.

```powershell
python -m app.integration ../Dataset/output/prototype
python -m app.integration ../Dataset/output/final --output uploads/validated_snapshot_trial
python -m unittest discover -s tests -p test_integration_snapshot.py
```

Use a new output directory each time. Keep prototype and final separate because IDs overlap.
Supply one file per entity for one business with shared identifiers. The eight entities are
customers, products, promotions, orders, order items, inventory, competitors and marketing.
Use CSV, flat JSON record arrays or first-sheet XLSX (requires openpyxl). Store IDs as text.
Generator reports are excluded by filename. Unmapped extra columns appear in profile.json
and are excluded from the standardized files. Review the profile before downstream use.

The batch contract requires the fields in app/source_schema.py except orders.promotion_id
and orders.return_date. Use ISO dates or day-first slash or dash dates, INR amounts without
thousands separators, percentage points for discount_pct, and 0/1 stockout flags.
Check alias meanings with the source owner. Character trigram nearest-neighbour suggestions
for unresolved columns require human review. Correct the incoming header and rerun.

The batch job checks shared keys, daily uniqueness, transaction totals, stock arithmetic and
event chronology. It discovers candidate links by complete identifier coverage. Only the
declared relationships drive validation. Overlapping ID ranges alone can mislead.
For unrecognized headers, latent semantic analysis embeds terms from the local alias
dictionary. Trigram neighbours provide spelling suggestions. These are review hints only.

## Import from Data Sources

Use **Select folder and integrate** to validate and save automatically. For preview only, select the eight files together under **Import a business snapshot**. Preview and check
the per-file mappings, ignored fields and warnings. The optional ninth file must be named
crosswalk.csv and use this layout.

```csv
table,field,source_id,canonical_id
orders,customer_id,BUYER007,CUST00007
order_items,product_id,SKU123,PROD0123
```

Each rule applies only to the named table and field. Use one rule per distinct source ID.
Only customer and product identifiers can be translated. Identity matches need explicit
evidence from the source owner. No fuzzy merges are applied.

The frontend posts multipart files to POST /api/v1/datasources/snapshot (80 MiB total).
Preview is read-only. Import resends the same files with ?commit=<preview digest> and
revalidates them. Inserts and history records for changed tables share one SQL transaction. Matching rows are skipped. Conflicting unversioned rows are quarantined.
The API uses the configured database session. Verify the active database before import
because the backend can fall back to SQLite. The CLI never writes to the database.

The separate single-file upload workflow shares the schema vocabulary but does not run these
cross-table checks. Aggregate lines before joining order totals and keep marketing channels
separate from sales channels. Treat inventory units sold as a separate measure until the
fulfillment definition is settled.

## Partial uploads in Data Sources

The snapshot API accepts a subset of the eight supported tables. The command-line
validator still expects a complete folder. Include all required columns in each supplied table.
Use consistent IDs within a single business. Orders and their line items may arrive in
different uploads. A missing reference or insufficient line total defers the affected rows.
Each subsequent import checks deferred rows against the new data and saved master records.
Conflicting IDs and invalid values are isolated. Preview makes no persistent changes.
The recovered count includes prior rows completed by this import and is part of the
integrated total. Stored pending rows are rechecked on each import, so a large backlog
can increase latency. Use one file per entity per upload.

## Entity resolution in Data Sources

Use one business with stable, globally distinct external IDs. Customer records can supply
optional email and phone columns in addition to the required schema. The identity index
stores a keyed digest of the normalized pair. Both fields and the standard customer
attributes must agree before linking a different ID. Preserve the application secret across
deployments. Existing customers without contact evidence can be indexed by submitting
their canonical record with both fields. Quarantine retains original input for failed rows.

Product candidates share brand, category, cost and selling price. A normalized name match
or a spelling similarity of at least 0.96 is required, with a margin of 0.08 over the next
candidate. Numeric and short variant codes must agree. Other product fields must match.
The thresholds are conservative heuristics, not calibrated probabilities. Distinct variants
that share all available attributes cannot reliably be distinguished.

Preview reports the matching method. Import stores alternate IDs and remaps dependent
records, including deferred rows. No master attributes are overwritten. The CLI validator
remains offline and uses explicit crosswalks only. Database backups should include the
identity and alias tables. Clear aliases when resetting the business database.

## Incremental imports

Send just the new or revised rows. Automatic imports use a single multipart request
with ?commit=auto. Preview remains read-only. Explicit import after preview requires
the original digest. Missing rows never cause deletions.

For marketing, inventory and competitors, optionally include source_version, a positive
integer of up to nine digits, increasing independently for each ID. An initial version
must accompany either a new row or an exact copy of the stored record. Only newer
versions may change measurements. Date, product, channel and competitor identity are
fixed. Older versions and contradictory equal versions are quarantined. A higher version
with identical measurements advances the checkpoint without rewriting the business row.
Unversioned rows retain duplicate and conflict protection. Other tables are insert-only.

PostgreSQL uses COPY with 2,000-row batches for inserts. The 80 MiB upload limit still
applies. Files and pending dependencies are processed in memory. Repeat full uploads
are revalidated to detect external changes. The benchmark in tests/benchmark_snapshot.py
requires a disposable PostgreSQL instance and the generated final CSVs.

## Source history and drift

Use a consistent source label for recurring exports. The default scope uses the
filename stem and canonical entity. A label scopes schema memory only. All uploads
still share one business database and identifier space.

Accepted imports version the sorted header, mapping and sampled representation
(first 256 records). Additional fields outside the business schema are stored in
integration_extra_fields for accepted rows, not added to analytics tables. Treat this
table as sensitive source data. Preview and rolled-back transactions never train memory.
Invalid schemas can be compared when a majority of required fields are recognized.

Unknown non-ID fields can be inferred with one missing required field, a single
unambiguous candidate, and exact matches to at least three distinct stored values
on the first 256 records. Incompatible values suspend a learned mapping until a
verified overlap restores it. Evidence scores use (successes + 1) / (observations + 2)
and are not probabilities of correctness. Consecutive identical batches do not add votes.
