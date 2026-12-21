import json, sys
import os; sys.path.insert(0, os.environ.get("USDCORE_PATH", "/tmp/usdcore"))
from pxr import Usd, UsdGeom, Gf
stage = Usd.Stage.Open(sys.argv[1])
mpu = UsdGeom.GetStageMetersPerUnit(stage)
cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render])
out = {"metersPerUnit": mpu, "prims": {}}
for prim in stage.Traverse():
    if prim.GetName() in ("Scene", "Geom"):
        continue
    xf = UsdGeom.Xformable(prim)
    xformed = xf.GetLocalTransformation(Usd.TimeCode.Default())
    try:
        bound = cache.ComputeWorldBound(prim)
        rng = bound.ComputeAlignedBox()
        sz_m = [ (rng.GetMax()[i]-rng.GetMin()[i]) * mpu for i in range(3) ]
    except Exception as e:
        sz_m = f"ERR {e}"
    out["prims"][str(prim.GetPath())] = {
        "translate_m": [xformed.ExtractTranslation()[i]*mpu for i in range(3)],
        "world_size_m": sz_m,
    }
print(json.dumps(out, indent=2))
