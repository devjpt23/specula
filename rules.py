from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Iterable, Literal


Signal = Literal["BULLISH", "NEUTRAL", "BEARISH"]


@dataclass(frozen=True)
# holds the rules for entry
class EntryConfig:
    allowed_ticker: str
    min_dte: int
    max_dte: int
    target_return: float
    min_return: float
    max_delta_abs: float
    min_volume: int
    min_open_interest: int
    max_positions_per_ticker: int
    max_total_open_positions: int
    cash_buffer_pct: float

    @classmethod
    def from_env(cls) -> EntryConfig:
        return cls(
            allowed_ticker=_get_env_str("SPECULA_ENTRY_ALLOWED_TICKER"),
            min_dte=_get_env_int("SPECULA_ENTRY_MIN_DTE"),
            max_dte=_get_env_int("SPECULA_ENTRY_MAX_DTE"),
            target_return=_get_env_float("SPECULA_ENTRY_TARGET_RETURN"),
            min_return=_get_env_float("SPECULA_ENTRY_MIN_RETURN"),
            max_delta_abs=_get_env_float("SPECULA_ENTRY_MAX_DELTA_ABS"),
            min_volume=_get_env_int("SPECULA_ENTRY_MIN_VOLUME"),
            min_open_interest=_get_env_int("SPECULA_ENTRY_MIN_OPEN_INTEREST"),
            max_positions_per_ticker=_get_env_int("SPECULA_ENTRY_MAX_POSITIONS_PER_TICKER"),
            max_total_open_positions=_get_env_int("SPECULA_ENTRY_MAX_TOTAL_OPEN_POSITIONS"),
            cash_buffer_pct=_get_env_float("SPECULA_ENTRY_CASH_BUFFER_PCT"),
        )


def _get_env_str(name: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise ValueError(f"Missing required environment variable: {name}")
    return value.strip()


def _get_env_int(name: str) -> int:
    value = _get_env_str(name)
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer.") from exc


def _get_env_float(name: str) -> float:
    value = _get_env_str(name)
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a float.") from exc


@dataclass(frozen=True)
#represents one candidate that meets those rules
class OptionCandidate:
    symbol: str
    ticker: str
    strike: float
    expiration: str
    dte: int
    bid: float
    ask: float
    delta: float
    volume: int
    open_interest: int

    #computing those labels down below
    @property
    def mid(self) -> float:
        return round((self.bid + self.ask) / 2, 4)

    @property
    def collateral(self) -> float:
        return self.strike * 100

    @property
    def premium(self) -> float:
        return self.mid * 100

    @property
    def return_on_collateral(self) -> float:
        if self.collateral <= 0:
            return 0.0
        return self.premium / self.collateral


@dataclass(frozen=True)
# used to identify an open position
class OpenPosition:
    ticker: str
    strike: float
    expiration: str


@dataclass(frozen=True)
class EntryDecision:
    allowed: bool
    reason: str
    contract: OptionCandidate | None = None


def get_entry_candidates(
    signal: Signal,
    available_cash: float,
    candidates: Iterable[OptionCandidate],
    open_positions: Iterable[OpenPosition],
    config: EntryConfig | None = None,
) -> tuple[list[OptionCandidate], str]:
    #this function checks what structured candidate passes our rules (entry config).
    config = config or EntryConfig.from_env()

    if signal == "BEARISH":
        return [], "Entry blocked because signal is BEARISH."

    open_positions = list(open_positions)
    ticker_positions = [p for p in open_positions if p.ticker == config.allowed_ticker]

    if len(open_positions) >= config.max_total_open_positions:
        return [], "Entry blocked because max total open positions is reached."

    if len(ticker_positions) >= config.max_positions_per_ticker:
        return [], f"Entry blocked because max {config.allowed_ticker} positions is reached."

    filtered: list[OptionCandidate] = []
    seen_duplicate = False

    for candidate in candidates:
        if candidate.ticker != config.allowed_ticker:
            continue
        if not (config.min_dte <= candidate.dte <= config.max_dte):
            continue
        if candidate.bid <= 0 or candidate.ask <= 0:
            continue
        if abs(candidate.delta) > config.max_delta_abs:
            continue
        if candidate.volume < config.min_volume:
            continue
        if candidate.open_interest < config.min_open_interest:
            continue
        if candidate.return_on_collateral < config.min_return:
            continue

        duplicate_exists = any(
            p.ticker == candidate.ticker
            and p.strike == candidate.strike
            and p.expiration == candidate.expiration
            for p in open_positions
        )
        if duplicate_exists:
            seen_duplicate = True
            continue

        required_cash = candidate.collateral * (1 + config.cash_buffer_pct)
        if available_cash < required_cash:
            continue

        filtered.append(candidate)

    if not filtered:
        if seen_duplicate:
            return [], "Entry blocked because matching contract is already open."
        return [], "Entry blocked because no candidate passed the entry filters."

    ranked = sorted(
        filtered,
        key=lambda candidate: (
            abs(candidate.return_on_collateral - config.target_return),
            abs(candidate.delta),
            candidate.dte,
        ),
    )
    return ranked, "Entry allowed. Candidates ranked by closest return_on_collateral to target."


def entry(
    signal: Signal,
    available_cash: float,
    candidates: Iterable[OptionCandidate],
    open_positions: Iterable[OpenPosition],
    config: EntryConfig | None = None,
) -> EntryDecision:
    ranked_candidates, reason = get_entry_candidates(
        signal=signal,
        available_cash=available_cash,
        candidates=candidates,
        open_positions=open_positions,
        config=config,
    )

    if not ranked_candidates:
        return EntryDecision(False, reason)

    return EntryDecision(
        True,
        reason,
        contract=ranked_candidates[0],
    )
