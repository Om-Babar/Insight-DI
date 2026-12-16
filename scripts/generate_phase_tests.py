"""Generate standalone phase tests from the pristine sample archive."""
import csv, io, json, zipfile, sys
from datetime import date, timedelta
from pathlib import Path
from copy import deepcopy

root = Path(sys.argv[1] if len(sys.argv)>1 else "Pipeline-Tests")
run = sys.argv[2] if len(sys.argv)>2 else "LAB61"
root.mkdir(exist_ok=False)
with zipfile.ZipFile("Business-Snapshot.zip") as z:
    base = {Path(n).stem:list(csv.DictReader(io.StringIO(z.read(n).decode()))) for n in z.namelist()}
cases=[]
def sample(tag):
    key=run+tag
    return json.loads(json.dumps(base).replace("TEST26",key).replace("Demo Studio",key).replace("Demo Search",key).replace("Demo Market",key))
def send(folder,files,expect):
    d=root/folder
    d.mkdir(parents=True)
    for name,rows in files.items():
        path=d/name
        if path.suffix==".json":
            path.write_text(json.dumps(rows,indent=2),encoding="utf8")
        else:
            with path.with_suffix(".csv").open("w",newline="",encoding="utf-8-sig") as f:
                w=csv.DictWriter(f,fieldnames=rows[0])
                w.writeheader()
                w.writerows(rows)
    cases.append((folder,expect))
def rename(rows,fields):
    return [{fields.get(k,k):v for k,v in r.items()} for r in rows]

s=sample("A")
s["orders"][0]["total_amount"]="\u20b9700"
s["orders"][1]["TransactionDate"]="05-12-26"
s["customers"].append(s["customers"][0])
send("01-Recovery/01-Clean-and-deduplicate",s,"30 saved, 1 identical duplicate skipped. Sales INR 3,040.")
s=sample("B")
s["customers"][0]["registration_date"]="32-13-2026"
send("01-Recovery/02-Invalid-date",{"lab_bad_date":s["customers"]},"2 saved, 1 quarantined for invalid registration date.")
s=sample("C")
s["order_items"][0]["Qty"]="-2"
send("01-Recovery/03-Broken-order",s,"27 saved, 3 quarantined (one order and both lines). Sales INR 2,340.")
s=sample("D")
s["inventory"][0]["closing_stock"]="900"
send("01-Recovery/04-Stock-balance",{"products":s["products"],"inventory":s["inventory"]},"7 saved, 1 inventory row quarantined.")
s=sample("E")
aliases={"BuyerCode":"Shopper Identifier","SKU":"Article Code","Invoice No":"Invoice Identifier","Qty":"Quanity","spend":"Advertising Expenditure","city":"Municipality"}
send("02-Schema-matching/01-Mixed-headers",{("lab_"+n+(".json" if n in ["marketing","customers"] else "")):rename(r,aliases) for n,r in s.items()},"30 saved, 6 relationships, INR 3,040. Expand lab_order_items to see Quanity mapped to quantity by spelling.")
send("02-Schema-matching/02-Ambiguous-amount",{"ambiguous_orders":rename(s["orders"],{"total_amount":"Revenue"})},"0 saved. One unsupported file quarantined, counted as 1 rather than 3 rows.")
send("02-Schema-matching/03-Competing-columns",{"competing_customers":[dict(r,customer_id=r["BuyerCode"]) for r in s["customers"]]},"0 saved. One file quarantined because two headers target customer_id.")
s=sample("F")
for step,keys,expect in [
("01-Orders",["orders"],"0 saved, 3 orders waiting."),
("02-Items",["order_items"],"0 saved, 3 orders and 6 lines waiting."),
("03-Customers",["customers"],"3 saved. Orders still waiting for products and promotions."),
("04-Products",["products"],"5 saved including 3 recovered. One order worth INR 700 now complete. 6 rows still waiting."),
("05-Promotions",["promotions"],"7 saved including 6 recovered. No rows waiting. Newly completed sales INR 2,340."),
("06-Independent-marketing",["marketing"],"3 saved independently. No orders required.")]:
    send("03-Partial/"+step,{k:s[k] for k in keys},expect)
s=sample("G")
c=dict(s["customers"][0],email=run.lower()+"@example.invalid",phone="+91 98765 43210")
p=dict(s["products"][0],product_name="Professional Wireless Headphones 200")
send("04-Identity/01-Originals",{"lab_people":[c],"lab_catalog":[p]},"2 new master records saved.")
c2=dict(c,BuyerCode=run+"-SHOPPER",email=c["email"].upper(),phone="+919876543210")
p2=dict(p,SKU=run+"-SHOPSKU",product_name="Professional Wireless Headphnes 200")
send("04-Identity/02-Alternate-IDs",{"lab_people":[c2],"lab_catalog":[p2]},"0 new rows. Entity matches show 1 email and phone match and 1 product spelling match.")
send("04-Identity/03-Reuse-alias",{"lab_stock":[dict(s["inventory"][0],SKU=p2["SKU"])]},"1 saved, 1 linked reference, no waiting.")
send("04-Identity/04-Lookalikes",{"lab_people":[dict(c2,BuyerCode=run+"-OTHER",phone="+919877777777")],"lab_catalog":[dict(p,SKU=run+"-OTHER",product_name="Professional Wireless Headphones 201")]},"2 new records saved. Different phone and model stay separate.")
send("04-Identity/05-Conflicting-contact",{"lab_people":[dict(c2,phone="+919879999999")]},"0 saved, 1 conflicting identity quarantined.")
m=[dict(r,source_version=1) for r in sample("H")["marketing"]]
def inc(folder,rows,expect):send("05-Incremental/"+folder,{"lab_versions":rows},expect)
inc("01-Baseline",m,"3 saved at version 1.")
inc("02-Identical-replay",m,"0 new, 0 updated, 3 already integrated.")
v2=[dict(m[0],spend=175,source_version=2),m[1],dict(m[2],marketing_id=run+"-M4",date="2026-12-07")]
inc("03-Delta",v2,"1 new, 1 updated, 1 unchanged.")
inc("04-Stale",[m[0]],"0 saved, 1 stale version quarantined.")
inc("05-Same-version-conflict",[dict(v2[0],spend=999)],"0 saved, 1 conflicting measurement quarantined.")
bulk=[dict(m[0],marketing_id=run+"-B"+str(i),channel=run+" Bulk "+str(i%100),date=str(date(2025,1,1)+timedelta(days=i//100))) for i in range(10000)]
send("05-Incremental/06-Bulk-10000",{"lab_bulk":bulk},"10,000 new rows. Five 2,000-row write batches.")
send("05-Incremental/07-Replay-10000",{"lab_bulk":bulk},"10,000 unchanged. No new rows.")
m=[dict(r,spend=str(110+i*17)) for i,r in enumerate(sample("J")["marketing"])]
def learn(folder,rows,expect,name="lab_learning"):send("06-Learning/"+folder,{name:rows},expect)
learn("01-Baseline",m,"3 saved. Schema v1.")
ren=rename(m,{"spend":"BudgetDraw"})
learn("02-Teach-rename",ren,"3 unchanged. Schema v2. Renamed spend to BudgetDraw using verified overlap.")
def more(i):return dict(ren[0],marketing_id=run+"-J"+str(i),date="2026-12-"+str(i),BudgetDraw=str(i*10))
learn("03-Reuse",[more(10)],"1 saved. Schema v2. Expand the mapping to see learned.")
learn("04-Added-field-and-format",[dict(more(11),BudgetDraw="INR 110",region_code="West")],"1 saved. Schema v3. Detects added region_code and number to INR.")
learn("05-Removed-required",[{k:v for k,v in more(12).items() if k!="clicks"}],"0 saved. Removed clicks detected. File quarantined. Accepted baseline remains v3.")
learn("06-Source-isolation",[more(13)],"0 saved. Different filename has no memory of BudgetDraw. One file quarantined.","lab_unrelated")
learn("07-Suspend",[dict(more(14),BudgetDraw="not-a-number")],"0 saved. Incompatible values suspend the learned mapping.")
learn("08-Blocked-reuse",[more(15)],"0 saved. Mapping remains suspended. One file quarantined.")
learn("09-Relearn",ren,"3 unchanged. Verified overlap restores mapping. Accepted schema v4.")
learn("10-Recovered",[more(16)],"1 saved using learned mapping. Schema remains v4.")
guide=["# InsightDI manual tests","", "Open http://localhost:5173/data-sources and leave Source label empty. Use a clean test database or a fresh ID prefix. These tests write data. Do not run on production.","","Run phases in any order, but run every numbered step within a phase once, in sequence. Drop the individual step folder on the dashed box or use Select folder and integrate. Wait for the result before the next step. Do not upload this guide, the ZIP or a phase folder. Keep filenames unchanged.","","Saved counts include recovered rows. Sales refer to that import. Pending counts assume no unrelated backlog. Warnings from missing inventory context can appear. For failed schema cases the quarantine count is one file. Compare the results below after each upload. Preview alone does not advance state.",""]
for case,expected in cases:
    guide.extend(["## "+case,"",expected,""])
(root/"START-HERE.md").write_text("\n".join(guide),encoding="utf8")
print(len(cases))
