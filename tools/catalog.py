"""Find an editable instrument by Chinese name, English ID or subject."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def search(term="", subject=None):
    records = json.loads((ROOT / "catalog/instruments.json").read_text(encoding="utf-8-sig"))
    needle = term.strip().casefold()
    matches = []
    for entry in records:
        words = [entry["id"], entry["name"], *entry.get("aliases", [])]
        names = [word.casefold() for word in words]
        if subject and subject not in entry["subjects"]:
            continue
        if any(needle in word for word in names):
            matches.append((0 if needle in names else 1, entry))
    return [entry for _, entry in sorted(matches, key=lambda m: (m[0], m[1]["id"]))]


def meter_search(term="", unit=None, maximum=None, divisions=None):
    records = json.loads((ROOT / "catalog/meter-scales.json").read_text(encoding="utf-8-sig"))
    needle = term.strip().casefold()
    return [row for row in records
            if (not unit or row.get("unit") == unit)
            and (maximum is None or row.get("maximum") == maximum)
            and (divisions is None or row.get("divisions") == divisions)
            and needle in " ".join(str(row.get(k, "")) for k in ("id", "name", "instrument", "mode", "unit", "evidence")).casefold()]


def figure_evidence(kind, term, subject):
    filename = "biology-paper-selection.json" if kind == "papers" else "biology-figures.json"
    if subject in {"physics", "chemistry"}:
        filename = f"{subject}-instrument-review.json"
    source = json.loads((ROOT / "sources" / filename).read_text(encoding="utf-8"))
    query = term.casefold().split()
    return [item for item in source[kind]
            if all(word in json.dumps(item, ensure_ascii=False).casefold() for word in query)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("term", nargs="?", default="")
    parser.add_argument("--subject", choices=("math", "physics", "chemistry", "biology"))
    parser.add_argument("--json", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--meters", action="store_true", help="检索电表量程和分度目录")
    mode.add_argument("--papers", action="store_true", help="按地区或卷名检索生物真题与模拟卷")
    mode.add_argument("--figures", action="store_true", help="按学科检索题图来源、逐图核对与图元")
    parser.add_argument("--unit", help="区分 A、mA、V 和 mV")
    parser.add_argument("--max", type=float, dest="maximum", help="满量程标值")
    parser.add_argument("--divisions", type=int, help="刻度格数")
    args = parser.parse_args()
    meter_mode = args.meters or any(v is not None for v in (args.unit, args.maximum, args.divisions))
    evidence = "papers" if args.papers else "figures" if args.figures else None
    if evidence:
        if meter_mode or args.subject == "math" or (args.papers and args.subject not in (None, "biology")):
            parser.error("物理、化学题图可用 --figures，生物卷源可用 --papers 或 --figures。")
        found = figure_evidence(evidence, args.term, args.subject)
    elif meter_mode:
        found = meter_search(args.term, args.unit, args.maximum, args.divisions)
    else:
        found = search(args.term, args.subject)
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    elif args.papers:
        for item in found:
            print(f"{item['title']}    {item['source_url']}")
    elif args.figures and args.subject in ("chemistry", "physics"):
        for item in found:
            print(f"{item['title']}  {item['id']}    {item['source_url']}")
    elif args.figures:
        for item in found:
            print(f"{item['exam']}  第{item['question']}题  {item['id']}    {item['visual_source']}")
    elif meter_mode:
        for item in found:
            print(f"{item['id']}    {item.get('name', '')}    {item.get('example', '')}")
    else:
        for item in found:
            print(f"{item['name']}  {item['id']}    " + r"\pic {" + f"lab/{item['id']}" + "};")
    raise SystemExit(0 if found else 1)
