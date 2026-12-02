"""Rank regions made of vector paths on exam pages mentioning electrical meters."""
import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from corpus_collect import REPO
from corpus_index import ocr_pages, read_inventory


METER = ("多用电表", "万用表", "电流表", "电压表", "微安表", "毫安表", "欧姆表", "表盘", "指针", "电流计")
GLASS = ("容量瓶", "分液漏斗", "烧杯", "漏斗", "萃取", "定容", "量筒", "试管", "滴定管")


def run(job):
    root, sha, topic = job
    names = METER if topic == "meter" else GLASS
    minimum = 20 if topic == "meter" else 8
    scan = json.loads((root / "scan" / (sha + ".json")).read_text(encoding="utf-8"))
    ocr = ocr_pages(root, sha)
    hits = []
    with pymupdf.open(root / "papers" / (sha + ".pdf")) as doc:
        for data in scan["pages"]:
            number = data["page"]
            words = [m["name"] for m in data["mentions"]] + [t for _,t in ocr.get(number, [])]
            if not any(k in t for t in words for k in names):
                continue
            page = doc[number-1]
            all_paths = page.get_drawings()
            if not all_paths or sum(len(path["items"]) for path in all_paths) < minimum:
                continue
            for box in page.cluster_drawings(drawings=all_paths, x_tolerance=3, y_tolerance=3):
                if (box.width < 30 or box.height < 20 or box.width > 480 or box.height > 400
                        or box.y1 < 50 or box.y0 > page.rect.height * .94):
                    continue
                shapes = [path for path in all_paths if box.contains(path["rect"])]
                items = [item for path in shapes for item in path["items"]]
                if len(items) < minimum:
                    continue
                angles = []
                for item in items:
                    if item[0] != "l":
                        continue
                    a, b = item[1], item[2]
                    if 1 < abs(a - b) < 17:
                        angles.append(round((math.degrees(math.atan2(b.y-a.y,b.x-a.x)) % 180) / 10))
                if topic == "meter" and len(set(angles)) < 4 and sum(item[0] == "c" for item in items) < 5:
                    continue
                score = len(set(angles)) * 4 + min(len(angles), 60) + min(sum(i[0]=="c" for i in items), 15)
                hits.append(dict(sha256=sha,page=number,bbox_pt=list(box),score=score,
                                 paths=len(shapes),segments=len(items),angle_bins=len(set(angles))))
    return hits


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("private", type=Path)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--topic", choices=("meter", "glass"), default="meter")
    args = p.parse_args()
    root = args.private.resolve()
    if root.is_relative_to(REPO):
        p.error("use a private archive outside this checkout")
    folder = root / ("vector-review" if args.topic == "meter" else "glass-vector-review")
    folder.mkdir(exist_ok=True)
    records = {r["sha256"]: r for r in read_inventory(root) if r.get("sha256")}
    with ProcessPoolExecutor(args.workers) as pool:
        batches = pool.map(run, ((root,sha,args.topic) for sha in records), chunksize=3)
        rows = sorted((r for batch in batches for r in batch), key=lambda v:-v["score"])
    previews = []
    for i,row in enumerate(rows):
        paper = records[row["sha256"]]
        row.update(id=i,paper_id=paper["id"],title=paper["title"])
        with pymupdf.open(root/"papers"/(row["sha256"]+".pdf")) as doc:
            page = doc[row["page"]-1]
            box = (pymupdf.Rect(row["bbox_pt"]) + (-4,-4,4,4)) & page.rect
            pix = page.get_pixmap(matrix=pymupdf.Matrix(2,2), clip=box)
            im = Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            im.thumbnail((178,90))
            previews.append(im)
    (folder/"regions.json").write_text(json.dumps(rows,ensure_ascii=False), encoding="utf-8")
    font = ImageFont.load_default()
    for base in range(0,len(rows),36):
        sheet = Image.new("RGB",(1080,660),"white")
        pen = ImageDraw.Draw(sheet)
        for j,im in enumerate(previews[base:base+36]):
            x,y=j%6*180,j//6*110
            sheet.paste(im,(x,y+15))
            pen.text((x,y),str(base+j),fill="darkred",font=font)
        sheet.save(folder/f"sheet-{base//36:02d}.jpg")
    print(len(rows), "vector candidates")


if __name__ == "__main__":
    main()
