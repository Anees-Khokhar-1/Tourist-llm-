from typing import Dict, Any, List, Tuple
import re


CURRENCY_MAP = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "AED": "AED",
    "USD": "USD",
    "EUR": "EUR",
    "GBP": "GBP",
}


def normalize_currency(code: str | None) -> str | None:
    if not code:
        return None
    c = str(code).strip().upper()
    return CURRENCY_MAP.get(c, c)


def clean_offer(o: Dict[str, Any]) -> Dict[str, Any]:
    raw_name = (o.get("raw_activity_name") or "").strip()
    raw_name = re.sub(r"\s+", " ", raw_name)

    o["raw_activity_name"] = raw_name
    o["price_currency"] = normalize_currency(o.get("price_currency"))
    return o


def dedupe_offers(offers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for o in offers:
        key = (
            (o.get("external_id") or "").strip(),
            (o.get("raw_activity_name") or "").strip().lower(),
            str(o.get("price_amount") or ""),
            (o.get("price_currency") or ""),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(o)
    return out


def clean_offers(offers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cleaned = [clean_offer(dict(o)) for o in offers]
    return dedupe_offers(cleaned)