"""Read-only verification of a combined commit using the current checkout's controls.

Run from a clean full-history control checkout with origin/main refreshed and
the submitted Git objects fetched. This checks inputs and ledger receipts.
It creates no claims, synthetic returns, review records or assignments.
"""
import argparse
from scripts import claims, returns


def verify(tested):
    gate = returns.parse(returns.git("show", f"{tested}:{returns.path('13B.001')}"))
    # Test the selected descendant, even if its report still points to an
    # earlier checkpoint. Never stamp it or infer readiness from this check.
    gate = dict(gate, tested=tested)
    returns.require(gate["base"] == "0ce7052bbedc9631c40f22b3e83373360ef70af0", "Unexpected gate base")
    returns.require(returns.contains(gate["base"], tested), "Missing issued history")
    ledger = claims.open_manager().receipts()
    failures = []
    for task, branch in (
        ("13.001", None),
        ("13.002", "arena/64f9eae6-szm-forge"),
        ("13.003", "arena/1c4cd734-szm-forge"),
    ):
        path = returns.path(task)
        blob = returns.git("rev-parse", f"{tested}:{path}")
        row = returns.validate(returns.parse(returns.git("show", f"{tested}:{path}")), task, ready=True)
        returns.coverage(row, returns.checklist(task))
        if branch is None:
            returns.require(blob == returns.git("rev-parse", f"origin/main:{path}")
                            == "3fdca93a7daca4e00628875fb28e945aebc03fb6", "Changed #191 report")
            review = path.with_name("review.json")
            returns.require(returns.git("rev-parse", f"{tested}:{review}")
                            == returns.git("rev-parse", f"origin/main:{review}"), "Changed #191 review")
        else:
            head = returns.git("rev-parse", f"refs/remotes/origin/{branch}")
            returns.require(returns.contains(head, tested), f"Missing {task} submission history")
            returns.require(blob == returns.git("rev-parse", f"{head}:{path}"), f"Changed {task} report")
            returns.verify_git(row, head)
            returns.check_ownership(row, branch, ledger)
        try:
            returns.carried(gate, row)
        except ValueError as exc:
            failures.append(str(exc))
        print(task, row["tested"], blob, "receipt verified" if branch else "published bytes verified")
    published = returns.path("13.001").parent
    returns.require(returns.git("rev-parse", f"{tested}:{published}")
                    == returns.git("rev-parse", f"origin/main:{published}")
                    == "9049c46727d0d96bf61681e70af8aae1f80f1ddb", "Changed #191 evidence")
    if failures:
        raise SystemExit("\n".join(failures))
    print("Three worker inputs verified. Independent review and gate acceptance are separate.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit", help="Combined tested SHA reachable in this checkout")
    args = parser.parse_args()
    verify(returns.git("rev-parse", "--verify", "--end-of-options", args.commit + "^{commit}"))
