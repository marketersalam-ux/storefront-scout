"""Tools the agent can call. Real execution over local data files.

`compact=False` returns full product records, the way a typical store API
does. `compact=True` (the ablation mode) returns a short card per product.
The baseline/fixed comparison does NOT use compact: same tool output in
both, only conversation-history handling differs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .catalog import load_catalog

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class ProductNotFound(Exception):
    error_type = "product_not_found"


class UnknownCurrency(Exception):
    error_type = "unknown_currency"


def _card(p: dict, detail: bool = False) -> dict:
    card = {
        "id": p["id"], "name": p["name"], "category": p["category"],
        "price_usd": p["price_usd"], "rating": p["rating"], "format": p["format"],
    }
    if detail:
        # A detail lookup exists to answer "what's included", so the compact
        # form keeps includes/features and drops description/changelog/faq.
        card["includes"] = p["includes"]
        card["features"] = p["features"]
    return card


def search_catalog(query: str, max_price_usd: float | None = None,
                   compact: bool = False) -> dict:
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2]
    scored = []
    for p in load_catalog():
        if max_price_usd is not None and p["price_usd"] > max_price_usd:
            continue
        haystack = f"{p['name']} {p['category']} {p['description']}".lower()
        score = sum(haystack.count(w) for w in words)
        # Name/category hits count double: they are what a buyer means.
        score += 2 * sum(f"{p['name']} {p['category']}".lower().count(w) for w in words)
        if score:
            scored.append((score, p))
    scored.sort(key=lambda t: (-t[0], t[1]["id"]))
    top = [p for _, p in scored[:5]]
    return {
        "query": query,
        "result_count": len(top),
        "results": [_card(p) if compact else p for p in top],
    }


def get_product(product_id: str, compact: bool = False) -> dict:
    for p in load_catalog():
        if p["id"].lower() == str(product_id).strip().lower():
            return _card(p, detail=True) if compact else p
    raise ProductNotFound(f"No product with id {product_id!r} in the catalog")


def convert_currency(amount: float, from_currency: str, to_currency: str) -> dict:
    rates = json.loads((DATA_DIR / "rates.json").read_text())
    pair = f"{from_currency.upper()}_{to_currency.upper()}"
    if pair not in rates["rates"]:
        raise UnknownCurrency(f"No rate for {pair}")
    rate = rates["rates"][pair]
    return {
        "amount": amount, "from": from_currency.upper(), "to": to_currency.upper(),
        "rate": rate, "converted": round(amount * rate, 2),
        "rate_as_of": rates["as_of"], "rate_note": rates["note"],
    }


def check_policy(topic: str) -> dict:
    policies = json.loads((DATA_DIR / "policies.json").read_text())
    key = topic.strip().lower()
    for name, text in policies.items():
        if name in key or key in name:
            return {"topic": name, "policy": text}
    return {"topic": topic, "policy": policies["general"]}


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_catalog",
            "description": "Search the store catalog by keywords. Optionally cap the price in USD.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search keywords, e.g. 'content calendar notion'"},
                    "max_price_usd": {"type": "number", "description": "Optional maximum price in USD"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product",
            "description": "Fetch one product by its id, e.g. P01.",
            "parameters": {
                "type": "object",
                "properties": {"product_id": {"type": "string"}},
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convert_currency",
            "description": "Convert an amount between currencies, e.g. USD to BDT.",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {"type": "number"},
                    "from_currency": {"type": "string"},
                    "to_currency": {"type": "string"},
                },
                "required": ["amount", "from_currency", "to_currency"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_policy",
            "description": "Look up a store policy, e.g. refunds, delivery, updates.",
            "parameters": {
                "type": "object",
                "properties": {"topic": {"type": "string"}},
                "required": ["topic"],
            },
        },
    },
]


def run_tool(name: str, arguments: dict, compact: bool = False) -> dict:
    if name == "search_catalog":
        return search_catalog(arguments["query"], arguments.get("max_price_usd"), compact)
    if name == "get_product":
        return get_product(arguments["product_id"], compact)
    if name == "convert_currency":
        return convert_currency(float(arguments["amount"]),
                                arguments["from_currency"], arguments["to_currency"])
    if name == "check_policy":
        return check_policy(arguments["topic"])
    raise ValueError(f"Unknown tool {name!r}")


def receipt_for(name: str, result: dict) -> str:
    """One-line stand-in for a tool result once its turn is over.

    Deterministic, no model call. Keeps the facts later turns actually
    reference (ids, names, prices) and drops the prose.
    """
    if name == "search_catalog":
        items = "; ".join(
            f"{r['id']} {r['name']} ${r['price_usd']:.2f}" for r in result["results"]
        ) or "no matches"
        return f"[earlier search_catalog({result['query']!r}) returned: {items}]"
    if name == "get_product":
        return (f"[earlier get_product({result['id']}) returned: "
                f"{result['name']}, ${result['price_usd']:.2f}, {result['format']}]")
    if name == "convert_currency":
        return (f"[earlier convert_currency returned: {result['amount']} {result['from']} "
                f"= {result['converted']} {result['to']}]")
    if name == "check_policy":
        return f"[earlier check_policy({result['topic']}) returned: {result['policy']}]"
    return f"[earlier {name} result omitted]"
