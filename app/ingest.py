import json
from typing import Dict, Any, List, Tuple


# ==========================================================
# SOURCE DETECTION
# ==========================================================
def detect_source(payload: Dict[str, Any]) -> str:

    if isinstance(payload, dict):

        if payload.get("responses", {}).get("category", {}).get("response", {}).get("recommendations"):
            return "groupon"

        if payload.get("data", {}).get("attractionsProduct", {}).get("suggestionsV2", {}).get("products"):
            return "booking"
        
        if payload.get("pageData", {}).get("items"):
            return "headout"

    return "generic"


# ==========================================================
# LOAD JSON
# ==========================================================
def load_json_file(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ==========================================================
# SAFE STRING
# ==========================================================
def safe_str(value):
    if value is None:
        return None
    return str(value).strip()


# ==========================================================
# GROUPON PARSER
# ==========================================================
def parse_groupon(payload: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:

    recs = payload["responses"]["category"]["response"]["recommendations"]

    offers: List[Dict[str, Any]] = []

    for r in recs:

        a = r.get("attributes", {}) or {}

        title = safe_str(a.get("title_general") or a.get("gallery_title"))

        currency = safe_str(a.get("currency"))

        url = safe_str(a.get("url"))

        # Location Parsing
        location = None
        redemption_locations = a.get("redemptionLocations")
        
        if redemption_locations:
            # It could be a string containing JSON from a bad dump, or a parsed list
            if isinstance(redemption_locations, str):
                try:
                    redemption_locations = json.loads(redemption_locations)
                except Exception:
                    pass
                    
            if isinstance(redemption_locations, list) and redemption_locations:
                first_loc = redemption_locations[0]
                if isinstance(first_loc, dict):
                    # Priority extraction: city > streetAddress1 > country
                    for key in ["city", "streetAddress1", "country"]:
                        val = first_loc.get(key)
                        if val:
                            location = safe_str(val)
                            break
        
        # Fallback
        if not location:
            short_loc = a.get("redemption_locations_short")
            if isinstance(short_loc, str):
                try:
                    parsed_loc = json.loads(short_loc)
                    if isinstance(parsed_loc, list) and parsed_loc:
                        first_loc = parsed_loc[0]
                        if isinstance(first_loc, dict):
                            for key in ["city", "streetAddress1", "country"]:
                                val = first_loc.get(key)
                                if val:
                                    location = safe_str(val)
                                    break
                except Exception:
                    location = safe_str(short_loc)

        price_amount = None
        pa = a.get("price_array")
        if isinstance(pa, str):
            try:
                pa = json.loads(pa)
            except Exception:
                pass

        if isinstance(pa, list) and pa:
            try:
                price_amount = float(pa[0]) / 100.0
            except Exception:
                price_amount = None

        offers.append({
            "external_id": safe_str(r.get("itemId")),
            "raw_activity_name": title,
            "description": None,
            "price_amount": price_amount,
            "price_currency": currency,
            "duration_minutes": None,
            "location_text": location,
            "url": url,
        })

    return ("Groupon", offers)


# ==========================================================
# BOOKING PARSER
# ==========================================================
def parse_booking(payload: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:

    products = payload["data"]["attractionsProduct"]["suggestionsV2"]["products"]

    offers: List[Dict[str, Any]] = []

    for p in products:

        name = safe_str(p.get("name"))

        desc = safe_str(p.get("shortDescription") or p.get("description"))

        rp = p.get("representativePrice") or {}

        currency = safe_str(rp.get("currency"))

        price_amount = rp.get("publicAmount") or rp.get("chargeAmount")

        if price_amount is not None:
            try:
                price_amount = float(price_amount)
            except Exception:
                price_amount = None

        city = None
        country = None

        addr_list = (p.get("addresses") or {}).get("attraction") or []

        if addr_list:
            city = safe_str(addr_list[0].get("city"))
            country = safe_str(addr_list[0].get("country"))

        location_text = ", ".join([x for x in [city, country] if x])

        offers.append({
            "external_id": safe_str(p.get("id")),
            "raw_activity_name": name,
            "description": desc,
            "price_amount": price_amount,
            "price_currency": currency,
            "duration_minutes": None,
            "location_text": location_text or None,
            "url": None,
        })

    return ("Booking", offers)


# ==========================================================
# Headout PARSER
# ==========================================================
def parse_headout(payload: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:

    items = payload.get("pageData", {}).get("items", [])

    offers: List[Dict[str, Any]] = []

    for item in items:

        name = safe_str(item.get("title") or item.get("name"))

        desc = safe_str(item.get("subtext") or item.get("metaDescription"))

        sp = item.get("startingPrice") or {}

        currency = safe_str(sp.get("currency"))

        price_amount = sp.get("listingPrice") or sp.get("originalListingPrice")

        if price_amount is not None:
            try:
                price_amount = float(price_amount)
            except Exception:
                price_amount = None

        city = safe_str(item.get("cityCode"))

        offers.append({
            "external_id": safe_str(item.get("id")),
            "raw_activity_name": name,
            "description": desc,
            "price_amount": price_amount,
            "price_currency": currency,
            "duration_minutes": None,
            "location_text": city or None,
            "url": None,
        })

    return ("Headout", offers)


# ==========================================================
# GENERIC PARSER (ANY WEBSITE JSON)
# ==========================================================
def parse_generic(payload: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:

    offers: List[Dict[str, Any]] = []

    def scan(obj):

        if isinstance(obj, dict):

            name = (
                obj.get("name")
                or obj.get("title")
                or obj.get("activity_name")
                or obj.get("product_name")
            )

            if name is not None:

                name = safe_str(name)

                price = None
                currency = None

                if isinstance(obj.get("price"), dict):
                    price = obj["price"].get("amount")
                    currency = obj["price"].get("currency")

                elif isinstance(obj.get("price"), (int, float)):
                    price = obj.get("price")

                offers.append({
                    "external_id": safe_str(obj.get("id")),
                    "raw_activity_name": name,
                    "description": safe_str(obj.get("description")),
                    "price_amount": price,
                    "price_currency": safe_str(currency),
                    "duration_minutes": obj.get("duration"),
                    "location_text": safe_str(obj.get("location")),
                    "url": safe_str(obj.get("url")),
                })

            for v in obj.values():
                scan(v)

        elif isinstance(obj, list):

            for item in obj:
                scan(item)

    scan(payload)

    # remove invalid entries
    offers = [o for o in offers if o.get("raw_activity_name")]

    return ("Generic", offers)


# ==========================================================
# INGEST FILE
# ==========================================================
def ingest_file(path: str) -> Dict[str, Any]:

    payload = load_json_file(path)

    source_type = detect_source(payload)

    if source_type == "groupon":
        source_name, offers = parse_groupon(payload)

    elif source_type == "booking":
        source_name, offers = parse_booking(payload)
    
    elif source_type == "headout":
        source_name, offers = parse_headout(payload)

    else:
        source_name, offers = parse_generic(payload)

    return {
        "source_type": source_type,
        "source_name": source_name,
        "offers": offers,
    }