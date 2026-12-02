"""Compile every chemistry attachment point and check the apparatus connection rules."""
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble, clear, inside, measure, records, route


def main():
    catalog = {row["id"]: row for row in records("instruments")}
    chem = [row for row in catalog.values() if "chemistry" in row["subjects"]]
    ports = 0
    # Small runs keep XeLaTeX diagnostics local to the relevant instruments.
    for offset in range(0, len(chem), 12):
        group = chem[offset:offset+12]
        objects = {f"n{i}": {"instrument": row["id"]} for i, row in enumerate(group)}
        measured = measure(objects, catalog)
        for i, row in enumerate(group):
            for port in row["anchors"]:
                assert f"n{i}.{port}" in measured, (row["id"], port)
                ports += 1

    spec = {"components": [{"name":"pot", "instrument":"beaker", "at":[3,4]},
                           {"name":"cone", "instrument":"funnel", "attach":{
                               "anchor":"tip", "to":"pot.mouth", "offset":[.55,-.17]}}]}
    source = assemble(spec)
    pos = re.search(r"\(cone\) at \(([-.\d]+),([-.\d]+)\)", source)
    assert pos and abs(float(pos[1])-3.55) < .001 and abs(float(pos[2])-5.33) < .001
    boxes = [(1., -1., 3., 1.)]
    path = route((0., 0.), (4., 0.), boxes)
    assert all(not inside(p, boxes[0]) for p in path)
    assert all(clear(a,b,boxes) for a,b in zip(path, path[1:]))
    custom = json.loads((ROOT / "examples/series-washing.json").read_text(encoding="utf-8"))
    result = assemble(custom)
    assert result.count("lab glass link") == 2 and "first-outlet" in result and "second-inlet" in result
    custom["connections"][0].update({"from":"second.inlet", "to":"first.outlet", "via":[[3.0,3.1],[.85,3.1]]})
    result = assemble(custom)
    assert result.index("second-inlet") < result.index("first-outlet")
    print(f"{len(chem)} chemistry entries, {ports} real ports; attachment, routing, flow reversal passed")


if __name__ == "__main__":
    main()
