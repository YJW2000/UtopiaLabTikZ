"""Reacquire selected published sources into a private archive and verify downloaded bytes."""
import argparse
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

import pymupdf

from corpus_collect import REPO, digest, fetch, persist_pdf


def zip_member(data, name):
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        for member in pack.infolist():
            candidates = [member.filename.rsplit("/", 1)[-1]]
            try:
                candidates.append(candidates[0].encode("cp437").decode("gbk"))
            except UnicodeError:
                pass
            if name in candidates:
                return pack.read(member)
    raise ValueError(f"Archive member not found: {name}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("paper_id", nargs="+")
    args = p.parse_args()
    root = args.archive.resolve()
    if root.is_relative_to(REPO):
        p.error("private archive must be outside this checkout")
    for name in ("cache", "papers", "inventory"):
        (root / name).mkdir(parents=True, exist_ok=True)
    with (REPO/"sources/papers.csv").open(encoding="utf-8-sig") as f:
        papers = {r["id"]:r for r in csv.DictReader(f)}
    images = defaultdict(list)
    with (REPO/"sources/source-page-images.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            images[r["paper_id"]].append(r)
    for ident in args.paper_id:
        origin = papers[ident]
        info = {k:origin[k] for k in ("id","category","region","title","host","page_url","file_url","discovery_url")}
        info.update(year=int(origin["year"]), subjects=origin["subjects"].split("/"))
        if origin["status"] == "public_page_images_opened":
            with pymupdf.open() as joined:
                for row in sorted(images[ident], key=lambda r:int(r["pdf_page"])):
                    raw = fetch(row["source_image_url"],root,"image")
                    if row["source_image_sha256"] != digest(raw):
                        raise ValueError("source page image was changed")
                    with pymupdf.open(stream=raw) as bitmap, pymupdf.open(stream=bitmap.convert_to_pdf(),filetype="pdf") as page:
                        joined.insert_pdf(page)
                persist_pdf(info, joined.tobytes(garbage=3,deflate=True,no_new_id=True), root)
            info.update(status="public_page_images_opened", public_image_urls=[r["source_image_url"] for r in images[ident]])
        elif origin["status"] == "pdf_opened":
            member = origin.get("archive_member")
            info["expected_sha256"] = origin["sha256"]
            raw = fetch(origin["file_url"],root,"zip" if member else "pdf")
            if member:
                info["archive_member"] = member
                raw = zip_member(raw,member)
            persist_pdf(info,raw,root)
        else:
            raise ValueError(f"No examined document for {ident}")
        target = root / "inventory" / (ident+".json")
        if not target.exists():
            target.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
        print(ident,info["status"],info["sha256"])


if __name__ == "__main__":
    main()
