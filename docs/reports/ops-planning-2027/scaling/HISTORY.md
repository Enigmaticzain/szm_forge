# Six historical merges through the verification index

The [offline run](history.json) reproduced the same six task IDs and evidence digests with exhaustive checks, a new index, a warm index and a forced rebuild. The warm pass reused all six. **No task received acceptance credit.** Two returns were still marked working and GitHub reported zero latest opinionated reviews on every PR.

## What was checked

[history.py](history.py) walks the first parents from `d460619d3` exclusive to `ff73ca64526cb29b796ae9584efe8f7393f80638` inclusive. It selects the six merges matched to numbered task returns in the [27 December GitHub inventory](../legacy/dec27.json). The other nine first-parent commits are outside this sample.

| PR | Task | Receiving commit | Author status | Head / merge CI contexts |
|---:|---|---|---|---:|
| [186](https://github.com/Enigmaticzain/szm_forge/pull/186) | 11B.001 | 3406a0e55 | ready | 20 / 13 |
| [187](https://github.com/Enigmaticzain/szm_forge/pull/187) | 12B.001 | 7eba4da4d | ready | 14 / 9 |
| [191](https://github.com/Enigmaticzain/szm_forge/pull/191) | 13.001 | 4b12002ca | ready | 15 / 10 |
| [217](https://github.com/Enigmaticzain/szm_forge/pull/217) | 14.002 | 46b2c62d5 | working | 20 / 10 |
| [223](https://github.com/Enigmaticzain/szm_forge/pull/223) | 21.001 | 87d74bdfa | ready | 19 / 11 |
| [224](https://github.com/Enigmaticzain/szm_forge/pull/224) | 17.001 | 5cc2c222d | working | 21 / 10 |

The [28 December GitHub observation](history_github.json) used [annual_index.fresh](../../../../scripts/annual_index.py) at 01:57 UTC. It matched repository, main, PR number, task title prefix, state, draft flag, branch, head and merge against the inventory and Git. One GraphQL page cost one point, 46,405 response bytes and 1.94253 seconds. No permission queries were needed. An earlier exploratory read of these six PRs used one additional page and returned the same six digests. Counts say nothing about CI success. No reviewer bodies or credentials were saved.

The offline run uses the saved identities and digests. The deep check confirms the exact second parent, regular return blob at both the PR head and merge, report summary and base → tested → head ancestry. The [pinned validator](../../../../scripts/annual_transition.py) checks the return schema and applies coverage rules for ready reports against the pinned briefs. It executes no report commands. Each merge is one test record in a temporary SQLite index. These legacy merges lack the annual gate structure. The survey exercises `refresh` with a historical verifier and cannot establish production eligibility.

## Local cost and failures

| Pass | Deep checks | Reused | Seconds |
|---|---:|---:|---:|
| Exhaustive | 6 | 0 | 0.57395 |
| Cold | 6 | 0 | 0.44192 |
| Warm | 0 | 6 | 0.00266 |
| Forced rebuild | 6 | 0 | 0.70744 |
| Separate index through #191 | 3 | 0 | 1.70812 |
| Append #217, #223, #224 | 3 | 3 | 0.17322 |

These are single Linux / Python 3.12.14 timings with variable host and Git cache load. They exclude GitHub, sample discovery, validator setup and the final comparison of SQLite rows with the exhaustive reference. The primary database ended at 28,672 bytes. A production pass must refresh mutable GitHub evidence even on a warm index. This sample gives no sustained rate or full-year capacity estimate.

Three separate in-memory substitutions supplied #217's return blob, observed head or receiving SHA at #191. Each attempt raised the expected refusal, preserved the first two verified entries and discarded the remaining four. Each restoration replayed those four entries. The original history and stored observations stayed unchanged.

## Reproduce

From the repository root in a full clone containing the pinned objects, run the offline check. It compares the observed decisions, replay counts, refusal reasons and witness digest with the recorded run. Timing and database size may vary.

```sh
r=docs/reports/ops-planning-2027/scaling
python3 -B "$r/history.py" --check
python3 -B -m unittest scripts.test_annual_index
```

For an optional separate read with authenticated GitHub CLI, run `python3 -B "$r/history.py" --github`. It prints a new summary to stdout and refuses main or identity drift. Mutable evidence can change. Keep any new capture separate. The historical digests cannot reconstruct the original response or authorize a live decision.
