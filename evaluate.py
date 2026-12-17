import json
import sys
import time
from pathlib import Path

from groq import RateLimitError

from agent import run_agent

RESULTS_PATH = Path("eval_results.json")


def load_results() -> dict:
    return json.loads(RESULTS_PATH.read_text()) if RESULTS_PATH.exists() else {}


def score(ticket: dict, result: dict) -> dict:
    expected_source = ticket["expected_source"]
    return {
        "category": result["category"] == ticket["expected_category"],
        "source": expected_source is None
        or any(s.startswith(expected_source) for s in result["sources"]),
        "escalate": ("escalate_to_human" in result["tools_called"]) == ticket["expected_escalate"],
    }


def main() -> None:
    args = sys.argv[1:]
    rescore_only = "--rescore" in args
    wanted = [a for a in args if not a.startswith("--")]

    tickets = json.load(open("eval_tickets.json"))
    results = load_results()

    if not rescore_only:
        todo = [
            t for t in tickets
            if (not wanted or t["id"] in wanted) and t["id"] not in results
        ]
        for ticket in todo:
            try:
                results[ticket["id"]] = run_agent(ticket)
            except RateLimitError:
                print("Rate limit reached, stopping. Run again later to continue.")
                break
            except Exception as exc:
                print(f"{ticket['id']}: ERROR {str(exc)[:150]}")
                continue
            RESULTS_PATH.write_text(json.dumps(results, indent=2))
            time.sleep(3)

    passed = 0
    run = 0
    category_ok = 0
    for ticket in tickets:
        result = results.get(ticket["id"])
        if result is None:
            print(f"{ticket['id']}  NOT RUN")
            continue
        run += 1
        checks = score(ticket, result)
        category_ok += checks["category"]
        ok = all(checks.values())
        passed += ok
        print(f"{ticket['id']}  {'PASS' if ok else 'FAIL'}")
        if not ok:
            print(f"    expected: category={ticket['expected_category']} source={ticket['expected_source']} escalate={ticket['expected_escalate']}")
            print(f"    got:      category={result['category']} sources={result['sources']} tools={result['tools_called']}")
            print(f"    failed checks: {[name for name, good in checks.items() if not good]}")

    print("-" * 60)
    if run:
        print(f"Passed {passed}/{run} run tickets ({100 * passed / run:.0f}%), category accuracy {100 * category_ok / run:.0f}%")
    print(f"Tickets run: {run}/{len(tickets)}")


if __name__ == "__main__":
    main()
