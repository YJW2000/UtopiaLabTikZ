"""Compare instrument names in examination evidence with the current TikZ catalog."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from corpus_collect import REPO
from corpus_index import csv_out, verified_figures


FORMS = {
    "游标卡尺": ("vernier", "核对主尺与游标分度"),
    "螺旋测微器": ("micrometer-scale", "读数窗、整机视图分别核对"),
    "电流表": ("ammeter", "区分实物、符号、量程和表盘"),
    "电压表": ("voltmeter", "区分数字表、指针表及电路符号"),
    "微安表": ("microammeter", "需核对量程和单位"),
    "毫安表": ("milliammeter", "需核对量程和单位"),
    "目镜": ("eyepiece", "显微镜目镜与光学实验测量头需辨别"),
    "物镜": ("objective", "核对镜身及观察方向"),
    "显微镜": ("microscope", "普通光学、双目、电子显微镜需辨别"),
    "小车": ("cart", "须确认题中为实验小车"),
    "米尺": ("ruler", "核对分度和量程"),
    "毫伏表": ("millivoltmeter", "核对 mV 与 V 及细分刻度"),
    "表笔": ("probes", "核对红、黑与插孔位置"),
    "十等分游标卡尺": ("vernier", "十等分；尺身外观需核对"),
    "欧姆表": ("multimeter", "多用表欧姆挡与自制欧姆表需分别判断"),
    "电键": ("switch", "核对开关外形"),
    "双缝干涉装置": ("interference-bench", "整机；不同配置需核对"),
    "测量头": ("interference-bench","双缝实验中的部件；其他实验需另查"),
    "遮光筒": ("interference-bench","整机部件；非独立器件图"),
    "滤光片": ("interference-bench","整机部件；核对是否为干涉仪中的滤光片"),
    "机械秒表": ("stopwatch","单圈与主盘、分钟副盘须区别"),
    "千分尺": ("micrometer","核对内、外径和分度"),
    "欧姆调零旋钮": ("multimeter","多用电表面板部件；核对位置和字符"),
    "发光二极管": ("","需结合图示核对，不以电路符号代替实物"),
    "普通漏斗": ("funnel", "核对颈长与视图"),
    "冷凝管": ("condenser", "直形、球形等型号需辨别"),
    "烧瓶": ("round-flask", "核对平底、圆底、支管或多颈变体"),
    "砝码": ("weight", "核对钩码、槽码、无钩砝码"),
    "U形管": ("u-tube", "压强计、盐桥、吸收管的用途与构造不同"),
    "U型管": ("u-tube", "核对液柱、盐桥、管口及支管"),
    "橡胶塞": ("rubber-stopper", "孔数与开口位置需与图一致"),
    "滴定管": ("burette", "核对玻璃活塞与胶管玻璃珠构造"),
    "量杯": ("", "量杯与烧杯按试题区分"),
    "透析袋": ("", "需核对袋口、液面和装置"),
    "活塞": ("", "在气缸、注射器或阀门中的构造需结合原图"),
}


def flatten(s):
    return s.replace(" ", "").lower()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    base = REPO / "sources"
    instruments = json.loads((REPO / "catalog/instruments.json").read_text(encoding="utf-8"))
    lookup, by_id = defaultdict(set), {}
    for item in instruments:
        by_id[item["id"]] = item
        for name in (item["name"], *item["aliases"]):
            lookup[flatten(name)].add(item["id"])
    hits, visual = defaultdict(set), defaultdict(set)
    examples = defaultdict(list)
    with (base / "instrument-mentions.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            for name in r["instrument_text_mentions"].split("、"):
                hits[name].add((r["paper_id"], int(r["pdf_page"])))
                if len(examples[name]) < 4:
                    examples[name].append(r["paper_id"] + "/p" + r["pdf_page"])
    for r in verified_figures(args.archive):
        if r.get("paper_id"):
            for name in r.get("names", []):
                visual[name].add((r["paper_id"],r["pdf_page"],r["figure"]))
    rows = []
    for name in sorted(set(hits) | set(visual), key=lambda n: (-len(hits[n]), n)):
        matched = set(lookup.get(flatten(name), []))
        rule = FORMS.get(name)
        note = ""
        if rule:
            asset, note = rule
            if not asset:
                matched = {i for i in matched if flatten(by_id[i]["name"]) == flatten(name)}
            elif asset in by_id:
                matched.add(asset)
        if not matched:
            matched = {i for i, data in by_id.items() if len(name) >= 2 and
                       flatten(name) == flatten(data["name"]).split("（")[0]}
        rows.append(dict(name=name, instrument_mention_pages=len(hits[name]),
                         mentioned_source_records=len({i for i,_ in hits[name]}),
                         visually_located_source_figures=len(visual[name]), catalog_ids="/".join(sorted(matched)),
                         catalog_status=("需核对型号或读数" if note else "名称匹配") if matched else "未匹配",
                         review_note=note, examples=";".join(examples[name])))
    csv_out(base / "instrument-coverage.csv", list(rows[0]), rows)
    print("Instrument names", len(rows), "without catalog match", sum(not r["catalog_ids"] for r in rows))


if __name__ == "__main__":
    main()
