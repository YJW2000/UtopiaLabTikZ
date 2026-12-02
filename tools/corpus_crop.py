"""Preserve native pixels for a figure explicitly selected during source-page review."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

import pymupdf
from PIL import Image

from corpus_collect import REPO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("selection", type=Path, help="CSV with paper_id, page, block, question, section, figure, names")
    args = parser.parse_args()
    root = args.archive.resolve()
    if root.is_relative_to(REPO):
        parser.error("use the private archive for original reference pixels")
    with args.selection.open(encoding="utf-8-sig") as source:
        selections = list(csv.DictReader(source))
    for item in selections:
        paper = json.loads((root / "inventory" / (item["paper_id"] + ".json")).read_text(encoding="utf-8"))
        source_file = root / "papers" / (paper["sha256"] + ".pdf")
        if hashlib.sha256(source_file.read_bytes()).hexdigest() != paper["sha256"]:
            raise ValueError("source checksum mismatch")
        page_no, block_no = int(item["page"]), int(item["block"])
        with pymupdf.open(source_file) as doc:
            page = doc[page_no - 1]
            block = next(b for b in page.get_text("dict")["blocks"] if b["number"] == block_no)
            if block["type"] != 1:
                raise ValueError(f"wrong block type in {item['paper_id']} page {page_no}")
            bitmap = Image.open(io.BytesIO(block["image"]))
            if block.get("mask"):
                bitmap.putalpha(Image.open(io.BytesIO(block["mask"])).convert("L"))
            directory = root / "verified" / paper["id"]
            directory.mkdir(parents=True, exist_ok=True)
            destination = directory / (item["figure"] + ".png")
            bitmap.save(destination)
            details = dict(paper_id=paper["id"], sha256=paper["sha256"], pdf_page=page_no,
                           question=item["question"], section=item["section"], native_extracted=True,
                           image_block=block_no, bbox_pt=block["bbox"], source_px=list(bitmap.size),
                           names=item["names"].split("/"), page_url=paper["page_url"],
                           file_url=paper["file_url"], figure=item["figure"],
                           archive_member=paper.get("archive_member",""))
            destination.with_suffix(".json").write_text(json.dumps(details, ensure_ascii=False, indent=2),
                                                         encoding="utf-8")
            print(destination.name, bitmap.size)


if __name__ == "__main__":
    main()
