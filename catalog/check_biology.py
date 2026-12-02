"""Check the biological models, public anchors, source variants and printed atlas."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import measure, records
from sync_bank import ocr_catalog


def check_meiosis_centromeres(model, stages):
    first = ("long-a", "long-b", "short-a", "short-b")
    daughters = tuple(f"{cell}-{size}" for cell in "ab" for size in ("long", "short"))
    separated = tuple(f"{cell}-{pole}-{size}" for cell in "ab" for pole in ("u", "d")
                      for size in ("long", "short"))
    nodes, probe_catalog = {}, {}
    for stage, anchors in zip(stages, (first,) * 3 + (daughters,) * 3 + (separated,) * 2, strict=True):
        name = stage["key"]
        probe_catalog[name] = {**model, "anchors": anchors}
        nodes[name] = {"instrument": name, "options": {"meiosis stage": name}}
    points = measure(nodes, probe_catalog)
    for stage in stages:
        name = stage["key"]
        centers = {tuple(points[name + "." + key]) for key in probe_catalog[name]["anchors"]}
        assert len(centers) == stage["visible_cells"] * stage["chromosomes_per_cell"], name
    for cell in "ab":
        for size in ("long", "short"):
            assert points[f"anaphase-ii.{cell}-u-{size}"][1] > points[f"anaphase-ii.{cell}-d-{size}"][1]


def main():
    entries = {r["id"]: r for r in records("instruments") if "biology" in r["subjects"]}
    scoped = ocr_catalog("biology")
    assert {r["id"] for r in scoped["instruments"]} == entries.keys()
    assert not scoped["meters"] and not scoped["assemblies"]
    evidence = json.loads((ROOT / "sources/biology-figures.json").read_text(encoding="utf-8"))
    figures = evidence["figures"]
    figure_ids = {row["id"] for row in figures}
    assert len(figure_ids) == len(figures)
    clarity = json.loads((ROOT / "sources/biology-clarity.json").read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in figures}
    reviews = {review["id"]: review for review in clarity["reviews"]}
    assert len(reviews) == len(clarity["reviews"])
    for review in reviews.values():
        rows = [by_id[key] for key in review["figure_ids"]]
        assert rows and [row["crop_sha256"] for row in rows] == review["source_crop_sha256"]
        assert all(row["clarity_review"] == review["id"] for row in rows)
        assert review["method"] and review["rounds"]
    reading_samples = clarity["reading_copies"]["images"]
    covered = {key for photo in reading_samples for key in photo["figure_ids"]}
    assert {row["id"] for row in figures if row["relation"] == "original-micrograph"} <= covered
    for photo in reading_samples:
        assert set(photo["figure_ids"]) <= figure_ids and len(photo["original_sha256"]) == 64
        w, h = photo["source_size"]
        width, height = photo["enhanced_size"]
        assert width >= w and height >= h and width * h == height * w
    papers = json.loads((ROOT / "sources/biology-paper-selection.json").read_text(encoding="utf-8"))["papers"]
    assert set().union(*(set(row["figure_ids"]) for row in papers)) == figure_ids
    for paper in papers:
        assert paper["regions"] and paper["kind"] in {"mock", "exam"}
        assert paper["source_url"].startswith("https://"), paper["title"]
        if paper["format"] == "pdf":
            assert paper["pages"] > 0 and len(paper["sha256"]) == 64, paper["title"]
        if paper["format"] == "page-images":
            assert len(paper["first_page_sha256"]) == 64 and min(paper["first_page_pixels"]) > 0
    models = {model["id"]: model["stages"] for model in evidence["teaching_models"]}
    stages = models["meiosis-cycle"]
    assert [s["chromosomes_per_cell"] for s in stages] == [4, 4, 4, 2, 2, 2, 4, 2]
    assert [s["visible_cells"] for s in stages] == [1, 1, 1, 2, 2, 2, 2, 4]
    check_meiosis_centromeres(entries["meiosis-cycle"], stages)
    for key in ("plant-mitosis", "animal-mitosis"):
        phase = {s["setting"]: s for s in models[key]}
        assert [phase[p]["drawn_count"] for p in ("interphase", "prophase", "metaphase", "anaphase", "telophase")] == [None, 4, 4, 8, None]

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
          f"{len(figures)} source records and {len(papers)} papers checked")


if __name__ == "__main__":
    main()
