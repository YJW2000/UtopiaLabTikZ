"""Check the biological models, public anchors, source variants and printed atlas."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import measure, records
from sync_bank import ocr_catalog


def main():
    entries = {r["id"]: r for r in records("instruments") if "biology" in r["subjects"]}
    scoped = ocr_catalog("biology")
    assert {r["id"] for r in scoped["instruments"]} == entries.keys()
    assert not scoped["meters"] and not scoped["assemblies"]
    figures = json.loads((ROOT / "sources/biology-figures.json").read_text(encoding="utf-8"))["figures"]
    for row in figures:
        assert row["visual_source"].startswith("https://") and row["question"]
        assert set(row["instruments"]) <= entries.keys(), row["id"]
        if row["relation"] == "source-variant":
            assert row["instruments"], row["id"]
    atlas = (ROOT / "examples/biology-atlas.tex").read_text(encoding="utf-8")
    missing = [key for key in entries if "{lab/" + key + "}" not in atlas]
    assert not missing, missing

    names = list(entries)
    for start in range(0, len(names), 12):
        nodes = {key: {"instrument": key} for key in names[start:start+12]}
        points = measure(nodes, entries)
        for key in nodes:
            for anchor in entries[key]["anchors"]:
                assert f"{key}.{anchor}" in points, (key, anchor)
    nodes = {"equal": {"instrument": "funnel-osmometer", "options": {"osmotic head": 0}},
             "raised": {"instrument": "funnel-osmometer", "options": {"osmotic head": .605}}}
    points = measure(nodes, entries)
    assert abs(points["equal.inside"][1] - points["equal.outside"][1]) < .001
    assert points["raised.inside"][1] > points["raised.outside"][1]
    print(f"{len(names)} models, {sum(len(r['anchors']) for r in entries.values())} anchors, "
          f"{len(figures)} source records checked")


if __name__ == "__main__":
    main()
