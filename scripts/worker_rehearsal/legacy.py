"""Read the control planner's contexts. No claims, launch or supplied base."""
from scripts import plan, returns

SAMPLES = ("14.001", "14.002", "14.003", "15.001", "14B.001")


def diagnosis(key, jobs, record, products):
    packet = plan.context_packet(key, jobs, record, products=products)
    batch = int(str(packet["set"]).rstrip("B"))
    predecessor = f"{batch - 1}B.001"
    result = dict(id=key, batch=packet["set"], product=packet["product_sha"],
                  where=packet["where"], inputs=packet["inputs"],
                  proposals=packet.get("overlaps", []), preview=True,
                  verify=f"python3 -B scripts/plan.py --context {key}")
    if not result["product"]:
        result.update(missing=predecessor, status="working source unverified",
                      owner=f"{predecessor} integrator",
                      repair="Reconcile the preceding handoff on current CONTROL.")
        if batch == 11:
            result.update(owner="CONTROL maintainer with 10B.001 integrator",
                          repair="Check the pinned Set 11 source and full ancestry. "
                                 "A separate 10B receipt is unnecessary.")
        return result
    if batch == 11:
        result["package"] = packet["package_source_sha"]
    if key in SAMPLES:
        result["lookup"] = f"python3.12 -B docs/engineering/research/lookup.py {key}"
        result["recovery"] = "docs/reports/ops-verified-set-delivery/RECOVERY.md"
    if key in ("14.003", "14B.001"):
        result["hold"] = "Laptop and licensed physical supplier evidence outstanding"
    if key == "14B.001":
        result["owner"] = "14B.001 integrator and separate reviewer"
        result["workers"] = {
            k: returns.validate(returns.parse(raw), k)["status"] if raw else "unverified"
            for k, raw in zip(packet["inputs"], returns.main_blobs(
                plan.ROOT, map(returns.path, packet["inputs"])), strict=True)
        }
    return result
