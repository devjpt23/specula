from __future__ import annotations

from dataclasses import dataclass
import traceback

from execution import OrderSubmissionResult, submit_cash_secured_put_candidate
from notification import send_completion_email, send_failure_email
from rules import EntryDecision
from screener import get_best_contract


@dataclass(frozen=True)
class OrchestrationResult:
    decision: EntryDecision
    order_result: OrderSubmissionResult | None = None


def run() -> OrchestrationResult:
    #this gets the closest match to our blueprint, of an ideal candidate.
    decision = get_best_contract()

    if not decision.allowed or not decision.contract:
        return OrchestrationResult(decision=decision)

    order_result = submit_cash_secured_put_candidate(decision.contract)
    return OrchestrationResult(decision=decision, order_result=order_result)


def main() -> None:
    try:
        orchestration_result = run()
        send_completion_email(orchestration_result)
    except Exception:
        send_failure_email(traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
