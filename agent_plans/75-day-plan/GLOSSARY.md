# How to read the schedule

| Term | Meaning |
| --- | --- |
| Assignment or card | A numbered product outcome, 001–150. The command-line option is `--card`. A roadmap ID such as 00B belongs to a separate engineering plan. |
| Review job | An isolated piece of evidence or a proposed diff. P01–P24 can be assigned independently. They add no new numbers to the product schedule. |
| Prerequisite | An earlier assignment the owner must have accepted. A cleared prerequisite alone cannot open a blocked assignment. |
| Set and round | Sets group related rounds. Each round is an earliest dependency level. Availability depends on the actual register, review state and shared files. |
| Product SHA | The precise Git commit identifying the approved software. A branch name can move. |
| Plan checkout | The separate checkout with current owner decisions, evidence and dispatcher. Its HEAD can differ from the product SHA. |
| Defect | A reproducible failure listed in [MISTAKES.md](MISTAKES.md), such as F15. Return related failures to the same assignment. |
| Accepted | An owner decision supported by evidence on a receiving revision. Scope and exceptions still apply. |

## What the dispatcher means

| Output | What to do |
| --- | --- |
| Hold | The current plan has no approved product. Check whether the intended plan checkout is current. |
| Waiting | One or more prerequisite decisions are missing. |
| Blocked | A recorded obstacle must be resolved. The owner decides the next state. |
| In review | Review the existing submission against accepted inputs. |
| Assigned | Respect the existing owner. |
| Ready | The assignment was Planned or Returned and its input decisions are present. Run `--prompt` to check Git ancestry before assigning implementation. |
| Accepted | Reuse the evidence and receiving code. Report any regression to the same ID. |

## Example

```sh
python3 -B agent_plans/75-day-plan/dispatch.py --card 007
python3 -B agent_plans/75-day-plan/dispatch.py --prompt 007
```

At the 14 December snapshot, 003 and 005 are accepted. 007 is still Blocked. The second command correctly exits 2. [PR #49](https://github.com/Enigmaticzain/szm_forge/pull/49) supplies code to review. The [integration findings](INTEGRATION_REVIEW.md) explain its failed browser test and the seven paths needing integration. Use [P05–P10](PARALLEL.md) for that work.
