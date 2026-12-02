"""Compile every meter preset and verify physical directions of its pointer and tick anchors."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ROWS = json.loads((ROOT / "catalog/meter-scales.json").read_text(encoding="utf-8"))
HEADER = r"""\documentclass{article}\usepackage{utopialabtikz}
\newdimen\meterX\newdimen\meterY
\newcommand{\inspect}[3]{\pgfcoordinate{inspection}{\pgfpointdiff{\pgfpointanchor{m-#2}{center}}{\pgfpointanchor{m-#3}{center}}}
\pgfextractx{\meterX}{\pgfpointanchor{inspection}{center}}\pgfextracty{\meterY}{\pgfpointanchor{inspection}{center}}
\typeout{METER/#1/\stripdim{\meterX}/\stripdim{\meterY}}}
\makeatletter\def\stripdim#1{\strip@pt#1}\makeatother\begin{document}"""

def check_chunk(indexed):
    lines, expected = [HEADER], {}
    def probe(row_id, case, anchor, angle, origin="pivot"):
        index = str(len(expected))
        expected[index] = (row_id, case, anchor, angle)
        lines.append(r"\inspect{" + index + "}{" + origin + "}{" + anchor + "}")
    for number, row in indexed:
        mode, kind, rid = row["mode"], row["geometry"], row["id"]
        lo, hi, count = row["minimum"], row["maximum"], row["divisions"]
        g = mode == "G"
        left, span = (145,110) if g else (146,112)
        if count:
            assert math.isclose((hi-lo)/count, row["division_value"], abs_tol=1e-8)
            assert row["label_values"][0] == lo and row["label_values"][-1] == hi
        if kind=="inverse-ohm":
            cases=[("example",row["default_reading"],False),("zero",0,False),("infinity",0,True)]
        else:
            cases=[("example",row["default_reading"],False),("low",lo,False),("high",hi,False)]
        for case, reading, overload in cases:
            lines.append(r"\begin{tikzpicture}")
            lines.append(r"\UtopiaMeter"+("[/utopia lab/overrange=true]" if overload else "")+"{"+rid+"}{m}{"+str(reading)+"}")
            if kind=="inverse-ohm":
                frac = 0 if overload else 1/(1+reading/row["multiplier"]/row["ohm_center"])
            else:
                frac=(reading-lo)/(hi-lo)
                if kind=="nonuniform-ac-example": frac=.7*frac+.3*frac**2
            probe(rid,case,"pointer",left-span*frac)
            if case=="example":
                if mode=="OHM":
                    for mark in row["resistance_ticks"]:
                        end = mark=="∞"
                        f=0 if end else 1/(1+mark/row["ohm_center"])
                        probe(rid,case,"ohm-"+("inf" if end else str(mark)),left-span*f)
                else:
                    for i in range(count+1):
                        f=i/count
                        key="ac-tick-" if kind=="nonuniform-ac-example" else "tick-"
                        if kind=="nonuniform-ac-example": f=.7*f+.3*f*f
                        probe(rid,case,key+str(i),left-span*f)
                        for tier in ["secondary","tertiary"][:max(0,len(row.get("shared_scales",[]))-1)] if row.get("active_range") else []:
                            probe(rid,case,tier+"-tick-"+str(i),left-span*f)
                if row["instrument"]=="multimeter":
                    probe(rid,case,"selector-tip",{"OHM":45,"ACV":-45,"DCV":135,"DCA":-135,"ACA":-90}[mode],"selector")
            lines.append(r"\end{tikzpicture}\par")
    lines.append(r"\end{document}")
    with TemporaryDirectory(prefix="utopia-meter-") as folder:
        path=Path(folder)
        (path/"checks.tex").write_text("\n".join(lines),encoding="utf-8")
        env=dict(os.environ,TEXINPUTS=str(ROOT/"tex")+"//"+os.pathsep)
        result=subprocess.run(["xelatex","-interaction=nonstopmode","-halt-on-error","checks.tex"],cwd=path,env=env,stdout=subprocess.PIPE)
        if result.returncode:
            raise RuntimeError(result.stdout.decode("utf8","replace")[-1500:])
        data = (path/"checks.log").read_text("utf8",errors="replace")
    hits=re.findall(r"METER/(\d+)/(-?[\d.]+)/(-?[\d.]+)",data)
    assert len(hits)==len(expected), (len(hits),len(expected))
    for index, x, y in hits:
        row, case, anchor, reference=expected[index]
        observed=math.degrees(math.atan2(float(y),float(x)))
        error=abs((observed-reference+180)%360-180)
        if error>.085: raise ValueError(f"{row} {case} {anchor}: {observed:.4f} vs {reference:.4f} degrees")
    return len(hits)

if __name__=="__main__":
    indexed=list(enumerate(ROWS))
    chunks=[indexed[k:k+9] for k in range(0,len(indexed),9)]
    with ThreadPoolExecutor(max_workers=4) as executor: total=sum(executor.map(check_chunk,chunks))
    print(f"{len(ROWS)} presets, {3*len(ROWS)} physical drawings, {total} tested anchor angles.")
