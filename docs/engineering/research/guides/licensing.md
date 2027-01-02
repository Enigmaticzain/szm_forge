# Acquisition and deployment review

The operational decision applies to the identified file, version and proposed research use. Inspect `library.py show SRC-0106 LIC-0106` for an example. Every investigated source has a paired decision. Store a separate assessment for assets, nested files and service terms. Unknown means no release clearance. These are engineering triage decisions, subject to qualified review.

## Decisions

- **APPROVED FOR THE DOCUMENTED USE** requires explicit authorization, version, purpose, evidence, recipient and scope. No new approval issued here.
- **CONDITIONAL USE** identifies a potential route after the conditions in the source and its dependencies have been met.
- **RESEARCH ONLY** limits this review to reading and permitted local experiments.
- **REQUIRES REVIEW** covers missing permissions, contradictory metadata and proposed changes of use.
- **INCOMPATIBLE WITH THE PROPOSED USE** applies to an express conflict such as a noncommercial-only grant for a commercial release. Seek different evidence or a separate license.

## Screening rules

| Terms | Decision before adoption |
|---|---|
| MIT, ISC, BSD | Keep the applicable copyright, permission text, conditions and disclaimer with copies. Check binary notice rules and BSD endorsement clauses. No broad patent assurance. See SRC-0002, 0007 and 0008. |
| Apache-2.0 | Supply the license, mark modified files, retain applicable notices and NOTICE content. Check contributor patent grant, termination and trademark limits. Assess CadQuery separately from OCCT. |
| MPL-2.0 | Identify covered files, preserve notices and provide recipients with source for distributed covered modifications. Review combined files and secondary-license conditions. |
| LGPL | Map library changes, source offer, user replacement, reverse engineering for debugging and relinking. Static delivery may require linkable objects. Review dynamic distribution too. OCCT has a specific exception. SRC-0105 needs its own review. |
| GPL | Resolve program combination and source obligations before including Gmsh. A subprocess or plug-in boundary alone settles no licensing question. Use an independently licensed mesh interchange reader for comparison. |
| AGPL | Evaluate GPL conditions and remote users' access to corresponding source for modified network deployments. Keep hosted trials on hold pending review. |
| CC0, BY, BY-SA, ND, NC | Identify exact license and version. Check attribution, link, changes, share-alike for adaptations and ND distribution limits separately. Reject NC-only grants for proposed commercial distribution. Third-party rights can survive a waiver. |
| Open database licenses | Separate database, contents and generated results. Check extraction, substantial reuse, notices, derived databases and ODbL share-alike before publishing aggregates. |
| Proprietary SDKs and services | Check seats, supported devices, runtime redistribution, caching, telemetry and service transfer terms. Do not send project data outside the approved environment. |
| Research-only and custom terms | Read the exact grant, allowed organizations, fields of use and restrictions on redistribution and downstream outputs. Missing rights keep the transfer on hold. Inspect SRC-0108's pinned license directly. |
| Models and datasets | Decide separately for code, weights, tokenizer, inputs, annotations, textures, training, evaluation, adapters, outputs and derivative redistribution. A card tag or code license cannot clear all of them. See the [model review](models.md) and [acquisition guide](assets.md). |

Read the governing text before deciding. Useful primary texts include [MPL](https://www.mozilla.org/en-US/MPL/2.0/), [GPL](https://www.gnu.org/licenses/gpl-3.0.html), [AGPL](https://www.gnu.org/licenses/agpl-3.0.html), [Creative Commons](https://creativecommons.org/share-your-work/cclicenses/) and [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Match the version in the pinned source. A generic link cannot supersede a recorded license.

## Acquisition sequence

Read the source and existing Forge implementation first. Prefer an existing dependency, a standard exchange format or an independent analytical implementation when it meets the same test. Before copying any file, document its source, symbols, dependency graph, intended delivery mode, exact rights, modifications and required notices. Compare an isolated example to an independent fixture, including failures and resource use. Keep unapproved material outside the checkout. Require owner and qualified licensing review before changing production dependencies or rights decisions.
