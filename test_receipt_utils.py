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
