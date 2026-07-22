from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from typing import Any, Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from rules import EntryConfig, OpenPosition, OptionCandidate, entry, EntryDecision


PAPER_BASE_URL = "https://paper-api.alpaca.markets"
DATA_BASE_URL = "https://data.alpaca.markets"


def load_env_file(path: str = ".env") -> None:
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)


def get_headers() -> dict[str, str]:
    api_key = os.environ["APCA_API_KEY_ID"]
    api_secret = os.environ["APCA_API_SECRET_KEY"]
    return {
        "accept": "application/json",
        "APCA-API-KEY-ID": api_key,
        "APCA-API-SECRET-KEY": api_secret,
    }


def fetch_json(base_url: str, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    query = f"?{urlencode(params)}" if params else ""
    request = Request(f"{base_url}{path}{query}", headers=get_headers())
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def batched(items: Iterable[str], size: int) -> Iterable[list[str]]:
    batch: list[str] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def fetch_available_cash() -> float:
    account = fetch_json(PAPER_BASE_URL, "/v2/account")
    return float(account["cash"])


def fetch_open_positions() -> list[OpenPosition]:
    positions = fetch_json(PAPER_BASE_URL, "/v2/positions")
    parsed_positions: list[OpenPosition] = []

    for position in positions:
        if position.get("symbol", "").startswith("TQQQ") and position.get("asset_class") == "us_option":
            option_symbol = position["symbol"]
            parsed = parse_occ_option_symbol(option_symbol)
            if parsed is None:
                continue
            parsed_positions.append(
                OpenPosition(
                    ticker=parsed["ticker"],
                    strike=parsed["strike"],
                    expiration=parsed["expiration"],
                )
            )

    return parsed_positions


def parse_occ_option_symbol(symbol: str) -> dict[str, Any] | None:
    if len(symbol) < 21:
        return None

    ticker = symbol[:-15].strip()
    expiration_raw = symbol[-15:-9]
    strike_raw = symbol[-8:]

    try:
        expiration = f"20{expiration_raw[0:2]}-{expiration_raw[2:4]}-{expiration_raw[4:6]}"
        strike = int(strike_raw) / 1000
    except ValueError:
        return None

    return {"ticker": ticker, "expiration": expiration, "strike": strike}


def calculate_dte(expiration_date: str, today: date | None = None) -> int:
    today = today or date.today()
    expiration = datetime.strptime(expiration_date, "%Y-%m-%d").date()
    return (expiration - today).days


def fetch_option_contracts(config: EntryConfig) -> list[dict[str, Any]]:
    #all the available `put` option contracts for stock.
    today = date.today()
    max_expiration = today + timedelta(days=config.max_dte)
    contracts: list[dict[str, Any]] = []
    page_token: str | None = None

    while True:
        params: dict[str, Any] = {
            "underlying_symbols": config.allowed_ticker,
            "status": "active",
            "type": "put",
            "expiration_date_gte": today.isoformat(),
            "expiration_date_lte": max_expiration.isoformat(),
            "limit": 1000,
        }
        if page_token:
            params["page_token"] = page_token

        payload = fetch_json(PAPER_BASE_URL, "/v2/options/contracts", params)
        contracts.extend(payload.get("option_contracts", []))
        page_token = payload.get("page_token")
        if not page_token:
            break

    return contracts


def fetch_snapshots_by_symbol(symbols: list[str]) -> dict[str, Any]:
    snapshots: dict[str, Any] = {}

    for batch in batched(symbols, 100):
        payload = fetch_json(
            DATA_BASE_URL,
            "/v1beta1/options/snapshots",
            {
                "symbols": ",".join(batch),
                "feed": "indicative",
                "limit": len(batch),
            },
        )
        snapshots.update(payload.get("snapshots", {}))

    return snapshots


def fetch_option_candidates(config: EntryConfig) -> list[OptionCandidate]:
    # this uses the contracts `fetch_option_contracts` and uses that information to create structured list of candidates.
    contracts = fetch_option_contracts(config)
    symbols = [contract["symbol"] for contract in contracts]
    snapshots = fetch_snapshots_by_symbol(symbols)
    candidates: list[OptionCandidate] = []

    for contract in contracts:
        option_symbol = contract.get("symbol")
        snapshot = snapshots.get(option_symbol)
        if not snapshot:
            continue

        latest_quote = snapshot.get("latestQuote") or {}
        greeks = snapshot.get("greeks") or {}
        daily_bar = snapshot.get("dailyBar") or {}

        bid = latest_quote.get("bp")
        ask = latest_quote.get("ap")
        delta = greeks.get("delta")
        open_interest = contract.get("open_interest")
        volume = daily_bar.get("v")

        if bid is None or ask is None:
            continue
        if delta is None:
            continue
        if open_interest is None:
            continue
        if volume is None:
            continue

        candidates.append(
            OptionCandidate(
                symbol=option_symbol,
                ticker=contract["underlying_symbol"],
                strike=float(contract["strike_price"]),
                expiration=contract["expiration_date"],
                dte=calculate_dte(contract["expiration_date"]),
                bid=float(bid),
                ask=float(ask),
                delta=float(delta),
                volume=int(volume),
                open_interest=int(open_interest),
            )
        )
    return candidates


def get_best_contract(config: EntryConfig | None = None) -> EntryDecision:
    load_env_file()
    config = config or EntryConfig.from_env()
    available_cash = fetch_available_cash()
    open_positions = fetch_open_positions()
    candidates = fetch_option_candidates(config)
    return entry(
        signal="BULLISH",
        available_cash=available_cash,
        candidates=candidates,
        open_positions=open_positions,
        config=config,
    )
