"""Copy the versioned public drawing assets to a Utopia question bank checkout."""
import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def ocr_catalog(subject):
    def read(name):
        return json.loads((ROOT / "catalog" / name).read_text(encoding="utf-8-sig"))

    fields = ("id", "name", "aliases", "parameters", "anchors", "example")
    fields += ("usage", "anchor_patterns")
    instruments = [{key: row[key] for key in fields if key in row}
                   for row in read("instruments.json") if subject in row["subjects"]]
    ids = {row["id"] for row in instruments}
    meters = [{k: row[k] for k in ("id", "instrument", "unit", "mode", "minimum", "maximum",
                                   "divisions", "division_value", "evidence", "multiplier", "label_text",
                                   "geometry", "terminals", "ohm_center")}
              for row in read("meter-scales.json") if row["instrument"] in ids]
    assemblies = [row for row in read("chem-assemblies.json") if set(row["components"]) <= ids] if subject == "chemistry" else []
    return {"subject": subject, "instruments": instruments, "meters": meters, "assemblies": assemblies}


def sync(bank):
    if not (bank / "services/agent_skills/plugin_loader.py").is_file():
        raise ValueError(f"没有检测到题库插件目录：{bank}")
    plugin = bank / "services/agent_skills/plugins/utopia_lab_tikz"
    assets = plugin / "assets"
    config = plugin / "manifest.json"
    subject = json.loads(config.read_text(encoding="utf-8-sig")).get("ocr_subject") if config.is_file() else None
    files = [*sorted((ROOT / "tex").glob("utopia*.tex")), ROOT / "tex/utopialabtikz.sty",
             *sorted((ROOT / "catalog").glob("*.json")), *sorted((ROOT / "sources").glob("biology-*.json")),
             ROOT / "tools/assemble.py", ROOT / "tools/clarify_crop.py", ROOT / "LICENSE"]
    if subject in {"physics", "chemistry"}:
        files.append(ROOT / "sources" / f"{subject}-instrument-review.json")
        files.append(ROOT / "sources" / f"{subject}-reference-profiles.json")
    previous = assets / "version.json"
    if previous.is_file():
        old_files = json.loads(previous.read_text(encoding="utf-8-sig")).get("files", {})
        shipped = {file.relative_to(ROOT).as_posix() for file in files}
        for relative in old_files.keys() - shipped:
            item = assets / relative
            if item.parent.resolve() != (assets / "tex").resolve() or not item.match("utopia-*.tex"):
                continue
            if item.is_file() and hashlib.sha256(item.read_bytes()).hexdigest() == old_files[relative]:
                item.unlink()
    for file in files:
        relative = file.relative_to(ROOT)
        target = assets / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(file.read_bytes().replace(b"\r\n", b"\n"))
    (assets / ".gitattributes").write_bytes(b"* text eol=lf\n")
    body = (ROOT / "skills/utopia-lab-tikz/SKILL.md").read_text(encoding="utf-8")
    body = body.replace("catalog/", "assets/catalog/").replace("用 tools/assemble.py", "用 assets/tools/assemble.py")
    body = body.replace("sources/biology-", "assets/sources/biology-").replace("tools/clarify_crop.py", "assets/tools/clarify_crop.py")
    body = body.replace("安装于本项目时可运行 python tools/catalog.py 仪器名。", "")
    body = body.replace("独立安装可用 `python tools/catalog.py --meters --unit V --max 3` 检索同量程的全部分度。", "")
    body = body.replace("使用 tools/compare.py 生成叠图、差分图和记录。", "在题目编辑器打开「对照与验收」生成叠图。")
    if subject is not None:
        if subject not in {"physics", "math", "chemistry", "biology"}:
            raise ValueError(f"未知识别工具包 {subject}")
        body += (f"\n后台识图录题和 PDF 识别使用本题库的 {subject} 目录 assets/catalog/ocr.json。"
                 "后台调度会将所需仪器的参数、锚点及示例直接加入本次识别提示词。\n")
    (plugin / "SKILL.md").write_text(body, encoding="utf-8")
    manifest = {"version": "0.3.2", "files": {
        file.relative_to(ROOT).as_posix(): hashlib.sha256((assets / file.relative_to(ROOT)).read_bytes()).hexdigest() for file in files}}
    # The application manifest belongs to this checkout. Never infer the bank
    # from a user's data directory, an OCR page or the current Git branch.
    if subject is not None:
        path = assets / "catalog/ocr.json"
        payload = (json.dumps(ocr_catalog(subject), ensure_ascii=False, indent=2) + "\n").encode()
        path.write_bytes(payload)
        manifest["files"]["catalog/ocr.json"] = hashlib.sha256(payload).hexdigest()
    (assets / "version.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path)
    sync(parser.parse_args().bank.resolve())
