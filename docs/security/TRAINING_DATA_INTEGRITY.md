# Training data integrity

Prevents contaminated or poisoned data from silently changing engineering
behaviour, and prevents unverified AI output from reinforcing itself.

## Data states

| State | Where it may live | May train? |
| --- | --- | --- |
| Temporary memory (session context) | agent session only | never |
| Retrieved evidence (docs, papers, web pages) | `ai_service/evidence/`, cited | only as a candidate |
| Candidate learning material | `security/datasets/<name>.json` with `review.status: pending` | no |
| Approved training example | registry entry `approved` + acceptance criteria recorded | yes |

Nothing moves from a lower state to a higher state without a recorded decision by
the owner.

## Required record per dataset

`security/datasets/<name>.json` (same shape rules as model entries):

- provenance: original source, licence, permission evidence;
- immutable revision (commit SHA or content hash of the exact archive);
- checksums per file;
- train/evaluation split definition and duplicate policy;
- quality review notes and who reviewed the engineering-critical labels;
- promotion history (dates, what changed, rollback target).

## Controls

1. **Controlled ingestion.** Data enters through the verified staging path in
   [AI_MODEL_ACQUISITION.md](AI_MODEL_ACQUISITION.md); archives are inspected before
   extraction.
2. **Duplicate detection.** Exact-hash duplicates are removed; near-duplicates are
   reported before a dataset is promoted.
3. **Train/eval separation.** Evaluation rows are frozen and hashed; a training
   set overlapping the evaluation set is rejected.
4. **Human review for engineering-critical labels.** Tolerances, material
   properties, safety factors and standard-part selections require a human check
   against a cited source.
5. **Generated-content provenance.** Synthetic examples are labelled with the
   generating model id, revision and prompt family. Unverified model output may
   become *candidate* material only.
6. **Anti-reinforcement.** A model may not be trained on its own unverified output
   chains. Before promotion, acceptance criteria must include held-out evaluation
   results that do not come from the model under test.
7. **Reversible promotion.** Each promotion records the previous dataset revision
   so a rollback is a one-step revert.
8. **Adapter/base compatibility.** Adapter entries record the base model id,
   revision and architecture; loading is refused when they do not match.

## Promotion gate

A dataset or adapter is promoted only when all of the following are recorded:

- provenance and licence evidence;
- sealed hashes matching the staging copy;
- split definition with no leakage;
- quality review by a named reviewer;
- measurable acceptance criteria with results (numbers, not impressions);
- rollback target.

Anything less stays `pending` and cannot be used by a release build.

## Explicitly not allowed

- Web content or AI conversations becoming trusted engineering training data
  automatically.
- Training on unlicensed or private data.
- Promoting a model because it "looks better" without a recorded measurement.
