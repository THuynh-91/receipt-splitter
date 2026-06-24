"""Pure helper functions for the Bill Splitter app.

These functions contain the receipt-parsing / item-processing logic and have
no dependency on Streamlit, OCR backends, or any external API. Keeping them
isolated makes the behaviour easy to unit test and reuse across the two app
front-ends (bill_splitter.py and bill_splitter_v2.py).
"""

import json
import re


def extract_json_object(response_text):
    """Pull a JSON object out of a model response.

    Models often wrap JSON in markdown code fences or surround it with prose.
    This strips fences and slices from the first ``{`` to the last ``}``.

    Returns the cleaned JSON substring (which may still be invalid JSON; the
    caller is responsible for ``json.loads`` + error handling).
    """
    if response_text is None:
        return ""

    text = str(response_text).strip()

    # Remove markdown code fences if present.
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            candidate = part.strip()
            if candidate.startswith("{") or candidate.startswith("json"):
                text = candidate.replace("json", "", 1).strip()
                break

    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]
    return text


def detect_quantity_from_name(name):
    """Best-effort extraction of a quantity prefix/suffix from an item name.

    Recognises patterns like ``"3 Burger"``, ``"3x Burger"`` and ``"Burger x2"``.
    Returns an int quantity (>= 1).
    """
    if not name:
        return 1
    match = re.match(r'^(\d+)\s*x?\s+', name)
    if not match:
        match = re.search(r'\s*x\s*(\d+)$', name)
    if match:
        try:
            qty = int(match.group(1))
            return qty if qty >= 1 else 1
        except (ValueError, TypeError):
            return 1
    return 1


def clean_item_name(name):
    """Strip quantity indicators ("3 ", "3x", "x2") from an item name."""
    if not name:
        return ""
    cleaned = name
    cleaned = re.sub(r'^\d+\s*x?\s*', '', cleaned)   # "3 Burger" / "3x Burger"
    cleaned = re.sub(r'\s*x\s*\d+$', '', cleaned)    # "Burger x 3"
    cleaned = re.sub(r'^\d+\s+', '', cleaned)        # "3 Burger"
    return cleaned.strip()


def _coerce_float(value, default=0.0):
    try:
        result = float(value)
    except (ValueError, TypeError):
        return default
    # Guard against NaN / inf which break downstream math and JSON.
    if result != result or result in (float("inf"), float("-inf")):
        return default
    return result


def _coerce_int(value, default=1):
    try:
        return int(value)
    except (ValueError, TypeError):
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return default


def parse_receipt_data(data, detect_from_name=True):
    """Turn raw parsed model output into a flat list of ``{name, price}`` items.

    ``data`` is the dict produced by ``json.loads`` of a model response. Items
    with quantity > 1 are split into individual unit-priced entries.

    Returns ``(items, receipt_total)``.

    Raises ``ValueError`` if ``data`` is not a mapping with an ``items`` list.
    """
    if not isinstance(data, dict):
        raise ValueError("Parsed receipt data must be a JSON object.")

    raw_items = data.get("items", [])
    if not isinstance(raw_items, list):
        raise ValueError("'items' must be a list.")

    receipt_total = _coerce_float(data.get("subtotal", data.get("total", 0)))

    items = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        item_name = raw.get("name", "Unknown Item")
        if item_name is None or str(item_name).strip() == "":
            item_name = "Unknown Item"
        total_price = _coerce_float(raw.get("price", 0))
        quantity = _coerce_int(raw.get("quantity", 1), default=1)
        if quantity < 1:
            quantity = 1

        # Fallback: try to recover a quantity the model may have missed.
        if quantity == 1 and detect_from_name:
            quantity = detect_quantity_from_name(item_name)

        if quantity > 1 and total_price > 0:
            price_per_item = round(total_price / quantity, 2)
            clean = clean_item_name(item_name)
            for _ in range(quantity):
                items.append({"name": clean, "price": price_per_item})
        else:
            items.append({"name": str(item_name), "price": total_price})

    return items, receipt_total


def fill_missing_prices(items, receipt_total):
    """Distribute a known receipt total across items that have no price.

    Mutates and returns ``items``. Prices that are 0 are treated as missing and
    share the remaining amount (``receipt_total`` minus the sum of known prices)
    evenly. No-ops when there is nothing to fill or no total to work with.
    """
    if not items or receipt_total <= 0:
        return items

    no_price = [it for it in items if _coerce_float(it.get("price", 0)) == 0]
    with_price = [it for it in items if _coerce_float(it.get("price", 0)) > 0]
    if not no_price:
        return items

    sum_known = sum(_coerce_float(it["price"]) for it in with_price)
    remaining = receipt_total - sum_known
    if remaining <= 0:
        return items

    per_unknown = round(remaining / len(no_price), 2)
    for it in no_price:
        it["price"] = per_unknown
    return items


def parse_receipt_json(response_text, detect_from_name=True):
    """Convenience wrapper: extract JSON, parse it, and fill missing prices.

    Returns ``(items, receipt_total)``. Raises ``ValueError`` on invalid JSON
    or unexpected structure.
    """
    cleaned = extract_json_object(response_text)
    try:
        data = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("Model response did not contain valid JSON.") from exc
    items, total = parse_receipt_data(data, detect_from_name=detect_from_name)
    items = fill_missing_prices(items, total)
    return items, total
