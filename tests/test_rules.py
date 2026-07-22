import pytest

from rules import EntryConfig, OpenPosition, OptionCandidate, entry, get_entry_candidates


def make_candidate(
    *,
    symbol: str = "TQQQ250816P00050000",
    strike: float = 50.0,
    dte: int = 30,
    bid: float = 1.0,
    ask: float = 1.1,
    delta: float = -0.2,
    volume: int = 200,
    open_interest: int = 2500,
) -> OptionCandidate:
    return OptionCandidate(
        symbol=symbol,
        ticker="TQQQ",
        strike=strike,
        expiration="2025-08-16",
        dte=dte,
        bid=bid,
        ask=ask,
        delta=delta,
        volume=volume,
        open_interest=open_interest,
    )


def make_config(**overrides: object) -> EntryConfig:
    values = {
        "allowed_ticker": "TQQQ",
        "min_dte": 7,
        "max_dte": 777,
        "target_return": 0.1234,
        "min_return": 0.0007,
        "max_delta_abs": 0.876,
        "min_volume": 7,
        "min_open_interest": 13,
        "max_positions_per_ticker": 9,
        "max_total_open_positions": 17,
        "cash_buffer_pct": 0.333,
    }
    values.update(overrides)
    return EntryConfig(**values)


def test_get_entry_candidates_blocks_bearish_signal() -> None:
    ranked, reason = get_entry_candidates(
        signal="BEARISH",
        available_cash=10_000,
        candidates=[make_candidate()],
        open_positions=[],
        config=make_config(),
    )

    assert ranked == []
    assert reason == "Entry blocked because signal is BEARISH."


def test_get_entry_candidates_ranks_closest_return_to_target() -> None:
    config = make_config(target_return=0.02, min_return=0.015)
    farther = make_candidate(symbol="TQQQ250816P00048000", strike=48.0, bid=0.75, ask=0.81)
    closer = make_candidate(symbol="TQQQ250816P00050000", strike=50.0, bid=0.97, ask=1.03)

    ranked, reason = get_entry_candidates(
        signal="BULLISH",
        available_cash=10_000,
        candidates=[farther, closer],
        open_positions=[],
        config=config,
    )

    assert [candidate.symbol for candidate in ranked] == [closer.symbol, farther.symbol]
    assert reason.startswith("Entry allowed.")


def test_get_entry_candidates_reports_duplicate_when_only_match_is_open() -> None:
    candidate = make_candidate()
    open_positions = [
        OpenPosition(
            ticker="TQQQ",
            strike=candidate.strike,
            expiration=candidate.expiration,
        )
    ]

    ranked, reason = get_entry_candidates(
        signal="BULLISH",
        available_cash=10_000,
        candidates=[candidate],
        open_positions=open_positions,
        config=make_config(),
    )

    assert ranked == []
    assert reason == "Entry blocked because matching contract is already open."


def test_entry_returns_best_contract_when_candidates_pass() -> None:
    best = make_candidate(symbol="TQQQ250816P00050000", strike=50.0, bid=0.99, ask=1.01)
    other = make_candidate(symbol="TQQQ250816P00049000", strike=49.0, bid=0.65, ask=0.71)

    decision = entry(
        signal="BULLISH",
        available_cash=10_000,
        candidates=[other, best],
        open_positions=[],
        config=make_config(target_return=0.02, min_return=0.01),
    )

    assert decision.allowed is True
    assert decision.contract == best


def test_entry_config_from_env_loads_strategy_values(monkeypatch: pytest.MonkeyPatch) -> None:
    env_values = {
        "SPECULA_ENTRY_ALLOWED_TICKER": "TQQQ",
        "SPECULA_ENTRY_MIN_DTE": "7",
        "SPECULA_ENTRY_MAX_DTE": "777",
        "SPECULA_ENTRY_TARGET_RETURN": "0.1234",
        "SPECULA_ENTRY_MIN_RETURN": "0.0007",
        "SPECULA_ENTRY_MAX_DELTA_ABS": "0.876",
        "SPECULA_ENTRY_MIN_VOLUME": "7",
        "SPECULA_ENTRY_MIN_OPEN_INTEREST": "13",
        "SPECULA_ENTRY_MAX_POSITIONS_PER_TICKER": "9",
        "SPECULA_ENTRY_MAX_TOTAL_OPEN_POSITIONS": "17",
        "SPECULA_ENTRY_CASH_BUFFER_PCT": "0.333",
    }

    for key in env_values:
        monkeypatch.delenv(key, raising=False)
    for key, value in env_values.items():
        monkeypatch.setenv(key, value)

    config = EntryConfig.from_env()

    assert config == make_config(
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
