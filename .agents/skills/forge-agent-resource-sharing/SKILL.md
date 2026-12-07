---
name: forge-agent-resource-sharing
description: Coordinate SZM Forge tasks across authorized agents and cloud compute without extra paid spend; use for handoffs, quota limits, and offloading builds or numerical jobs.
---

Read `docs/agent-resource-sharing/README.md` for the current routing and security contract. Inspect actual active plan, Git worktree, and relevant graph queries before editing. Keep changes bounded and disjoint. Use existing CI for tests, authorized Colab/Kaggle only for suitable approved jobs, and local tools for lightweight tasks. When quota is low or work changes hands, run `python3 scripts/agent_handoff.py --task TASK-ID`, fill and sanitize the local record. Do not treat an installed client as proof of cloud access. Never buy credits, bypass quotas, upload secrets or automatically push to main.
