"""Compile every chemistry attachment point and check the apparatus connection rules."""
import json
from math import dist
import os
import re
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import PT_PER_CM, assemble, clear, inside, measure, records, route


def check_assembly_geometry():
    """Probe real transformed ports in the examples, in TeX points."""
    probes = {
        "gravity-filtration": "f-drain-edge receiver-wall-contact f-mouth paper-mouth paper-fold-contact rod-side-left rod-feed-left source-spout source-meniscus",
        "liquid-separation": "sep-drain-edge receiver-wall-contact",
        "volumetric-transfer": "rod-side-right v-rod-contact rod-tip v-mark rod-feed-left b-spout b-meniscus ready-mark ready-meniscus",
        "acid-base-titration": "tube-tip flask-mouth",
        "simple-distillation": "flask-branch-inlet t-bulb flask-bore-edge flask-mouth c-waterIn c-waterOut c-inlet c-outlet elbow-tip recv-mouth",
        "vacuum-filtration": "b-tip b-plate f-mouth f-bore-edge",
        "gas-train": "generator-out wash-inlet wash-outlet dry-in dry-out bag-in",
        "evaporation": "rod-tip dish-lip dish-base burner-flame support-top",
        "water-bath": "sample-base bath-meniscus sample-mouth bath-base",
        "electrolysis": "supply-minus supply-plus cell-left cell-right",
        "dialysis": "sample-hang sample-knot sample-bag rod-tip rod-handle bath-meniscus bath-mouth bath-base bath-spout",
        "sublimation": "stand-top dish-base dish-lip seat paper-center paper-right cover-mouth cover-tip heat-flame cotton",
    }
    tex = [r"\documentclass[multi=tikzpicture,border=1pt]{standalone}", r"\usepackage{utopialabtikz}", r"\begin{document}"]
    assemblies = records("chem-assemblies")
    assert {row["id"] for row in assemblies} == probes.keys()
    for assembly in assemblies:
        name = assembly["id"]
        extra = [r"\path let \p1=(" + anchor + r") in \pgfextra{\typeout{CHEMPOS/" + name
                 + "/" + anchor + r"/\x1/\y1}};" for anchor in probes.get(name, "").split()]
        tex.append(assembly["example"].replace(r"\end{tikzpicture}", "\n".join(extra + [r"\end{tikzpicture}"])))
    tex.append(r"\end{document}")
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "assemblies.tex").write_text("\n".join(tex), encoding="utf-8")
        env = {**os.environ, "TEXINPUTS": str(ROOT / "tex") + os.pathsep + os.environ.get("TEXINPUTS", "")}
        result = subprocess.run(["xelatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                                 "assemblies.tex"], cwd=tmp, env=env, capture_output=True, timeout=180)
        if result.returncode:
            raise RuntimeError(result.stdout.decode("utf-8", "replace")[-1800:])
        log = (tmp / "assemblies.log").read_text(encoding="utf-8", errors="replace")
    groups = {key: {} for key in probes}
    for group, name, x, y in re.findall(r"CHEMPOS/([\w-]+)/([\w-]+)/([-.0-9]+)pt/([-.0-9]+)pt", log):
        groups[group][name] = float(x), float(y)
    pairs = {
        "gravity-filtration": [("f-drain-edge", "receiver-wall-contact"), ("paper-fold-contact", "rod-side-left"),
                               ("source-spout", "rod-feed-left")],
        "liquid-separation": [("sep-drain-edge", "receiver-wall-contact")],
        "volumetric-transfer": [("v-rod-contact", "rod-side-right"), ("b-spout", "rod-feed-left"),
                                ("ready-mark", "ready-meniscus")],
        "sublimation": [("stand-top", "dish-base"), ("seat", "paper-center"), ("paper-center", "cover-mouth")],
    }
    for group, matches in pairs.items():
        for a, b in matches:
            assert dist(groups[group][a], groups[group][b]) < .035, (group, a, b)
    gravity, transfer = groups["gravity-filtration"], groups["volumetric-transfer"]
    assert 2 < gravity["f-mouth"][1] - gravity["paper-mouth"][1] < 5
    for parts, vessel in [(gravity, "source"), (transfer, "b")]:
        assert abs(parts[vessel + "-spout"][1] - parts[vessel + "-meniscus"][1]) < .035
    assert transfer["rod-tip"][1] < transfer["v-mark"][1]
    burette = groups["acid-base-titration"]
    assert abs(burette["tube-tip"][0] - burette["flask-mouth"][0]) < .035
    assert burette["tube-tip"][1] > burette["flask-mouth"][1]
    still = groups["simple-distillation"]
    assert abs(still["flask-branch-inlet"][1] - still["t-bulb"][1]) < .35
    assert still["c-waterIn"][1] < still["c-waterOut"][1] and still["c-inlet"][1] < still["c-outlet"][1]
    assert dist(still["recv-mouth"], still["elbow-tip"]) < .25
    vacuum = groups["vacuum-filtration"]
    assert vacuum["b-tip"][1] < vacuum["f-mouth"][1] < vacuum["b-plate"][1]
    # Widths of the inserted thermometer stem and Buchner funnel tube after scaling.
    for parts, flask, radius in [(still, "flask", .46 * .21), (vacuum, "f", .82 * .08)]:
        assert abs(parts[flask + "-bore-edge"][0] - parts[flask + "-mouth"][0] - radius * PT_PER_CM) < .035

    train = groups["gas-train"]
    gas_ports = [train[key][0] for key in ("generator-out", "wash-inlet", "wash-outlet", "dry-in", "dry-out", "bag-in")]
    assert all(left < right for left, right in zip(gas_ports, gas_ports[1:]))
    assert train["dry-in"][1] < train["dry-out"][1]
    evap = groups["evaporation"]
    assert evap["burner-flame"][1] < evap["support-top"][1] < evap["rod-tip"][1] < evap["dish-lip"][1]
    assert abs(evap["support-top"][1] - evap["dish-base"][1]) < 2
    bath = groups["water-bath"]
    assert bath["bath-base"][1] < bath["sample-base"][1] < bath["bath-meniscus"][1] < bath["sample-mouth"][1]
    cell = groups["electrolysis"]
    assert cell["supply-minus"][0] < cell["supply-plus"][0] and cell["cell-left"][0] < cell["cell-right"][0]
    assert min(cell["supply-minus"][1], cell["supply-plus"][1]) > max(cell["cell-left"][1], cell["cell-right"][1])

    dialysis = groups["dialysis"]
    left, right = dialysis["rod-tip"], dialysis["rod-handle"]
    assert abs(left[1] - right[1]) < .035
    assert dist(dialysis["sample-hang"], ((left[0]+right[0])/2, (left[1]+right[1])/2)) < .035
    assert left[0] < dialysis["bath-spout"][0] and right[0] > dialysis["bath-mouth"][0] + .66 * PT_PER_CM
    assert abs(left[1] - .043 * 1.06 * PT_PER_CM - dialysis["bath-mouth"][1]) < .5
    # The membrane extends 0.41 cm below its named centre and 0.315 cm to either side before scaling.
    assert dialysis["sample-bag"][1] - .41 * .85 * PT_PER_CM > dialysis["bath-base"][1]
    assert abs(dialysis["sample-bag"][0] - dialysis["bath-base"][0]) + .315 * .85 * PT_PER_CM < .61 * PT_PER_CM
    assert dialysis["sample-knot"][1] < dialysis["bath-meniscus"][1] < dialysis["sample-hang"][1]
    sublimation = groups["sublimation"]
    assert abs(sublimation["heat-flame"][0] - sublimation["dish-base"][0]) < 1.5
    assert sublimation["heat-flame"][1] < sublimation["dish-base"][1] < sublimation["cover-mouth"][1]
    assert abs(sublimation["dish-lip"][1] - sublimation["paper-center"][1]) < 1
    assert sublimation["paper-right"][0] - sublimation["cover-mouth"][0] > .63 * 1.065 * PT_PER_CM
    assert sublimation["cover-mouth"][1] < sublimation["cotton"][1] < sublimation["cover-tip"][1]
    assert abs(sublimation["cotton"][0] - sublimation["cover-tip"][0]) < .035
    return len(assemblies)


def main():
    assemblies = check_assembly_geometry()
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
    print(f"{assemblies} assembly examples, {len(chem)} chemistry entries, {ports} real ports; attachment, routing, flow reversal passed")


if __name__ == "__main__":
    main()
