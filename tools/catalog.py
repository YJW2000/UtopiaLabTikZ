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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("term", nargs="?", default="")
    parser.add_argument("--subject", choices=("math", "physics", "chemistry", "biology"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--meters", action="store_true", help="检索电表量程和分度目录")
    parser.add_argument("--unit", help="区分 A、mA、V 和 mV")
    parser.add_argument("--max", type=float, dest="maximum", help="满量程标值")
    parser.add_argument("--divisions", type=int, help="刻度格数")
    args = parser.parse_args()
    meter_mode = args.meters or any(v is not None for v in (args.unit, args.maximum, args.divisions))
    found = meter_search(args.term, args.unit, args.maximum, args.divisions) if meter_mode else search(args.term, args.subject)
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    elif meter_mode:
        for item in found:
            print(f"{item['id']}    {item.get('name', '')}    {item.get('example', '')}")
    else:
        for item in found:
            print(f"{item['name']}  {item['id']}    " + r"\pic {" + f"lab/{item['id']}" + "};")
    raise SystemExit(0 if found else 1)
