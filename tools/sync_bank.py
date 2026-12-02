"""Copy the versioned public drawing assets to a Utopia question bank checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def sync(bank):
    if not (bank / "services/agent_skills/plugin_loader.py").is_file():
        raise ValueError(f"没有检测到题库插件目录：{bank}")
    plugin = bank / "services/agent_skills/plugins/utopia_lab_tikz"
    assets = plugin / "assets"
    files = [*sorted((ROOT / "tex").glob("utopia*.tex")), ROOT / "tex/utopialabtikz.sty",
             *sorted((ROOT / "catalog").glob("*.json")), ROOT / "tools/assemble.py", ROOT / "LICENSE"]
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
    body = body.replace("安装于本项目时可运行 python tools/catalog.py 仪器名。", "")
    body = body.replace("独立安装可用 `python tools/catalog.py --meters --unit V --max 3` 检索同量程的全部分度。", "")
    body = body.replace("使用 tools/compare.py 生成叠图、差分图和记录。", "在题目编辑器打开「对照与验收」生成叠图。")
    (plugin / "SKILL.md").write_text(body, encoding="utf-8")
    manifest = {"version": "0.1.0", "files": {
        file.relative_to(ROOT).as_posix(): hashlib.sha256((assets / file.relative_to(ROOT)).read_bytes()).hexdigest() for file in files}}
    (assets / "version.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path)
    sync(parser.parse_args().bank.resolve())
