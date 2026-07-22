# Specula

This repository is a proof of concept for a paper-trading workflow that screens TQQQ cash-secured put candidates, selects the best contract using deterministic rules, optionally submits an order to Alpaca, and sends an email summary through Resend.

The codebase is intentionally small and function-oriented so the trading logic stays easy to inspect and test.

## Current Scope

Today the project includes:

- `rules.py`
  - Entry filters, ranking logic, and decision models
- `screener.py`
  - Environment loading, Alpaca data fetching, OCC option parsing, and candidate construction
- `execution.py`
  - Alpaca order payload building and order submission helpers
- `notification.py`
  - Resend email formatting and sending
- `orchestrate.py`
  - End-to-end flow: select contract, submit trade, email result

## Requirements

- Python 3.12+
- `uv`
- Alpaca paper-trading credentials
- Resend credentials for email notifications

## Setup

Install dependencies:

```bash
uv sync --group dev
```

Create a `.env` file with:

```env
APCA_API_KEY_ID=your_alpaca_key
APCA_API_SECRET_KEY=your_alpaca_secret
RESEND_API_KEY=your_resend_key
RESEND_FROM_EMAIL=alerts@example.com
RESEND_TO_EMAIL=you@example.com
SPECULA_ENTRY_ALLOWED_TICKER=YOUR_TICKER
SPECULA_ENTRY_MIN_DTE=YOUR_MIN_DTE
SPECULA_ENTRY_MAX_DTE=YOUR_MAX_DTE
SPECULA_ENTRY_TARGET_RETURN=YOUR_TARGET_RETURN
SPECULA_ENTRY_MIN_RETURN=YOUR_MIN_RETURN
SPECULA_ENTRY_MAX_DELTA_ABS=YOUR_MAX_DELTA_ABS
SPECULA_ENTRY_MIN_VOLUME=YOUR_MIN_VOLUME
SPECULA_ENTRY_MIN_OPEN_INTEREST=YOUR_MIN_OPEN_INTEREST
SPECULA_ENTRY_MAX_POSITIONS_PER_TICKER=YOUR_MAX_POSITIONS_PER_TICKER
SPECULA_ENTRY_MAX_TOTAL_OPEN_POSITIONS=YOUR_MAX_TOTAL_OPEN_POSITIONS
SPECULA_ENTRY_CASH_BUFFER_PCT=YOUR_CASH_BUFFER_PCT
```

The entry blueprint is intentionally loaded from environment variables instead of being hardcoded in the repository.

## Common Commands

Run the screener only:

```bash
uv run python screener.py
```

Run the orchestration flow:

```bash
uv run python orchestrate.py
```

Run tests:

```bash
uv run --group dev pytest
```

Quick syntax check:

```bash
uv run python -m py_compile rules.py screener.py execution.py notification.py orchestrate.py
```

## Testing

The repository includes a `pytest` suite covering the main functional paths:

- entry filtering and contract ranking
- OCC option symbol parsing
- DTE and batching helpers
- option candidate construction from API payloads
- order payload generation
- notification text generation
- orchestration behavior when trades are allowed or blocked

Tests are located in `tests/`.

## How The Flow Works

1. Load environment variables from `.env`
2. Fetch available cash and open option positions from Alpaca
3. Fetch active TQQQ put contracts and market snapshots
4. Convert raw API payloads into `OptionCandidate` records
5. Filter and rank candidates using `EntryConfig`
6. Submit the best contract as a limit sell-to-open order when allowed
7. Send a completion or failure email

## Important Notes

- This is a paper-trading proof of concept, not production trading software.
- The strategy logic is deterministic and intentionally simple.
- The system is currently specialized around TQQQ cash-secured puts.
- Network-dependent behavior is not covered by integration tests yet; current coverage is unit-focused.

## Known Gaps

- Signal generation is not implemented yet; the screener currently evaluates entries through a fixed bullish path.
- Some ticker-specific behavior is still hardcoded around `TQQQ`.
- There is no persistent logging, journaling, scheduling, or reconciliation layer yet.
- There are no live integration tests against Alpaca or Resend.

## Safety Reminder

This project should remain paper-only until all trading rules, failure handling, and observability are much more mature.
