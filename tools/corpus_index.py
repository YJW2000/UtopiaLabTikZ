"""Inspect private PDFs and publish locators and provenance without redistributing exam figures."""
import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf

REPO = Path(__file__).resolve().parents[1]
SUBJECTS = ("数学", "物理", "化学", "生物")
# Synonyms include terms for instruments which currently have no TikZ implementation.
VOCAB = """
电压表 电流表 毫安表 微安表 安培表 伏特表 毫安计 微安计
多用电表 万用电表 万用表 欧姆表 电流计 灵敏电流计 检流计
数字电表 数字电压表 数字多用表 数字万用表 指针式多用电表
表笔 欧姆调零旋钮 接线柱 电阻箱 滑动变阻器 电源 电池盒 干电池
电压传感器 电流传感器 电能表 示波器 恒流源 开关 电键
烧杯 量杯 烧瓶 蒸馏瓶 蒸馏烧瓶 圆底烧瓶 平底烧瓶 三颈烧瓶 三口烧瓶
锥形瓶 容量瓶 集气瓶 广口瓶 细口瓶 试剂瓶 滴瓶 洗气瓶 洗瓶
量筒 滴定管 酸式滴定管 碱式滴定管 移液管 胶头滴管 滴管
试管夹 试管架 离心管 试管 具支试管 普通漏斗 分液漏斗 长颈漏斗 恒压滴液漏斗
滴液漏斗 布氏漏斗 玻璃漏斗 过滤漏斗 蒸馏头 球形冷凝管 直形冷凝管 冷凝管
蒸发皿 表面皿 坩埚钳 瓷坩埚 坩埚 燃烧匙 干燥管 干燥器
酒精灯 酒精喷灯 铁架台 铁夹 铁圈 水浴锅 水浴槽 恒温槽 水浴箱 水槽
天平 托盘天平 电子天平 电子秤 药匙 玻璃棒 三脚架 石棉网 陶土网
导气管 橡胶塞 橡皮塞 玻璃塞 玻璃管 启普发生器 抽滤瓶 漏斗架
温度计 温度传感器 气压计 U形管 U型管 注射器 分馏柱 安全瓶
白瓷板 滴定台 滴定夹 电热套 玻璃电极 盐桥
显微镜 电子显微镜 体视显微镜 生物显微镜 显微镜目镜 物镜
载玻片 盖玻片 血细胞计数板 血球计数板 培养皿 培养瓶 培养箱
移液器 微量移液器 离心机 接种环 接种针 涂布器 打孔器 解剖针
解剖刀 镊子 呼吸计 透析袋 过滤袋 层析缸 毛细管 比色计
比色皿 比色杯 光度计 分光光度计 振荡器 抽气泵 空气泵
pH计 pH电极 pH传感器 温度探头 酒精温度计 滴定仪 比色管
玻璃活塞 水银气压计 气体注射器 标签纸 称量瓶 干燥塔 导管 滴管架
铁坩埚 瓷舟 药品匙 离心杯 乳胶管 橡皮管 移液枪 移液枪头
取样管 样品瓶 盖片 蒸馏水瓶 滴定瓶 吸量管 滴液管 毛刷 洗耳球
石英比色皿 氧气传感器 二氧化碳传感器 毛细吸管 毫伏表 毫伏计
刻度尺 毫米刻度尺 米尺 游标卡尺 十分度游标卡尺 二十分度游标卡尺 五十分度游标卡尺
螺旋测微器 千分尺 测微螺旋 测力计 弹簧测力计 弹簧秤 拉力计 力传感器
机械秒表 电子秒表 秒表 停表 计时器 砝码 镊子 游码
双缝干涉仪 双缝干涉装置 测量头 测微目镜 单缝 双缝 滤光片 遮光筒 接收屏 测量目镜 光具座
研钵 研杵 角匙 移液球 尾接管 牛角管 接液管 夹持器 陶土三角 水浴装置 分液器
""".split()
VALID_QUESTION = re.compile(r"^(\d{1,2})[\.．、](?!\d)")


def read_inventory(private):
    records = [json.loads(f.read_text(encoding="utf-8"))
               for f in sorted((private / "inventory").glob("*.json"))]
    for record in records:
        record["subjects"] = list(record["subjects"])
    return records


def instrument_pattern():
    return re.compile("|".join(map(re.escape, sorted(set(VOCAB), key=len, reverse=True))))


def vocabulary_version():
    return hashlib.sha256(" ".join(sorted(set(VOCAB))).encode()).hexdigest()[:16]


def ocr_pages(private, sha):
    path = private / "ocr" / (sha + ".json")
    if not path.is_file():
        return {}
    return {p["page"]: p["lines"] for p in json.loads(path.read_text(encoding="utf-8"))}


def add_ocr_mentions(scan, overlay, pattern):
    current = None
    for page in scan.get("pages", []):
        hits = list(page["mentions"])
        unique = {(m["nearest_preceding_question"], m["name"]) for m in hits}
        for bbox, line in overlay.get(page["page"], []):
            match = VALID_QUESTION.search(line)
            if match and 0 < int(match[1]) < 70:
                current = match[1]
            for token in sorted(set(pattern.findall(line))):
                if (current, token) not in unique:
                    hits.append({"name": token, "nearest_preceding_question": current,
                                 "text_bbox_pt": bbox, "from_ocr": True})
                    unique.add((current, token))
        page["mentions"] = hits
    return scan


def lines(page):
    # Exclude image bytes; geometry for images is queried separately.
    blocks = page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]
    return sorted(((line["bbox"], "".join(span["text"] for span in line["spans"]).replace(" ", ""))
                   for block in blocks if block["type"] == 0 for line in block["lines"]),
                  key=lambda line: (round(line[0][1], 1), line[0][0]))


def page_images(page):
    boxes = []
    for image in page.get_image_info():
        rect = pymupdf.Rect(image["bbox"])
        if (rect.get_area() > page.rect.get_area() * 0.42 or rect.width < 24 or rect.height < 17
                or rect.y1 < 65 or rect.y0 > page.rect.height * 0.93):
            continue
        boxes.append(dict(bbox_pt=[round(k, 2) for k in rect],
                          native_px=[image["width"], image["height"]]))
    return boxes


def inspect_one(task):
    private, sha = task
    target = private / "scan" / (sha + ".json")
    if target.exists():
        metadata = json.loads(target.read_text(encoding="utf-8"))
        if metadata.get("vocabulary_version") == vocabulary_version():
            return
    pattern = instrument_pattern()
    current = None
    pages = []
    try:
        with pymupdf.open(private / "papers" / (sha + ".pdf")) as doc:
            for page in doc:
                content = lines(page)
                total = sum(len(t) for _, t in content)
                terms = []
                for box, line in content:
                    m = VALID_QUESTION.search(line.lstrip())
                    if m and 0 < int(m[1]) < 70:
                        current = m[1]
                    for token in sorted(set(pattern.findall(line))):
                        terms.append({"name": token, "nearest_preceding_question": current,
                                      "text_bbox_pt": [round(x, 2) for x in box]})
                pages.append({"page": page.number + 1, "text_chars": total,
                              "page_size_pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
                              "mentions": terms, "image_candidates": page_images(page)})
        result = {"sha256": sha, "vocabulary_version": vocabulary_version(), "pages": pages}
    except (OSError, RuntimeError, ValueError) as exc:
        result = {"sha256": sha, "error": str(exc)}
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(target)


def csv_out(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def verified_figures(private):
    figures = []
    directory = REPO / "sources"
    for manifest in (directory / "verified-selections.csv", directory / "verified-vector-selections.csv"):
        if not manifest.is_file():
            continue
        with manifest.open(encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                record = private / "verified" / row["paper_id"] / (row["figure"] + ".json")
                if record.is_file():
                    data = json.loads(record.read_text(encoding="utf-8"))
                    data["names"] = row["names"].split("/")
                    figures.append(data)
    return figures


def publish(private, rows):
    out = REPO / "sources"
    paper_rows, mention_rows, image_urls = [], [], []
    coverage = defaultdict(set)
    shas = defaultdict(set)
    seen = set()
    verified = {}
    pattern = instrument_pattern()
    for info in verified_figures(private):
        verified.setdefault(info["sha256"], []).append(info)
    for row in rows:
        for i, url in enumerate(row.get("public_image_urls", []), 1):
            saved = private / "cache" / (hashlib.sha256(url.encode()).hexdigest() + ".image")
            original_digest = hashlib.sha256(saved.read_bytes()).hexdigest() if saved.is_file() else ""
            image_urls.append(dict(paper_id=row["id"],pdf_page=i,source_image_url=url,source_image_sha256=original_digest))
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        sha = row.get("sha256", "")
        scan_file = private / "scan" / (sha + ".json")
        page_count, incomplete, count = 0, 0, 0
        overlays = ocr_pages(private, sha) if sha else {}
        if scan_file.is_file():
            scan = add_ocr_mentions(json.loads(scan_file.read_text(encoding="utf-8")), overlays, pattern)
            for page in scan.get("pages", []):
                page_count += 1
                incomplete += int(page["text_chars"] < 100)
                words = defaultdict(set)
                for hit in page["mentions"]:
                    words[(hit["nearest_preceding_question"] or "", hit.get("from_ocr", False))].add(hit["name"])
                for (question, from_ocr), names in words.items():
                    count += len(names)
                    mention_rows.append([row["id"], page["page"], question, "、".join(sorted(names)),
                                         len(page["image_candidates"]), "ocr" if from_ocr else "pdf_text"])
        opened = row.get("status") in {"pdf_opened", "public_page_images_opened"}
        if opened and not row.get("year_basis"):
            for s in row["subjects"]:
                coverage[row["year"],row["category"],s].add(row["region"])
                shas[row["year"],row["category"],s].add(sha)
        paper_rows.append(dict(id=row["id"], category=row["category"], year=row["year"],
                               subjects="/".join(row["subjects"]), region=row["region"], title=row["title"],
                               year_basis=row.get("year_basis","来源卷年或卷面考试年"),
                               host=row["host"], page_url=row["page_url"], file_url=row["file_url"],
                               discovery_url=row["discovery_url"], status=row.get("status", ""),
                               sha256=sha, pages=row.get("pdf_pages",""), archive_member=row.get("archive_member",""),
                               material_hint=("出版社节选" if row.get("archive_member") else
                                              "评析" if any(k in row["title"] for k in ("评析", "点评")) else
                                              "含答案或答案页，需核对正文" if "答案" in row["title"] else "题源条目"),
                               text_scanned_pages=page_count,
                               low_text_pages=incomplete if page_count else "", ocr_pages=len(overlays),
                               detected_names=count if page_count else "",
                               verified_figure_count=len(verified.get(sha, [])), issue=row.get("issue","")))
    if paper_rows:
        csv_out(out / "papers.csv", list(paper_rows[0]), paper_rows)
    if image_urls:
        csv_out(out / "source-page-images.csv", list(image_urls[0]), image_urls)
    locations = []
    for group in verified.values():
        for d in group:
            x0,y0,x1,y1 = (round(x,3) for x in d["bbox_pt"])
            dims = d.get("source_px", ["",""])
            locations.append(dict(paper_id=d["paper_id"],pdf_page=d["pdf_page"],question=d["question"],
                                  section=d["section"],figure=d["figure"],instrument_names="/".join(d["names"]),
                                  x0=x0,y0=y0,x1=x1,y1=y1,
                                  native_width_px=dims[0],native_height_px=dims[1],
                                  kind="native_pdf_clip" if d.get("source_pdf_crop") else "native_bitmap",
                                  contained_vector_paths=d.get("vector_paths_inside",""),
                                  source_pdf_sha256=d["sha256"]))
    if locations:
        csv_out(out/"verified-figures.csv",list(locations[0]),locations)
    with (out / "instrument-mentions.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(["paper_id","pdf_page","nearby_question_guess","instrument_text_mentions","page_image_object_candidates",
                    "evidence_type"])
        w.writerows(mention_rows)
    totals = []
    for year in range(2017, 2027):
        for subject in SUBJECTS:
            for category in ("exam", "mock"):
                key = year, category, subject
                totals.append(dict(year=year, subject=subject, category=category,
                                   unique_open_files=len(shas[key]), distinct_source_regions=len(coverage[key]),
                                   regions="/".join(sorted(coverage[key]))))
    csv_out(out / "coverage.csv", list(totals[0]), totals)
    print("Index", len(paper_rows), "opened", sum(bool(r["sha256"]) for r in paper_rows),
          "subject+question mentions", len(mention_rows), "unique scanned", len(list((private/"scan").glob("*.json"))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--publish-only", action="store_true")
    args = parser.parse_args()
    private = args.private.resolve()
    if private.is_relative_to(REPO):
        parser.error("private archive must be outside this checkout")
    (private / "scan").mkdir(parents=True, exist_ok=True)
    rows = read_inventory(private)
    if not args.publish_only:
        hashes = sorted({r["sha256"] for r in rows if r.get("sha256")})
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for _ in pool.map(inspect_one, ((private, sha) for sha in hashes), chunksize=2):
                pass
    publish(private, rows)


if __name__ == "__main__":
    main()
