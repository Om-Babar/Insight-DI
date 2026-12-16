import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app.integration import classify, integrate, standardize, validate

PROTOTYPE = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"


class MappingTests(unittest.TestCase):
    def test_unknown_and_ambiguous(self):
        with self.assertRaises(ValueError):
            classify(["id", "name"])
        with self.assertRaisesRegex(ValueError, "Multiple columns"):
            classify(["order_item_id", "order_id", "sku", "qty", "quantity",
                      "unit_price", "cost_price", "discount_pct", "final_price"])

    def test_semantic_suggestion(self):
        from app.source_schema import semantic_hint
        self.assertEqual(semantic_hint("client code", ["customer_id", "quantity", "order_id"]),
                         "customer_id")
        self.assertIsNone(semantic_hint("xyzzy", ["customer_id", "order_id"]))

    def test_auto_typo_and_type_guard(self):
        columns = ["line_id", "order_id", "sku", "quanity", "unit_price",
                   "cost_price", "discount_pct", "final_price"]
        data = pd.DataFrame([["L1","O1","P1","2","10","5","0","10"]], columns=columns)
        methods = {}
        self.assertEqual(classify(columns, data, methods)[1]["quanity"], "quantity")
        self.assertEqual(methods["quanity"], "spelling")
        data["quanity"] = "London"
        with self.assertRaises(ValueError):
            classify(columns, data)

    def test_unsafe_financial_aliases(self):
        columns = ["order_id","customer_id","order_date","order_status","channel",
                   "payment_method","refund_amount"]
        for label in ["revenue", "cost", "amount", "price", "value"]:
            with self.subTest(label=label), self.assertRaises(ValueError):
                classify(columns + [label])

    def test_competing_headers(self):
        from app.integration import SCHEMAS
        for extra in ["Shopper Identifier", "customer_id.1", "CustmerID"]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                classify(SCHEMAS["customers"] + [extra])

    def test_optional_and_leading_zeros(self):
        raw = pd.DataFrame([["001", "002", "31/12/2024", "canceled", "Web", "UPI", "INR 10", "0"]],
                           columns=["OrderID", "CustID", "purchase_dt", "status", "channel",
                                    "payment_method", "OrderValue", "refund"])
        result = standardize(raw, *classify(raw.columns))
        self.assertEqual(result.order_id[0], "001")
        self.assertTrue(result.promotion_id.isna().all() and result.return_date.isna().all())
        self.assertEqual(result.order_status[0], "Cancelled")
        self.assertEqual(result.order_date[0], pd.Timestamp("2024-12-31"))


@unittest.skipUnless(PROTOTYPE.is_dir(), "Requires generator prototype")
class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables, cls.report = integrate(PROTOTYPE)

    def test_renamed_snapshot(self):
        replacements = {
            "customer_id": "Shopper Identifier", "product_id": "Article Code",
            "order_id": "Invoice Identifier", "order_date": "Purchase Date",
            "quantity": "Quanity", "product_name": "Merchandise Name",
            "promotion_id": "Coupon Number", "competitor_price": "Rival Price",
            "opening_stock": "Beginning Balance", "spend": "Advertising Expenditure",
            "city": "Municipality", "discount_pct": "Discount Percentage",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in PROTOTYPE.glob("*.csv"):
                raw = pd.read_csv(path, dtype=str, keep_default_na=False)
                raw.rename(columns=replacements).iloc[:, ::-1].to_csv(root / path.name, index=False)
            actual, report = integrate(root)
            self.assertEqual(report["rows"], 35356)
            for name, expected in self.tables.items():
                pd.testing.assert_frame_equal(actual[name], expected)

    def test_mixed_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, path in enumerate(sorted(PROTOTYPE.glob("*.csv"))):
                raw = pd.read_csv(path, dtype=str, keep_default_na=False)
                raw = raw.rename(columns={"customer_id": "BuyerCode", "product_id": "SKU",
                                          "quantity": "Qty", "order_id": "Invoice No"})
                if index % 2:
                    raw.to_json(root / f"{index}.json", orient="records")
                else:
                    raw.to_csv(root / f"{index}.csv", index=False)
            actual, report = integrate(root)
            self.assertEqual(report["rows"], self.report["rows"])
            for name, expected in self.tables.items():
                pd.testing.assert_frame_equal(expected, actual[name])

    def test_crosswalk(self):
        from app.integration import resolve_ids, discover_links
        tables = self.tables.copy()
        orders = tables["orders"]
        first = orders.customer_id.iloc[0]
        tables["orders"] = orders.assign(customer_id=orders.customer_id.replace(first, "external"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crosswalk.csv"
            path.write_text(f"table,field,source_id,canonical_id\norders,customer_id,external,{first}\n")
            self.assertGreater(resolve_ids(tables, path), 0)
            pd.testing.assert_frame_equal(tables["orders"], orders)
            self.assertEqual(len(discover_links(tables)), 6)

    def test_corruption(self):
        for name, field, value, reason in [
            ("order_items", "product_id", "missing", "orphan"),
            ("orders", "total_amount", 99999999, "totals"),
            ("inventory", "closing_stock", 99999999, "balance"),
        ]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                validate({**self.tables, name: self.tables[name].assign(**{field: value})})

class SpreadsheetEdits(unittest.TestCase):
    def test_short_dates_currency_and_duplicate(self):
        orders = pd.DataFrame([
            ["01", "C", day, "Delivered", "Web", "UPI", "\u20b9700", "0"]
            for day in ("04-12-26", "04/12/26", "2026-12-04")
        ], columns=["Invoice No","BuyerCode","TransactionDate","order_status","channel",
                    "payment_method","total_amount","refund_amount"])
        orders["Invoice No"] = ["01","02","03"]
        result = standardize(orders, *classify(orders.columns))
        self.assertTrue(result.order_date.eq(pd.Timestamp("2026-12-04")).all())
        self.assertTrue(result.total_amount.eq(700).all())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orders.loc[1, "TransactionDate"] = "32-12-26"
            orders.to_csv(root / "orders.csv", index=False)
            from app.integration import SCHEMAS
            products = pd.DataFrame([["SKU1","Bag","Bags","Brand",50,100,5,1,4]] * 2,
                                    columns=SCHEMAS["products"])
            products.to_csv(root / "products.csv", index=False)
            with self.assertRaisesRegex(ValueError, "orders.csv: Invalid date.*TransactionDate, row 3.*products.csv: Duplicate primary key"):
                integrate(root)
