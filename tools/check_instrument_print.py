"""Check the catalogue drawings at two print resolutions. Outputs stay in the chosen directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
import os
import re
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageFilter
import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "catalog" / (name + ".json")).read_text(encoding="utf-8"))


def drawings():
    for item in read("instruments"):
        if {"physics", "chemistry"}.intersection(item["subjects"]):
            yield "instrument", item, item["example"]
    for item in read("meter-scales"):
        yield "meter", item, r"\UtopiaMeter{" + item["id"] + "}{device}{" + str(item["default_reading"]) + "}"
    for item in read("chem-assemblies"):
        yield "assembly", item, item["example"]


def raster(page, width_mm, dpi):
    # Fit a whole drawing at a known printed width, using one isotropic scale.
    scale = width_mm * dpi / (25.4 * page.rect.width)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def ink_retention(large, small):
    # Count dark 300 dpi ink that still has a nearby dark mark in the 150 dpi proof.
    low_ink = small.point(lambda v: 255 if v < 180 else 0).filter(ImageFilter.MaxFilter(3))
    nearby = np.asarray(low_ink.resize(large.size, Image.Resampling.NEAREST)) != 0
    ink = np.asarray(large) < 160
    return round(float(nearby[ink].mean()), 4) if ink.any() else 0


def check_face_numbers(page, row, kind):
    calibrated = {"galvanometer": [-300, -200, -100, 0, 100, 200, 300],
                  "microammeter": [0, 20, 40, 60, 80, 100],
                  "milliammeter": [0, 10, 20, 30, 40, 50], "multimeter": [0, 10, 20, 30, 40, 50]}
    if kind == "meter":
        scales = row["shared_scales"]
        expected = [n for scale in scales for n in scale["label_values"]] if scales else row["label_values"]
        if row["mode"] == "OHM":
            expected = expected + row["label_values"]
    else:
        expected = calibrated.get(row["id"], [])
    if not expected:
        return
    printed = page.get_text().replace("−", "-").replace(",", "")
    values = set(re.findall(r"-?\d+(?:\.\d+)?|∞", printed))
    labels = {float(n) if n != "∞" else n for n in values}
    absent = set(expected) - labels
    if absent:
        raise ValueError(f"{row['id']}: missing printed graduation(s) {absent}; PDF text {printed!r}")


def inspect(page, row, kind, directory, page_number):
    if not page.get_drawings() or page.get_images():
        raise ValueError("Expected native drawing: " + row["id"])
    check_face_numbers(page, row, kind)
    native = page.rect.width * 25.4 / 72
    # A compact trial layout, independent of any source-specific exam width.
    nominal = 80 if kind == "assembly" else 60 if kind == "meter" else 48
    trial = min(native, nominal)
    spans = [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", [])
             for s in ln["spans"] if s["text"].strip()]
    text_size = min((s["size"] for s in spans), default=None)
    at_trial = text_size * trial / native if text_size else None
    # A small type size prompts a second proof, not a claim about the original paper.
    second = max(trial, min(110, trial * 5.5 / at_trial)) if at_trial and at_trial < 5.5 else trial
    results = []
    for width in (trial, second):
        hi, lo = raster(page, width, 300), raster(page, width, 150)
        if not np.any(np.asarray(lo) < 180):
            raise ValueError("No surviving ink: " + row["id"])
        results.append({"width_mm": round(width, 2), "min_text_pt": round(text_size * width / native, 2) if text_size else None,
                        "ink_retention": ink_retention(hi, lo)})
    # The final 150 dpi page can be checked directly or placed at the reported width.
    lo.save(directory / f"{kind}-{row['id']}.png")
    return {"id": row["id"], "group": kind, "name": row.get("name", row["id"]), "native_width_mm": round(native, 2),
            "pdf": directory.name + "/drawings.pdf", "page": page_number, "compact": results[0], "second": results[1]}


def batch(job, output):
    index, group = job
    directory = output / f"batch-{index:02d}"
    directory.mkdir(parents=True, exist_ok=True)
    lines = [r"\documentclass[multi=tikzpicture,border=1bp]{standalone}", r"\usepackage[UTF8]{ctex}",
             r"\usepackage{utopialabtikz}", r"\begin{document}"]
    contacts = {"gravity-filtration": "f", "liquid-separation": "sep"}
    for category, row, latex in group:
        if category == "assembly" and row["id"] in contacts:
            probe = (r"\path let \p1=(receiver-wall-contact), \p2=(" + contacts[row["id"]]
                     + r"-drain-edge) in \pgfextra{\typeout{CONTACT/" + row["id"] + r"/\x1/\y1/\x2/\y2}};")
            latex = latex.replace(r"\end{tikzpicture}", probe + "\n" + r"\end{tikzpicture}")
        lines.append(latex if category == "assembly" else r"\begin{tikzpicture}" + latex + r"\end{tikzpicture}")
    lines.append(r"\end{document}")
    (directory / "drawings.tex").write_text("\n".join(lines), encoding="utf-8")
    env = {**os.environ, "TEXINPUTS": str(ROOT / "tex") + os.pathsep + os.environ.get("TEXINPUTS", "")}
    result = subprocess.run(["xelatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "drawings.tex"],
                            cwd=directory, env=env, capture_output=True, timeout=300)
    log = (directory / "drawings.log").read_text(encoding="utf-8", errors="replace")
    if result.returncode or "Missing character:" in log:
        raise RuntimeError(f"Check {directory / 'drawings.log'}")
    for category, row, _ in group:
        if category != "assembly" or row["id"] not in contacts:
            continue
        match = re.search(r"CONTACT/" + row["id"] + r"/([\d.-]+)pt/([\d.-]+)pt/([\d.-]+)pt/([\d.-]+)pt", log)
        if not match:
            raise ValueError("Missing apparatus contact measurement: " + row["id"])
        x, y, u, v = map(float, match.groups())
        if abs(x-u) > .05 or abs(y-v) > .05:
            raise ValueError(f"{row['id']}: tip misses beaker at ({x-u:.3f}, {y-v:.3f}) pt")
    with pymupdf.open(directory / "drawings.pdf") as doc:
        if len(doc) != len(group):
            raise ValueError(f"{directory}: {len(doc)} pages for {len(group)} drawings")
        return [inspect(page, row, category, directory, j + 1)
                for j, (page, (category, row, _)) in enumerate(zip(doc, group))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    items = list(drawings())
    jobs = list(enumerate(items[start:start+18] for start in range(0, len(items), 18)))
    with ThreadPoolExecutor(args.jobs) as pool:
        results = [r for chunk in pool.map(partial(batch, output=args.output.resolve()), jobs) for r in chunk]
    report = {"method": "Catalogue examples, native vector PDF, 300/150 dpi. Compact width caps (mm): instrument 48, meter 60, assembly 80. Font sizes below 5.5 pt prompt a second proof up to 110 mm. The ink statistic measures print survival, not source fidelity. Outlined labels require visual inspection.", "drawings": results}
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} native drawings proofed at 300 and 150 dpi")


if __name__ == "__main__":
    main()
