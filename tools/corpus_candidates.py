"""Cache plausible figures on instrument-bearing pages. Candidates require visual review."""
import argparse
import hashlib
import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf
from PIL import Image

from corpus_collect import REPO
from corpus_index import csv_out, read_inventory, add_ocr_mentions, ocr_pages, instrument_pattern, vocabulary_version


def extract(job):
    root, scan_path = job
    sha = scan_path.stem
    output = root / "crops" / sha
    manifest = output / "candidates.json"
    overlays = ocr_pages(root, sha)
    signature = f"{vocabulary_version()}:{len(overlays)}"
    revision = output / "index-version.txt"
    if manifest.is_file() and revision.is_file() and revision.read_text() == signature:
        return
    scan = add_ocr_mentions(json.loads(scan_path.read_text(encoding="utf-8")), overlays, instrument_pattern())
    wanted = [p for p in scan.get("pages", []) if p["mentions"] and p["image_candidates"]]
    if not wanted and not manifest.is_file():
        return
    output.mkdir(exist_ok=True, parents=True)
    results = []
    with pymupdf.open(root / "papers" / (sha + ".pdf")) as doc:
        for page in wanted:
            p = doc[page["page"] - 1]
            for b in p.get_text("dict")["blocks"]:
                if b["type"] != 1:
                    continue
                location = [round(x, 2) for x in b["bbox"]]
                if not any(location == hit["bbox_pt"] for hit in page["image_candidates"]):
                    continue
                name = f"p{page['page']:03d}-b{b['number']:03d}"
                native = b["image"]
                output_file = output / (name + "." + b["ext"])
                output_file.write_bytes(native)
                if b.get("mask"):
                    alpha = Image.open(io.BytesIO(b["mask"])).convert("L")
                    im = Image.open(io.BytesIO(native))
                    if alpha.size == im.size:
                        im.putalpha(alpha)
                        im.save(output / (name + "-alpha.png"))
                    else:
                        # A PDF soft mask has its own coordinates and resolution.
                        # Preserve it untouched for a PDF renderer during visual review.
                        (output / (name + "-mask.png")).write_bytes(b["mask"])
                results.append(dict(page=page["page"], block=b["number"], file=output_file.name,
                                    bbox_pt=location, native_px=[b["width"],b["height"]],
                                    sha256=hashlib.sha256(native).hexdigest(),
                                    mentions_on_page=sorted({m["name"] for m in page["mentions"]}),
                                    status="needs_visual_identification"))
    manifest.write_text(json.dumps(results, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    revision.write_text(signature, encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    root = args.private.resolve()
    if root.is_relative_to(REPO):
        parser.error("private archive must be outside this checkout")
    scans = sorted((root / "scan").glob("*.json"))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for _ in pool.map(extract, ((root, scan) for scan in scans), chunksize=4):
            pass
    manifests = list((root / "crops").glob("*/candidates.json"))
    paper_ids = {r["sha256"]:r["id"] for r in read_inventory(root) if r.get("sha256")}
    locators = []
    for manifest in sorted(manifests):
        for im in json.loads(manifest.read_text(encoding="utf-8")):
            x0,y0,x1,y1 = im["bbox_pt"]
            w,h = im["native_px"]
            locators.append(dict(paper_id=paper_ids[manifest.parent.name], pdf_page=im["page"],
                                 image_block=im["block"], x0=x0, y0=y0, x1=x1, y1=y1,
                                 native_width_px=w, native_height_px=h, page_mentions="/".join(im["mentions_on_page"]),
                                 status="待核图"))
    if locators:
        csv_out(REPO / "sources/figure-candidate-locations.csv", list(locators[0]), locators)
    print(len(locators), "candidate image placements")


if __name__ == "__main__":
    main()
