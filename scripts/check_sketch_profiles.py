"""Additional HTTP regression checks for native desktop, CAD and Node previews."""
import argparse
import copy
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def preview(url, sketch, case, expected=None):
    request = Request(url, data=json.dumps({"sketch": sketch, "distance": .007}).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=15) as response:
            status, body = response.status, json.load(response)
    except HTTPError as error:
        status, body = error.code, json.load(error)
    if expected is None:
        ok = (status == 422 and "volume_m3" not in body
              and body.get("detail", {}).get("code") == "invalid_sketch_profile")
    else:
        ok = (status == 200 and body.get("ok") is True
              and math.isclose(body["volume_m3"] * 1e9, expected, rel_tol=1e-7))
    if not ok:
        raise SystemExit(f"{url} {case}: expected {expected} mm^3 or rejection if None, got {status} {body}")


def check(url, model=None):
    for unit, scale in (("mm", 1), ("m", 1000)):
        def point(x, y):
            return [x / scale, y / scale]

        points = [point(x, y) for x, y in
                  [(0, .02), (37, .02), (37, 13.02), (0, 13.02), (0, .03)]]
        edges = [dict(id=i, type="line", p1=a, p2=b)
                 for i, (a, b) in enumerate(zip(points, points[1:]), 1)]
        sketch = {"units": unit, "entities": edges}
        preview(url, sketch, "translated seam", 3367)
        edges[1]["p1"], edges[1]["p2"] = edges[1]["p2"], edges[1]["p1"]
        edges[0], edges[2] = edges[2], edges[0]
        preview(url, sketch, "unordered", 3367)
        edges.append(dict(id=5, type="line", p1=points[0], p2=points[2], construction=True))
        preview(url, sketch, "construction", 3367)
        edges[-1]["construction"] = False
        preview(url, sketch, "extra real edge")
        edges[-1] = dict(id=5, type="circle", p1=point(5, 5), p2=point(7, 5))
        preview(url, sketch, "unsupported hole")
        edges.pop()
        edges[1]["p2"] = point(37.04, .06)
        preview(url, sketch, "internal diagonal gap")
        edges[1]["p2"] = points[1]
        edges.pop()
        preview(url, sketch, "open rectangle")
    if model is not None:
        original = json.loads(Path(model).read_text(encoding="utf-8"))
        preview(url, {"units": "mm", "model": original}, "constrained control", 42000)
        opened = copy.deepcopy(original)
        opened["entities"].pop()
        preview(url, opened, "open model")
        preview(url, {"units": "mm", "model": opened}, "open nested model")
    print(f"{url} passed {17 if model else 14} profile checks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plate", help="100 by 60 mm constrained plate JSON")
    parser.add_argument("url", nargs="+")
    args = parser.parse_args()
    for endpoint in args.url:
        check(endpoint, args.plate)
