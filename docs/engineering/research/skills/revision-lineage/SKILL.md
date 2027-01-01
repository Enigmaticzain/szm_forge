---
name: revision-lineage
description: Replay competing CAD edits, failed assembly replacements and delayed derived results to detect stale or partial publication.
---

# SKL-0017 · Trace a CAD edit through publication

Use this when a design change spans multiple features, a second editor or a delayed calculation. It checks identity, revision history, stored values and refusal paths. It cannot establish shape quality, fit, distributed transaction guarantees or crash durability.

## Prerequisites

Work from the repository root in the isolated Python 3.12 [research environment](../../README.md#reproduce-the-comparisons) with temporary storage and permission to launch the same interpreter. Review the [fixture runner](../../trials/lineage/run.py), [case inputs](../../trials/lineage/cases.json) and [document store](../../../../../cad_service/documents.py). Keep all fault injection inside the disposable store. Record document ID, authored revision, units, occurrence IDs, request ID and affected result kinds.

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0273
python -B -m docs.engineering.research.trials.revalidate EXP-0272
python -B -m docs.engineering.research.trials.revalidate EXP-0274
python -B -m docs.engineering.research.trials.revalidate EXP-0278
```

## Worked replacement at revision 7

1. Capture the stored bytes and audit history of a plate with a 4.5 mm radius bore and a 40 mm M8 hex bolt. Propose a 5 mm radius and an unknown bolt family together. Require HTTP 422 and byte-for-byte equality with the original. A changed bore after refusal indicates a partial write.
2. Supply the valid `shcs` replacement and inject a failure at the final file rename. Require a storage error, unchanged bytes and no stranded temporary file. Stop on any discrepancy and preserve the fixture evidence before retrying.
3. Restore the normal writer. Submit both changes in one request against revision 7. Reopen in a fresh interpreter and compare with the response. The replay yielded a 10 mm diameter, the socket-head family, exactly one new audit entry and revision 8. Distinguish the authored radius from the reported diameter.
4. In the separate competing-editor fixture, allow both reads at revision 13 before either write. Accept either 85 or 90 mm as the winner. Require one write to revision 14, one explicit conflict, an unchanged audit prefix and 5 mm between the two drafts. Retain the losing input and compare it with the reopened winner before attempting reconciliation.

## Reject stale calculations

A 100 × 80 × 6 mm plate gives 48,000 mm³. Change only thickness to 8 mm, cancel the old request and publish 64,000 mm³ for revision 8. Deliver the revision 7 volume and mesh callbacks late. Both must fail and the reopened result list must contain one valid volume with the new request ID. A plausible value alone cannot identify the correct revision.

As an independent scheduling check, subtract the 19.98 mm shaft from the 20.03 mm bore. Expect 0.05 mm diametral clearance and exactly one rebuild after both parents succeed. Withhold the result if either fails. Check for a dangling dependency and a three-node cycle. If the installed graphlib source differs from [SRC-1211](../../trials/lineage/src.json), stop and review the runtime before repeating. The scheduler fixture provides no publication authority.

## Evidence and recovery

Preserve the command output, base and resulting revisions, expected and observed values with units, audit delta, refusal reasons and fresh-read comparison. If a stale callback succeeds, isolate the result, reload the accepted design and request a fresh computation. Trace occurrence and request IDs across every edge before trusting the result. Keep the authored record available until the new result passes all checks.
