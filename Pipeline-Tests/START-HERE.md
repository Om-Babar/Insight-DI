# InsightDI manual tests

Open http://localhost:5173/data-sources and leave Source label empty. Use a clean test database or a fresh ID prefix. These tests write data. Do not run on production.

Run phases in any order, but run every numbered step within a phase once, in sequence. Drop the individual step folder on the dashed box or use Select folder and integrate. Wait for the result before the next step. Do not upload this guide, the ZIP or a phase folder. Keep filenames unchanged.

Saved counts include recovered rows. Sales refer to that import. Pending counts assume no unrelated backlog. Warnings from missing inventory context can appear. For failed schema cases the quarantine count is one file. Compare the results below after each upload. Preview alone does not advance state.

## 01-Recovery/01-Clean-and-deduplicate

30 saved, 1 identical duplicate skipped. Sales INR 3,040.

## 01-Recovery/02-Invalid-date

2 saved, 1 quarantined for invalid registration date.

## 01-Recovery/03-Broken-order

27 saved, 3 quarantined (one order and both lines). Sales INR 2,340.

## 01-Recovery/04-Stock-balance

7 saved, 1 inventory row quarantined.

## 02-Schema-matching/01-Mixed-headers

30 saved, 6 relationships, INR 3,040. Expand lab_order_items to see Quanity mapped to quantity by spelling.

## 02-Schema-matching/02-Ambiguous-amount

0 saved. One unsupported file quarantined, counted as 1 rather than 3 rows.

## 02-Schema-matching/03-Competing-columns

0 saved. One file quarantined because two headers target customer_id.

## 03-Partial/01-Orders

0 saved, 3 orders waiting.

## 03-Partial/02-Items

0 saved, 3 orders and 6 lines waiting.

## 03-Partial/03-Customers

3 saved. Orders still waiting for products and promotions.

## 03-Partial/04-Products

5 saved including 3 recovered. One order worth INR 700 now complete. 6 rows still waiting.

## 03-Partial/05-Promotions

7 saved including 6 recovered. No rows waiting. Newly completed sales INR 2,340.

## 03-Partial/06-Independent-marketing

3 saved independently. No orders required.

## 04-Identity/01-Originals

2 new master records saved.

## 04-Identity/02-Alternate-IDs

0 new rows. Entity matches show 1 email and phone match and 1 product spelling match.

## 04-Identity/03-Reuse-alias

1 saved, 1 linked reference, no waiting.

## 04-Identity/04-Lookalikes

2 new records saved. Different phone and model stay separate.

## 04-Identity/05-Conflicting-contact

0 saved, 1 conflicting identity quarantined.

## 05-Incremental/01-Baseline

3 saved at version 1.

## 05-Incremental/02-Identical-replay

0 new, 0 updated, 3 already integrated.

## 05-Incremental/03-Delta

1 new, 1 updated, 1 unchanged.

## 05-Incremental/04-Stale

0 saved, 1 stale version quarantined.

## 05-Incremental/05-Same-version-conflict

0 saved, 1 conflicting measurement quarantined.

## 05-Incremental/06-Bulk-10000

10,000 new rows. Five 2,000-row write batches.

## 05-Incremental/07-Replay-10000

10,000 unchanged. No new rows.

## 06-Learning/01-Baseline

3 saved. Schema v1.

## 06-Learning/02-Teach-rename

3 unchanged. Schema v2. Renamed spend to BudgetDraw using verified overlap.

## 06-Learning/03-Reuse

1 saved. Schema v2. Expand the mapping to see learned.

## 06-Learning/04-Added-field-and-format

1 saved. Schema v3. Detects added region_code and number to INR.

## 06-Learning/05-Removed-required

0 saved. Removed clicks detected. File quarantined. Accepted baseline remains v3.

## 06-Learning/06-Source-isolation

0 saved. Different filename has no memory of BudgetDraw. One file quarantined.

## 06-Learning/07-Suspend

0 saved. Incompatible values suspend the learned mapping.

## 06-Learning/08-Blocked-reuse

0 saved. Mapping remains suspended. One file quarantined.

## 06-Learning/09-Relearn

3 unchanged. Verified overlap restores mapping. Accepted schema v4.

## 06-Learning/10-Recovered

1 saved using learned mapping. Schema remains v4.
