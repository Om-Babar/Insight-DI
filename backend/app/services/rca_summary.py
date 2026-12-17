"""Generate store-wide commentary from aggregate evidence only."""
import json
import os
from pathlib import Path
import re

import httpx

PROMPT = """Write plain English for a shop owner. Return only JSON with keys business, model, actions.
business is one short sentence ONLY about the leading business change versus typical matching weekdays.
Do not discuss seasonal expectations, overall gaps or forecasts. Do not suggest pricing changes.
model is one short sentence about the leading SHAP signal relative to the separate model baseline.
Explain retained price mix as average catalogue price of items customers kept.
SHAP shows associations only. Never combine these two breakdowns or claim proven causes.
actions is an array of two specific checks the owner can perform based on these signals.
No invented facts, numbers, markdown, predictions or promises. Figures are displayed separately."""


def summarize(report):
    r, model = report["reasons"], report["model"]
    factors = [f for f in r["factors"] if not f["name"].startswith("Weekday")]
    change = r["actual"] - r["expected"]
    if not factors or not model or not model["factors"]:
        raise ValueError("Business and model evidence required.")
    lead = next((f for f in factors if f["impact"]*change > 0), factors[0])
    signal = model["factors"][0]
    gap = report["adjustment"]
    dominates = gap*change > 0 and abs(gap)>abs(change)/2
    prefix = ("Most of the gap reflects the difference between the seasonal expectation and typical weekday sales. "
              if dominates else "")
    evidence = dict(
                    leading_business_factor=lead, other_measured_changes=[f for f in factors if f!=lead],
                    shap_relative_to_model_baseline=model["factors"][:3])
    local = dict(source="Calculated summary", business=(
        "The seasonal expectation accounts for most of the gap. " if dominates else "")+
        f"{lead['name']} moved from {lead['before']:,.2f} to {lead['after']:,.2f} compared with similar weekdays.",
        model=f"The strongest model signal was {signal['name']}. This is an association.",
        actions=[f"Compare {lead['name'].lower()} by sales channel with earlier matching weekdays.",
                 f"Check which product categories account for the change in {signal['name']}."])
    try:
        path = Path("/run/insightdi/groq.key")
        key = path.read_text().strip() if path.is_file() else os.getenv("GROQ_API_KEY")
        if not key:
            return local
        res = httpx.post("https://api.groq.com/openai/v1/chat/completions", timeout=20,
            headers={"Authorization":f"Bearer {key}"},
            json={"model":os.getenv("GROQ_MODEL","openai/gpt-oss-120b"),"temperature":0,
                  "max_completion_tokens":1500,"reasoning_effort":"low",
                  "response_format":{"type":"json_object"},
                  "messages":[{"role":"system","content":PROMPT},
                              {"role":"user","content":json.dumps(evidence)}]})
        res.raise_for_status()
        choice = res.json()["choices"][0]
        if choice["finish_reason"] != "stop":
            return local
        out = json.loads(choice["message"]["content"])
        actions = out["actions"]
        if not isinstance(actions,list) or len(actions)!=2:
            return local
        for line in [out["business"],out["model"],*actions]:
            if not isinstance(line,str) or not line.strip() or len(line)>450 or re.search(r"\d|https?://",line):
                return local
        return dict(source="Groq",business=prefix+out["business"],model=out["model"],actions=actions)
    except (OSError,httpx.HTTPError,KeyError,ValueError,TypeError,IndexError):
        return local
