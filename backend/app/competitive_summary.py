"""Competitive explanations use calculated evidence only. No catalog text leaves the service."""
from collections import Counter
from pathlib import Path
from typing import Literal
import json
import os
import re
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from app.db.session import get_db
from app.watch import listing

router = APIRouter()


def facts(rows, basis, minimum, product=False):
    payload = dict(comparison="exact matches" if basis=="exact" else "similar products within price range",
                   minimum_gross_margin_pct=minimum)
    seen = {}
    for row in rows:
        for item in row["offers"]:
            if basis == "exact":
                if item["match"] != "Exact match":
                    continue
            elif item["match"] != "Similar" or item["price_band"] != "Within range":
                continue
            key = (item["platform"], item.get("listing_id") or item["product_url"])
            if key not in seen or seen[key]["scraped_at"] < item["scraped_at"]:
                seen[key] = item
    for field in ("change", "discount_change"):
        values = [o[field] for o in seen.values() if o[field] is not None]
        payload[field] = dict(paired_listings=len(values), up=sum(v>0 for v in values),
                              down=sum(v<0 for v in values), unchanged=values.count(0))
    if product:
        row = rows[0]
        advice = row["pricing"][basis]
        payload.update(selling_price_inr=row["price"], pricing=advice,
                       market=row["analysis"][basis])
        local = advice["reason"]
        if advice["suggested"] is not None:
            local += f" Suggested price INR {advice['suggested']:,.2f} gives a gross margin of {advice['margin']}%."
        if advice["opportunity"]:
            local += " " + advice["opportunity"]
    else:
        positions = Counter((r["analysis"][basis] or {}).get("position","No benchmark") for r in rows)
        actions = Counter(r["pricing"][basis]["action"] for r in rows)
        payload.update(watched=len(rows),positions=positions,actions=actions,
                       market_alerts=sum(bool(r["pricing"][basis]["opportunity"]) for r in rows))
        local = (f"{len(rows)-positions['No benchmark']} of {len(rows)} products have a benchmark. "
                 f"{positions['Above']} are above the median band, {positions['Aligned']} aligned and "
                 f"{positions['Below']} below. {actions['Protect margin']} need a margin review.")
    for field, label in (("change", "Prices"), ("discount_change", "Discounts")):
        stats = payload[field]
        if stats["paired_listings"]:
            local += f" {label} across paired listings showed {stats['up']} increases, {stats['down']} decreases and {stats['unchanged']} unchanged."
        else:
            local += f" {label} need repeat readings to establish movement."
    return payload, local


def summarize(payload, local):
    fallback = {"source":"Calculated summary","text":local}
    try:
        path = Path("/run/insightdi/groq.key")
        key = path.read_text().strip() if path.is_file() else os.getenv("GROQ_API_KEY")
        if not key:
            return fallback
        instructions = """Explain this competitive pricing evidence to a business owner in 2 or 3 short plain English sentences.
Use only supplied figures and decisions. No markdown. Use INR. No predictions or promised outcomes.
Distinguish similar alternatives from exact matches. Market positions compare the owner's price with the median
of available offers using a 5% band. Pricing uses only offers from the last 48 hours.
For a product, explain the action and why, quoting suggested price and gross margin if provided.
Floor is the minimum safe price, delta is change in gross profit per unit. Do not recommend any other price.
For a watchlist, prioritize coverage, risks and actions. Position counts and action counts overlap.
Change counts are price movements, discount_change counts are discount movements, both versus previous readings.
Zero paired listings means no trend evidence. If evidence is missing, say so. Do not infer causes."""
        evidence = payload
        if "watched" in payload:
            evidence = dict(comparison=payload["comparison"],
                            available_actions=[k for k,v in payload["actions"].items() if v])
            instructions = """Write two short sentences for the owner of this portfolio of products.
The dashboard already shows the exact counts and changes. Explain which existing actions to review first and why.
Use only available actions. Never discuss counts, proportions, rankings by size or prevalence. Prioritize protecting margin when available. Use plain language without numbers, markdown, forecasts or individual prices.
Treat missing benchmarks as insufficient evidence. Never infer stability from absent observations.
Do not discuss a single product or recommend applying changes automatically."""
        response = httpx.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":"Bearer "+key}, timeout=22,
            json={"model":os.getenv("GROQ_MODEL","openai/gpt-oss-120b"),
                  "temperature":0,"reasoning_effort":"low","max_completion_tokens":1024,
                  "messages":[{"role":"system","content":instructions},
                              {"role":"user","content":json.dumps(evidence)}]})
        response.raise_for_status()
        choice = response.json()["choices"][0]
        if choice.get("finish_reason") != "stop":
            return fallback
        answer = choice["message"]["content"].strip()
        # Reject invented figures and partially generated responses.
        def numbers(s):
            return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))}
        allowed = numbers(json.dumps(payload).replace(",", " ")) | {5,48}
        if "watched" in payload:
            if re.search(r"largest|majority|most common|biggest|smallest",answer,re.I):
                return fallback
            allowed = set()
        if answer and numbers(answer) <= allowed:
            return {"source":"Groq","text":answer}
    except (OSError,httpx.HTTPError,ValueError,KeyError,IndexError,AttributeError,TypeError):
        pass
    return fallback


@router.post("/explanation")
def explain(basis: Literal["exact","similar"]="similar", minimum:int=Query(20,ge=0,le=90),
            product_id:int | None=None, db=Depends(get_db)):
    rows = listing(db,minimum)
    if product_id is not None:
        rows = [r for r in rows if r["id"] == product_id]
    if not rows:
        raise HTTPException(404,"No watchlist data available.")
    payload, local = facts(rows,basis,minimum,product_id is not None)
    db.rollback()
    result = summarize(payload,local)
    if result["source"] == "Groq":
        result["evidence"] = local
    return result
