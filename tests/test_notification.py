from execution import OrderSubmissionResult
from notification import build_completion_subject, build_completion_text
from orchestrate import OrchestrationResult
from rules import EntryDecision, OptionCandidate


def make_decision(*, allowed: bool, with_contract: bool) -> EntryDecision:
    contract = None
    if with_contract:
        contract = OptionCandidate(
            symbol="TQQQ250816P00050000",
            ticker="TQQQ",
            strike=50.0,
            expiration="2026-08-16",
            dte=25,
            bid=1.0,
            ask=1.2,
            delta=-0.2,
            volume=250,
            open_interest=1400,
        )
    return EntryDecision(allowed=allowed, reason="example reason", contract=contract)


def test_build_completion_subject_reflects_outcome() -> None:
    no_trade = OrchestrationResult(decision=make_decision(allowed=False, with_contract=False))
    failed_attempt = OrchestrationResult(
        decision=make_decision(allowed=True, with_contract=True),
        order_result=OrderSubmissionResult(ok=False, status_code=422, error="rejected"),
    )
    submitted = OrchestrationResult(
        decision=make_decision(allowed=True, with_contract=True),
        order_result=OrderSubmissionResult(ok=True, status_code=200, order={"id": "abc"}),
    )

    assert build_completion_subject(no_trade) == "Specula: no trade today"
    assert build_completion_subject(failed_attempt) == "Specula: trade attempt failed"
    assert build_completion_subject(submitted) == "Specula: trade submitted"


def test_build_completion_text_includes_contract_and_order_details() -> None:
    result = OrchestrationResult(
        decision=make_decision(allowed=True, with_contract=True),
        order_result=OrderSubmissionResult(
            ok=False,
            status_code=422,
            order={"id": "order-1", "status": "rejected", "client_order_id": "client-1"},
            error="insufficient buying power",
        ),
    )

    text = build_completion_text(result)

    assert "allowed: True" in text
    assert "selected_contract:" in text
    assert "symbol: TQQQ250816P00050000" in text
    assert "order_result:" in text
    assert "order_id: order-1" in text
    assert "error: insufficient buying power" in text
