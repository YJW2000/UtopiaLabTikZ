"""Recognize Chinese page scans offline using the Windows OCR language pack (winsdk)."""
import argparse
import asyncio
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf

from corpus_collect import REPO


async def recognize(root, sha, pages):
    from winsdk.windows.globalization import Language
    from winsdk.windows.graphics.imaging import BitmapDecoder
    from winsdk.windows.media.ocr import OcrEngine
    from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = OcrEngine.try_create_from_language(Language("zh-Hans-CN"))
    if engine is None:
        raise RuntimeError("The Windows Simplified Chinese OCR pack is required")
    results = []
    with pymupdf.open(root / "papers" / (sha + ".pdf")) as document:
        for page_number in pages:
            page = document[page_number - 1]
            scale = min(2.2, 1750 / max(page.rect.width, page.rect.height))
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False,
                                     colorspace=pymupdf.csGRAY)
            lines = []
            with InMemoryRandomAccessStream() as stream:
                with DataWriter(stream.get_output_stream_at(0)) as writer:
                    writer.write_bytes(pixmap.tobytes("png"))
                    await writer.store_async()
                    await writer.flush_async()
                    stream.seek(0)
                    decoder = await BitmapDecoder.create_async(stream)
                    with await decoder.get_software_bitmap_async() as bitmap:
                        result = await engine.recognize_async(bitmap)
                        for line in result.lines:
                            boxes = [w.bounding_rect for w in line.words]
                            if not boxes:
                                continue
                            bbox = (min(b.x for b in boxes), min(b.y for b in boxes),
                                    max(b.x + b.width for b in boxes), max(b.y + b.height for b in boxes))
                            lines.append([[round(x / scale, 2) for x in bbox], line.text.replace(" ", "")])
            results.append({"page": page_number, "lines": lines})
    return results


def process(job):
    root, sha, pages = job
    output = root / "ocr" / (sha + ".json")
    old = {}
    if output.is_file():
        old = {p["page"]: p for p in json.loads(output.read_text(encoding="utf-8"))}
    remaining = [n for n in pages if n not in old]
    if not remaining:
        return 0
    for p in asyncio.run(recognize(root, sha, remaining)):
        old[p["page"]] = p
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps([old[n] for n in sorted(old)], ensure_ascii=False,
                               separators=(",", ":")), encoding="utf-8")
    temp.replace(output)
    return len(remaining)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--all-pages", action="store_true")
    args = parser.parse_args()
    root = args.private.resolve()
    if root.is_relative_to(REPO):
        parser.error("private archive must be outside this checkout")
    (root / "ocr").mkdir(parents=True,exist_ok=True)
    jobs = []
    for f in sorted((root / "scan").glob("*.json")):
        scan = json.loads(f.read_text(encoding="utf-8"))
        pages = [p["page"] for p in scan.get("pages", []) if args.all_pages or p["text_chars"] < 100]
        if pages:
            jobs.append((root, f.stem, pages))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        print("New OCR pages", sum(pool.map(process, jobs, chunksize=1)))


if __name__ == "__main__":
    main()
