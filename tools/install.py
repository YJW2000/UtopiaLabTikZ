"""Install the TeX library and/or a self-contained Codex project skill."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def copy_assets(target):
    target.mkdir(parents=True, exist_ok=True)
    for source in (ROOT / "tex").glob("*"):
        if source.suffix in {".sty", ".tex"}:
            shutil.copyfile(source, target / source.name)


def install_skill(parent):
    target = parent / "utopia-lab-tikz"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "skills/utopia-lab-tikz/SKILL.md", target / "SKILL.md")
    copy_assets(target / "tex")
    (target / "catalog").mkdir(exist_ok=True)
    for file in (ROOT / "catalog").glob("*.json"):
        shutil.copyfile(file, target / "catalog" / file.name)
    (target / "sources").mkdir(exist_ok=True)
    sources = ROOT / "sources"
    for source in [*sources.glob("biology-*.json"), *sources.glob("*-instrument-review.json"),
                   *sources.glob("*-reference-profiles.json")]:
        shutil.copyfile(source, target / "sources" / source.name)
    (target / "tools").mkdir(exist_ok=True)
    for name in ("catalog.py", "compare.py", "assemble.py", "clarify_crop.py"):
        shutil.copyfile(ROOT / "tools" / name, target / "tools" / name)
    shutil.copyfile(ROOT / "LICENSE", target / "LICENSE")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--texmf", type=Path, help="TEXMF tree, e.g. ~/texmf")
    parser.add_argument("--skill-dir", type=Path, help="parent of the installed project or user skill")
    args = parser.parse_args()
    if not args.texmf and not args.skill_dir:
        parser.error("supply --texmf or --skill-dir")
    if args.texmf:
        target = args.texmf.expanduser() / "tex/latex/utopialabtikz"
        copy_assets(target)
        print(target)
        if (args.texmf / "ls-R").is_file() and shutil.which("mktexlsr"):
            subprocess.run(["mktexlsr", os.fspath(args.texmf.resolve())], check=True)
    if args.skill_dir:
        print(install_skill(args.skill_dir.expanduser()))
