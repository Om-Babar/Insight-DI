"""Conservative listing identity and independent price comparison."""
import re
import unicodedata
from difflib import SequenceMatcher

FAMILIES = {
    "earbuds": "earbuds earbud tws airpods airdopes",
    "phone": "phone phones smartphone smartphones mobile iphone galaxy pixel",
    "headphones": "headphones headphone headset headsets",
    "laptop": "laptops laptop notebook macbook",
    "watch": "smartwatch watches watch",
    "speaker": "speaker speakers soundbar",
    "shoes": "shoes shoe sneakers sneaker",
    "television": "television tv televisions",
    "oil": "oil oils",
    "shampoo": "shampoo shampoos",
    "charger": "charger chargers",
}
GENERIC = set("the with and for in ear true wireless bluetooth wired new launch stereo mic sound gaming original series mobile".split())
GENERIC.update(" ".join(FAMILIES.values()).split())
GENERIC.difference_update({"iphone","galaxy","pixel","airpods","airdopes","macbook"})
MODIFIERS = set("pro plus ultra lite mini max se fe neo air prime premium classic sport active core edge standard deluxe refurbished renewed".split())
COLORS = set("black white grey red purple green pink silver gold blue yellow orange brown beige violet".split())


def tokens(value):
    s = unicodedata.normalize("NFKC", value or "").casefold().replace("+", " plus ").replace("gray","grey")
    s = re.sub(r"\bear[\s-]+buds?\b", "earbuds", s)
    s = re.sub(r"\bsmart[\s-]+(watch|phone)\b", r"smart\1", s)
    s = re.sub(r"\b(\d+)\s*(gb|tb|ml|kg|mah|mm|inch|pack|g|l)\b", r"\1\2", s)
    s = re.sub(r"\b([a-z]{1,4})[- ](\d{2,}[a-z]?)\b", lambda m: m[0] if m[1] in GENERIC else "".join(m.groups()), s)
    return re.findall(r"[^\W_]+", s)


def family(words):
    for kind, aliases in FAMILIES.items():
        if words.intersection(aliases.split()):
            return kind
    if any(w.endswith(("buds","pods")) for w in words):
        return "earbuds"


def compare(p, item):
    name, title = tokens(p.name.rsplit(" [",1)[0]), tokens(item["product_title"])
    brand = tokens(item.get("brand"))
    query = set(tokens(p.term))
    a, b = set(name), set(title)
    target, found = family(query) or family(a), family(b)
    accessories = {"cover","covers","protector","skin","sleeve","replacement","strap","earpads","tips"}
    if (b-a) & accessories or re.search(r"\b(case|charger|cable|stand|adapter) (for|compatible)|\bcompatible with\b", " ".join(title)):
        return None
    if "case" in b-a and "with" not in b and "charging" not in b:
        return None
    if target and found and target != found and not (target == "earbuds" and any(w.endswith(("pods","buds")) for w in b)):
        return None

    def identity(seq):
        return [w for w in seq if w not in GENERIC | MODIFIERS | COLORS
                and not re.fullmatch(r"\d+(gb|tb|ml|kg|mah|mm|inch|pack|g|l)", w)]

    base = name[len(brand):] if brand and name[:len(brand)] == brand else name
    model = identity(base)
    same_brand = bool(brand and name[:len(brand)] == brand)
    candidate = title[len(brand):] if brand and title[:len(brand)] == brand else title
    model_title = identity(candidate)
    shared = bool(model) and model_title[:len(model)] == model
    comparable = (target and target == found) or shared or bool((query-GENERIC-MODIFIERS-COLORS) & b)
    from app.semantic import similarity
    score = similarity(p.term, item["product_title"])
    semantic = score is not None and score >= 0.60
    if not comparable and not semantic and not (model and model_title and SequenceMatcher(None," ".join(model)," ".join(model_title)).ratio() >= .86):
        return None

    def variants(words):
        return {w for w in words if w in MODIFIERS | COLORS or re.fullmatch(r"\d+(gb|tb|ml|kg|mm|inch|pack|g|l)", w)}
    reason = "Related product or different model"
    exact = False
    if same_brand and shared and not ({"wired","wireless"} <= (a|b) and ("wired" in a) != ("wired" in b)):
        extra = model_title[len(model):]
        if variants(a) != variants(b):
            reason = "Variant differs or is missing"
        elif extra and not re.match(r"^(?:\d+hrs?|\d+h|playtime|anc|enc|battery|fast|noise|drivers|waterproof|ipx?\d+)$",extra[0]):
            reason = "Additional model details need verification"
        elif len(model) >= 2 or any(any(c.isdigit() for c in w) for w in model) or (a == b and len(model[0]) >= 4):
            exact = True
            reason = "Brand and model agree with no detected variant conflict"
        else:
            reason = "Insufficient model detail"
    elif not same_brand:
        reason = "Different or unconfirmed brand"
    if not comparable and semantic and not exact:
        reason = "Related meaning detected by MiniLM"
    band = "No reference price" if not p.price else (
        "Within range" if abs(item["price"]-p.price) <= p.price*p.tolerance/100 else "Outside range")
    return dict(match="Exact match" if exact else "Similar", price_band=band, reason=reason, similarity=score)
