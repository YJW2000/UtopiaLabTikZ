"""Export reviewed PDF coordinate rectangles, retaining source vectors and transparency."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import pymupdf

from corpus_collect import REPO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("selection", type=Path)
    args = parser.parse_args()
    root = args.archive.resolve()
    if root.is_relative_to(REPO):
        parser.error("private originals must be outside the checkout")
    with args.selection.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    for r in rows:
        paper = json.loads((root / "inventory" / (r["paper_id"] + ".json")).read_text(encoding="utf-8"))
        path = root / "papers" / (paper["sha256"] + ".pdf")
        if hashlib.sha256(path.read_bytes()).hexdigest() != paper["sha256"]:
            raise ValueError("source checksum mismatch")
        destination = root / "verified" / r["paper_id"] / r["figure"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        with pymupdf.open(path) as document:
            page = document[int(r["page"]) - 1]
            rect = pymupdf.Rect([float(r[k]) for k in ("x0","y0","x1","y1")])
            if rect.is_empty or not page.rect.contains(rect):
                raise ValueError("selection is outside the source page")
            with pymupdf.open() as clip:
                output = clip.new_page(width=rect.width, height=rect.height)
                output.show_pdf_page(output.rect, document, page.number, clip=rect)
                clip.save(destination.with_suffix(".pdf"), garbage=4, deflate=True)
                output.get_pixmap(dpi=300).save(destination.with_suffix(".png"))
            shapes = [d for d in page.get_drawings() if rect.contains(d["rect"])]
            used = {o[0]:o[1] for o in page.get_images()}
            overlays = []
            for im in page.get_image_info(xrefs=True):
                if not (pymupdf.Rect(im["bbox"]) & rect).get_area():
                    continue
                xr = im["xref"]
                mask = used.get(xr, 0)
                invisible = bool(mask) and not any(pymupdf.Pixmap(document, mask).samples)
                overlays.append(dict(xref=xr, softmask=mask, all_softmask_pixels_zero=invisible,
                                     bbox_pt=list(im["bbox"])))
            details = dict(paper_id=r["paper_id"], sha256=paper["sha256"], pdf_page=int(r["page"]),
                           question=r["question"], section=r["section"], bbox_pt=list(rect), figure=r["figure"],
                           names=r["names"].split("/"), native_extracted=False, source_pdf_crop=True,
                           vector_paths_inside=len(shapes), vector_segments_inside=sum(len(s["items"]) for s in shapes),
                           intersecting_image_objects=overlays, page_url=paper["page_url"],file_url=paper["file_url"])
            destination.with_suffix(".json").write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")
            print(destination, len(shapes), "paths")


if __name__ == "__main__":
    main()
