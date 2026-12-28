# Tool selection and acquisition boundaries

On 28 December 2026 the coordinator compared the existing registry, search, discovery and source-checking code with public upstream documentation. [Inspection pins](tool-pins.json) give the exact documentation, terms and byte counts. These are tool screens. They add no technical reviews. Only the built-in SQLite and Python path was benchmarked. No performance ranking is implied for uninstalled alternatives.

| Option | Technical fit, terms and cost | Decision |
| --- | --- | --- |
| SQLite FTS5, SRC-0304 | Python already supplies transactions and full-text search. The registry records a public-domain dedication. The [measurement](rehearsal/scale.json) used SQLite 3.53.1. A 538-record index occupied 1,515,520 SQLite page bytes, built in 75.07 ms. Warm search p95 was 0.414 ms over 100 requests with four topics. | Keep the existing lexical search with revision and rights filters. Keep the mutable ledger separate. Serialize short writes on local disk. Check FTS5 availability in the chosen Python build. |
| DuckDB, SRC-1014 | MIT. Embedded columnar analysis, window operations and nested queries suit large telemetry tables. Native bindings, remote readers and extension controls would need review. | Retain for future sensor-window benchmarks. Current leases need a single coordinator and short transactions. |
| FAISS, SRC-1010 | MIT. Approximate search needs vector provenance and a labelled retrieval baseline. A 538 × 384 float32 matrix alone requires 826,368 bytes before model or index storage. | Defer. Require a measured recall improvement on held-out engineering questions and deterministic filtering by exact revision before embeddings. |
| SPDX tools-python, SRC-1091 | Apache-2.0. The reviewed README covers 2.2/2.3 validation and identifies incomplete v3 handling. Requires a pinned parser stack and trustworthy SBOM inputs. | Use for separately reviewed interchange. Preserve unknown and compound license expressions verbatim. Local labels only direct a human check. |
| ScanCode Toolkit | NOTICE identifies Apache-2.0 software and CC-BY-4.0 data. Component terms vary. A broad source scan needs a reviewed environment, local data and attribution. | Consider isolated scanning for authorized source trees. Do not acquire whole trees for a five-file review. |
| REUSE | GPL-3.0-or-later for original code. Python 3.10+ and optional encoding tools. Lint checks declared notices against REUSE conventions. | Optional project audit after dependency review. A clean declaration cannot establish dataset rights. |
| OpenSSF Scorecard | Apache-2.0. Repository posture and workflow checks can require authenticated requests, quota and extra tooling. | Keep separate from engineering quality. A security score cannot authorize a model or certify a solver. |
| PyPA packaging and standard metadata | packaging offers Apache or BSD terms. Python ast, tomllib, json and importlib.metadata cover the required subset without another installation. | Inspect static declarations. Do not evaluate setup scripts, resolve environment markers by guessing or install packages named by a provider. |

## Live and offline evidence

A heat transfer search returned five repository rows each from GitHub and GitLab. The GitHub lead CalebBell/ht became SRC-1242 after a separate source and test review. A repeated search can differ by time and permissions. Normalize GitHub numeric identity, historic names and suffixes before issuing an ID. GitLab mirrors and cross-host copies need human review. The first search page included a deletion-scheduled lookalike. Page presence cannot establish maintenance.

Hugging Face model and dataset search, Zenodo, OpenAlex, Crossref and the direct NVIDIA SimReady metadata endpoint failed at the cloud proxy with HTTP 403 during tunnel establishment. No conclusion about the existence or licensing of the payload follows. The tests exercise saved-response shapes and DOI collisions. The model card reader flags risky listed formats and records gating, declared base and license. It never deserializes weights. No service-specific API key is required for local operation.

[NIST AM Bench](references.json) release documentation resolves one schema migration affecting build-to-coupon recall. The 3.0.0 marker and changelog were inspected separately from the release payload. The Matbench steel test fixture has 312 distinct IDs but contains result entries. It cannot establish steel allowables. Its repository license file and setup declaration conflict. CrabNet metadata resolved the submission's short revision to a full commit. A mask from the first row of the fraction outer product is sensitive to leading padding. The model loader refers to CUDA and torch.load even though a CPU environment file exists. Hold execution pending safe weights, rights and runtime compatibility.

The [existing supplier procedure](../trials/assets/README.md) rechecked 67 Panda references, 11 bodies and the separate 16-part NVIDIA materials inventory with 1,705 declared materials. The Panda contact discrepancy remains open. No mesh, weight, texture or release archive was acquired.

Run the following only with approved access. The first command checks 15 supporting files and two sets of five source roles. Some roles refer to the same upstream file. The second checks the supplier inventory. No bulk fetch or package installation occurs.

~~~sh
python3 -Bm docs.engineering.research.knowledge.controls --refresh --verify-software ../forge-proofs
python3 -Bm docs.engineering.research.trials.assets.dependencies --refresh
~~~
