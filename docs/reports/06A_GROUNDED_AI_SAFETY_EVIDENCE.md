# 06A — Grounded Engineering AI Safety Evidence

## Source revisions

- Approved base: `4e63a8acadf881d2f556aff6be06f7390061c907`
- Candidate source commit: `1a3a543c9908e319a00b8cff5b80e767a34a42cf`
- Branch: `feat/roadmap-00a-06a`

## Implemented safeguards

- GraphRAG fails explicitly when the knowledge graph is unavailable and returns
  a no-evidence response instead of falling back to legacy mock/Neo4j results.
  Fabricated confidence was removed. Optional synthesis failure retains the
  retrieved ontology evidence.
- The chatbot and GraphRAG panel distinguish grounded evidence, synthesis, and
  errors rather than presenting heuristic answers or invented confidence as
  successful grounded responses.
- Observation requires explicit per-session consent and an explicit start
  action. Stored action records omit typed text and sensitive context, and
  consent revocation purges observation-derived data and persisted records.
  Failed memory deletion remains retryable.
- AI suggestions remain read-only. Screen capture does not fall back to a
  full-desktop capture path; unsupported capture is reported as unavailable.
- USD export and project persistence preserve source units (`m`/`mm`) and apply
  unit-aware conversion to geometry, extents, and transforms.
- Evaluation fixtures are synthetic and split-disjoint. The evaluation helper
  restricts provider evaluation to loopback `/v1`; tests do not contact a live
  provider.

## Verification

| Area | Result |
| --- | --- |
| AI-service tests | 188 passed, 18 skipped, 8 warnings |
| Focused UI and USD/persistence tests | 29 passed |
| React production build | Succeeded; existing module-resolution warnings were emitted |
| Native observation-safety regression, Release configuration | 1/1 passed after replacing `assert` side effects |
| Candidate integration CI at `1a3a543c9908e319a00b8cff5b80e767a34a42cf` | Success: [48070957981](https://github.com/Enigmaticzain/szm_forge/actions/runs/48070957981) |
| Full candidate release build, including CTest and desktop/AppImage smoke | Success: [48071469780](https://github.com/Enigmaticzain/szm_forge/actions/runs/48071469780) |

Initial concurrent test execution had two resource-limit failures. The
affected tests passed when rerun individually, and the complete AI-service
suite passed when rerun without concurrent builds.

The native Release regression command and result are recorded in
[00A_RELEASE_PROMOTION_EVIDENCE.md](./00A_RELEASE_PROMOTION_EVIDENCE.md).

## Limitations

- An application-owned viewport/frame capture API is not available. Screen
  capture and visual analysis are therefore reported unavailable; no actual
  viewport capture was validated.
- The native test uses MockOpenCV stubs. It does not establish real capture
  capability or end-to-end desktop visual analysis.
- Grounded-AI evaluation uses six synthetic fixtures. No live model/provider
  evaluation was run.
- The graph index was empty and its build request timed out. Source/test review
  and CI results were used instead; graph coverage is not claimed.
- The task's revised 2026-12-07 roadmap directory was absent from the local
  worktree. Work followed the approved task plan and available 2026-12-06
  supporting documents, with the assigned revised-plan material reviewed from
  its GitHub revision earlier in the task.
