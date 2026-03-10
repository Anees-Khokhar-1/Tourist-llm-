from typing import Dict, Any, List
from rapidfuzz import fuzz
from app.config import settings


def normalize_name(name: str) -> str:
    n = (name or "").lower().strip()
    # remove common noise words
    for w in ["tour", "tickets", "ticket", "experience", "admission", "entry", "pass"]:
        n = n.replace(w, " ")
    n = " ".join(n.split())
    return n


def cluster_offers(offers: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    clusters: List[List[Dict[str, Any]]] = []
    reps: List[str] = []

    for o in offers:
        n = normalize_name(o.get("raw_activity_name", ""))
        if not n:
            clusters.append([o])
            reps.append("")
            continue

        placed = False
        for i, rep in enumerate(reps):
            if not rep:
                continue
            score = fuzz.token_sort_ratio(n, rep) / 100.0
            if score >= settings.canonical_fuzzy_threshold:
                clusters[i].append(o)
                placed = True
                break

        if not placed:
            clusters.append([o])
            reps.append(n)

    return clusters


def build_cluster_payload(cluster: List[Dict[str, Any]]) -> Dict[str, Any]:
    names = [c.get("raw_activity_name") for c in cluster if c.get("raw_activity_name")]
    descs = [c.get("description") for c in cluster if c.get("description")]
    locs = list({c.get("location_text") for c in cluster if c.get("location_text")})
    currency = next((c.get("price_currency") for c in cluster if c.get("price_currency")), None)

    return {
        "activity_names": names[:20],
        "descriptions": descs[:10],
        "locations": locs[:10],
        "currency": currency,
    }