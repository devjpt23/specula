from datetime import date

from rules import EntryConfig
from screener import batched, calculate_dte, fetch_option_candidates, parse_occ_option_symbol


def make_config() -> EntryConfig:
    return EntryConfig(
        allowed_ticker="TQQQ",
        min_dte=7,
        max_dte=777,
        target_return=0.1234,
        min_return=0.0007,
        max_delta_abs=0.876,
        min_volume=7,
        min_open_interest=13,
        max_positions_per_ticker=9,
        max_total_open_positions=17,
        cash_buffer_pct=0.333,
    )


def test_parse_occ_option_symbol_parses_valid_symbol() -> None:
    parsed = parse_occ_option_symbol("TQQQ  250816P00050000")

    assert parsed == {
        "ticker": "TQQQ",
        "expiration": "2025-08-16",
        "strike": 50.0,
    }


def test_parse_occ_option_symbol_returns_none_for_invalid_input() -> None:
    assert parse_occ_option_symbol("SHORT") is None
    assert parse_occ_option_symbol("TQQQ  250816P00ABCDE") is None


def test_batched_groups_items_and_keeps_remainder() -> None:
    assert list(batched(["a", "b", "c", "d", "e"], 2)) == [["a", "b"], ["c", "d"], ["e"]]


def test_calculate_dte_uses_supplied_today() -> None:
    assert calculate_dte("2026-08-01", today=date(2026, 7, 22)) == 10


def test_fetch_option_candidates_builds_structured_candidates(monkeypatch) -> None:
    contracts = [
        {
            "symbol": "TQQQ250816P00050000",
            "underlying_symbol": "TQQQ",
            "strike_price": "50",
            "expiration_date": "2026-08-16",
            "open_interest": 1500,
        },
        {
            "symbol": "TQQQ250816P00051000",
            "underlying_symbol": "TQQQ",
            "strike_price": "51",
            "expiration_date": "2026-08-16",
            "open_interest": 1800,
        },
    ]
    snapshots = {
        "TQQQ250816P00050000": {
            "latestQuote": {"bp": 1.1, "ap": 1.3},
            "greeks": {"delta": -0.22},
            "dailyBar": {"v": 350},
        },
        "TQQQ250816P00051000": {
            "latestQuote": {"bp": 1.0, "ap": 1.2},
            "dailyBar": {"v": 200},
        },
    }

    monkeypatch.setattr("screener.fetch_option_contracts", lambda config: contracts)
    monkeypatch.setattr("screener.fetch_snapshots_by_symbol", lambda symbols: snapshots)
    monkeypatch.setattr("screener.calculate_dte", lambda expiration_date: 25)

    candidates = fetch_option_candidates(make_config())

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.symbol == "TQQQ250816P00050000"
    assert candidate.strike == 50.0
    assert candidate.delta == -0.22
    assert candidate.volume == 350
