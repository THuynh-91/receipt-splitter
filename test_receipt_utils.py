"""Unit tests for the pure receipt-parsing helpers in receipt_utils.

These cover the JSON-extraction, quantity detection, name cleaning, item
parsing, and missing-price-fill logic. No external services are touched.
"""

import json

import pytest

from receipt_utils import (
    extract_json_object,
    detect_quantity_from_name,
    clean_item_name,
    parse_receipt_data,
    fill_missing_prices,
    parse_receipt_json,
    round_currency,
    MAX_QUANTITY,
)


# ---- extract_json_object ----

def test_extract_plain_json():
    assert extract_json_object('{"a": 1}') == '{"a": 1}'


def test_extract_strips_markdown_fence():
    raw = "```json\n{\"items\": []}\n```"
    assert extract_json_object(raw) == '{"items": []}'


def test_extract_strips_surrounding_prose():
    raw = 'Here is your data: {"items": [1]} thanks!'
    assert extract_json_object(raw) == '{"items": [1]}'


def test_extract_handles_none():
    assert extract_json_object(None) == ""


# ---- detect_quantity_from_name ----

@pytest.mark.parametrize("name,expected", [
    ("3 Burger", 3),
    ("3x Burger", 3),
    ("Burger x2", 2),
    ("Burger x 4", 4),
    ("Salad", 1),
    ("", 1),
    (None, 1),
])
def test_detect_quantity(name, expected):
    assert detect_quantity_from_name(name) == expected


# ---- clean_item_name ----

@pytest.mark.parametrize("name,expected", [
    ("3 Burger", "Burger"),
    ("3x Burger", "Burger"),
    ("Burger x2", "Burger"),
    ("Masamune Burger", "Masamune Burger"),
    ("", ""),
])
def test_clean_item_name(name, expected):
    assert clean_item_name(name) == expected


# ---- parse_receipt_data ----

def test_parse_splits_by_quantity():
    data = {"items": [{"name": "3 Burger", "price": 60.0, "quantity": 3}], "subtotal": 60.0}
    items, total = parse_receipt_data(data)
    assert total == 60.0
    assert len(items) == 3
    assert all(it["name"] == "Burger" for it in items)
    assert all(it["price"] == 20.0 for it in items)


def test_parse_quantity_one_kept_as_is():
    data = {"items": [{"name": "Salad", "price": 12.0, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "Salad", "price": 12.0}]


def test_parse_recovers_quantity_from_name():
    data = {"items": [{"name": "Coke x2", "price": 8.0}]}  # model omitted quantity
    items, _ = parse_receipt_data(data)
    assert len(items) == 2
    assert all(it["price"] == 4.0 for it in items)


def test_parse_uses_total_when_no_subtotal():
    data = {"items": [], "total": 25.0}
    _, total = parse_receipt_data(data)
    assert total == 25.0


def test_parse_skips_non_dict_items():
    data = {"items": [{"name": "A", "price": 5, "quantity": 1}, "garbage", 42]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "A", "price": 5.0}]


def test_parse_handles_bad_price_and_quantity():
    data = {"items": [{"name": "X", "price": "abc", "quantity": "xyz"}]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "X", "price": 0.0}]


def test_parse_missing_name_defaults():
    data = {"items": [{"price": 3.0, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items[0]["name"] == "Unknown Item"


def test_parse_rejects_non_dict():
    with pytest.raises(ValueError):
        parse_receipt_data([1, 2, 3])


def test_parse_rejects_bad_items_type():
    with pytest.raises(ValueError):
        parse_receipt_data({"items": "not a list"})


# ---- fill_missing_prices ----

def test_fill_missing_prices_distributes_remainder():
    items = [{"name": "A", "price": 10.0}, {"name": "B", "price": 0.0}, {"name": "C", "price": 0.0}]
    fill_missing_prices(items, receipt_total=30.0)
    # remaining = 30 - 10 = 20, split across 2 -> 10 each
    assert items[1]["price"] == 10.0
    assert items[2]["price"] == 10.0


def test_fill_missing_prices_noop_without_total():
    items = [{"name": "A", "price": 0.0}]
    fill_missing_prices(items, receipt_total=0)
    assert items[0]["price"] == 0.0


def test_fill_missing_prices_noop_when_all_priced():
    items = [{"name": "A", "price": 5.0}]
    fill_missing_prices(items, receipt_total=100.0)
    assert items[0]["price"] == 5.0


# ---- parse_receipt_json (end to end on a string) ----

def test_parse_receipt_json_full_flow():
    raw = "```json\n" + json.dumps({
        "items": [{"name": "2x Fries", "price": 10.0}],
        "subtotal": 10.0,
    }) + "\n```"
    items, total = parse_receipt_json(raw)
    assert total == 10.0
    assert len(items) == 2
    assert all(it["price"] == 5.0 for it in items)


def test_parse_receipt_json_invalid_raises_valueerror():
    with pytest.raises(ValueError):
        parse_receipt_json("this is not json at all")


# ---- round_currency ----

@pytest.mark.parametrize("value,expected", [
    (3.3300000000000005, 3.33),
    (10.0 / 3, 3.33),
    (5, 5.0),
    ("2.5", 2.5),
    ("garbage", 0.0),
    (None, 0.0),
    (float("nan"), 0.0),
    (float("inf"), 0.0),
])
def test_round_currency(value, expected):
    assert round_currency(value) == expected


def test_round_currency_custom_default():
    assert round_currency("nope", default=1.0) == 1.0


# ---- extract_json_object (extra robustness) ----

def test_extract_fence_with_uppercase_lang_tag():
    raw = "```JSON\n{\"items\": []}\n```"
    assert extract_json_object(raw) == '{"items": []}'


def test_extract_fence_with_leading_whitespace():
    raw = "   ```json   \n   {\"a\": 1}   \n```   "
    assert extract_json_object(raw) == '{"a": 1}'


def test_extract_multiple_fences_picks_json_block():
    raw = (
        "Some prose.\n"
        "```python\nprint('hi')\n```\n"
        "Then the data:\n"
        "```json\n{\"items\": [1]}\n```\n"
        "Bye!"
    )
    assert extract_json_object(raw) == '{"items": [1]}'


def test_extract_no_json_present_returns_text():
    # No braces at all -> returns the (fence-stripped) text, never raises.
    result = extract_json_object("no json here, just words")
    assert isinstance(result, str)
    assert "{" not in result


def test_extract_empty_string():
    assert extract_json_object("") == ""


def test_extract_only_fences_no_object():
    raw = "```\nnot json\n```"
    result = extract_json_object(raw)
    assert isinstance(result, str)
    assert "{" not in result


def test_extract_non_string_input_does_not_raise():
    # An int gets stringified; no braces -> sensible string, no exception.
    assert extract_json_object(12345) == "12345"


def test_extract_object_with_nested_braces():
    raw = 'prefix {"a": {"b": 1}} suffix'
    assert extract_json_object(raw) == '{"a": {"b": 1}}'


# ---- parse_receipt_data: negative price clamping ----

def test_parse_negative_price_clamped_to_zero():
    data = {"items": [{"name": "Refund", "price": -5.0, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "Refund", "price": 0.0}]


def test_parse_negative_subtotal_clamped_to_zero():
    data = {"items": [], "subtotal": -50.0}
    _, total = parse_receipt_data(data)
    assert total == 0.0


def test_parse_negative_price_with_quantity_not_split():
    # Negative price clamps to 0, so it is not split (needs price > 0).
    data = {"items": [{"name": "Weird", "price": -10.0, "quantity": 3}]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "Weird", "price": 0.0}]


# ---- parse_receipt_data: quantity cap ----

def test_parse_quantity_capped_at_max():
    data = {"items": [{"name": "Spam", "price": 100.0, "quantity": 99999}],
            "subtotal": 100.0}
    items, _ = parse_receipt_data(data)
    assert len(items) == MAX_QUANTITY


def test_parse_quantity_from_name_capped():
    data = {"items": [{"name": "12345 Widget", "price": 100.0}]}
    items, _ = parse_receipt_data(data)
    assert len(items) == MAX_QUANTITY


def test_parse_quantity_at_cap_boundary():
    data = {"items": [{"name": "Thing", "price": 200.0, "quantity": MAX_QUANTITY}],
            "subtotal": 200.0}
    items, _ = parse_receipt_data(data)
    assert len(items) == MAX_QUANTITY
    assert all(it["price"] == 2.0 for it in items)


# ---- parse_receipt_data: NaN / inf handling ----

def test_parse_inf_price_coerced_to_zero():
    # JSON itself can't hold inf, but Python objects can reach this function.
    data = {"items": [{"name": "Bad", "price": float("inf"), "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items == [{"name": "Bad", "price": 0.0}]


def test_parse_nan_quantity_defaults_to_one():
    data = {"items": [{"name": "Y", "price": 5.0, "quantity": float("nan")}]}
    items, _ = parse_receipt_data(data)
    # NaN quantity can't be coerced to a real count -> treated as single item.
    assert len(items) == 1
    assert items[0]["price"] == 5.0


# ---- parse_receipt_data: name handling ----

def test_parse_whitespace_only_name_defaults():
    data = {"items": [{"name": "   ", "price": 3.0, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items[0]["name"] == "Unknown Item"


def test_parse_none_name_defaults():
    data = {"items": [{"name": None, "price": 3.0, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items[0]["name"] == "Unknown Item"


def test_parse_empty_items_returns_empty():
    items, total = parse_receipt_data({"items": []})
    assert items == []
    assert total == 0.0


def test_parse_missing_items_key_returns_empty():
    items, _ = parse_receipt_data({"subtotal": 10.0})
    assert items == []


# ---- parse_receipt_data: rounding ----

def test_parse_rounding_split_sums_close_to_total():
    # 10.0 / 3 = 3.33 each; 3 * 3.33 = 9.99, within a cent of the total.
    data = {"items": [{"name": "Wing", "price": 10.0, "quantity": 3}],
            "subtotal": 10.0}
    items, total = parse_receipt_data(data)
    assert len(items) == 3
    assert all(it["price"] == 3.33 for it in items)
    assert abs(sum(it["price"] for it in items) - total) <= 0.01


def test_parse_price_rounded_to_two_dp():
    data = {"items": [{"name": "Odd", "price": 3.3300000000000005, "quantity": 1}]}
    items, _ = parse_receipt_data(data)
    assert items[0]["price"] == 3.33


# ---- fill_missing_prices: extra edge cases ----

def test_fill_missing_prices_negative_total_noop():
    items = [{"name": "A", "price": 0.0}, {"name": "B", "price": 5.0}]
    fill_missing_prices(items, receipt_total=-100.0)
    assert items[0]["price"] == 0.0
    assert items[1]["price"] == 5.0


def test_fill_missing_prices_empty_items_noop():
    items = []
    result = fill_missing_prices(items, receipt_total=50.0)
    assert result == []


def test_fill_missing_prices_remaining_negative_noop():
    # Known prices already exceed the total -> nothing left to distribute.
    items = [{"name": "A", "price": 40.0}, {"name": "B", "price": 0.0}]
    fill_missing_prices(items, receipt_total=30.0)
    assert items[1]["price"] == 0.0


def test_fill_missing_prices_rounds_distribution():
    items = [{"name": "A", "price": 0.0}, {"name": "B", "price": 0.0},
             {"name": "C", "price": 0.0}]
    fill_missing_prices(items, receipt_total=10.0)
    # 10 / 3 = 3.33 each
    assert all(it["price"] == 3.33 for it in items)


def test_fill_missing_prices_string_total_handled():
    items = [{"name": "A", "price": 0.0}]
    fill_missing_prices(items, receipt_total="20.0")
    assert items[0]["price"] == 20.0


# ---- parse_receipt_json: end-to-end extras ----

def test_parse_receipt_json_prose_and_fence_wrapping():
    raw = (
        "Sure! Here is the parsed receipt for you:\n\n"
        "```json\n"
        + json.dumps({
            "items": [{"name": "Burger", "price": 12.5, "quantity": 1},
                      {"name": "2x Soda", "price": 5.0}],
            "subtotal": 17.5,
        })
        + "\n```\n\nLet me know if you need anything else!"
    )
    items, total = parse_receipt_json(raw)
    assert total == 17.5
    # 1 burger + 2 sodas = 3 items
    assert len(items) == 3
    sodas = [it for it in items if it["name"] == "Soda"]
    assert len(sodas) == 2
    assert all(it["price"] == 2.5 for it in sodas)


def test_parse_receipt_json_fills_missing_price_end_to_end():
    raw = json.dumps({
        "items": [{"name": "A", "price": 10.0, "quantity": 1},
                  {"name": "B", "price": 0.0, "quantity": 1}],
        "subtotal": 30.0,
    })
    items, total = parse_receipt_json(raw)
    assert total == 30.0
    b = next(it for it in items if it["name"] == "B")
    assert b["price"] == 20.0


def test_parse_receipt_json_empty_object_raises_or_empty():
    # Valid JSON object but no items -> empty list, no crash.
    items, total = parse_receipt_json('{"subtotal": 0}')
    assert items == []
    assert total == 0.0
