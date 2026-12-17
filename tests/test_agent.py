"""Offline tests: mock backend, no DSN, no network. Run: python -m pytest tests/ -q
(or plain: python tests/test_agent.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from store_agent.agent import StoreAgent
from store_agent.model import MockModel
from store_agent.tools import ProductNotFound, get_product, receipt_for, search_catalog


def run(mode):
    return StoreAgent(MockModel(), mode=mode).run_conversation()


def test_all_modes_complete_and_pass_checks():
    for mode in ("baseline", "fixed", "compact"):
        r = run(mode)
        assert r["totals"]["turns_passed"] == 7, (mode, r["turns"])
        assert r["totals"]["tool_errors"] == 1  # the P99 turn
        assert r["tokens_estimated"] is True    # mock honesty flag


def test_fixed_uses_fewer_input_tokens_than_baseline():
    base, fixed, compact = run("baseline"), run("fixed"), run("compact")
    assert fixed["totals"]["input_tokens"] < base["totals"]["input_tokens"]
    assert compact["totals"]["input_tokens"] < fixed["totals"]["input_tokens"]
    # The gap must come from later turns, not turn 1 (identical within turn 1).
    assert base["turns"][0]["input_tokens"] == fixed["turns"][0]["input_tokens"]
    assert fixed["turns"][-1]["input_tokens"] < base["turns"][-1]["input_tokens"]


def test_missing_product_raises_typed_error():
    try:
        get_product("P99")
        raise AssertionError("expected ProductNotFound")
    except ProductNotFound as e:
        assert e.error_type == "product_not_found"


def test_receipt_keeps_id_name_price():
    result = search_catalog("content calendar notion", 20)
    receipt = receipt_for("search_catalog", result)
    assert "P01" in receipt and "14.99" in receipt
    assert len(receipt) < 400


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
