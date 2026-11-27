"""Rebuild once and compare byte hashes of all versioned derived Parquet files."""
from __future__ import annotations

import json
import subprocess
import sys

from build_2026_targets import ROOT, OUT, VAL, digest


def hashes():
    return {str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in sorted(OUT.glob("*.parquet"))}


if __name__=="__main__":
    before=hashes()
    subprocess.run([sys.executable,str(ROOT/"src/build_2026_targets.py"),"all"],cwd=ROOT,check=True)
    after=hashes()
    result={"passed":before==after,"before":before,"after":after}
    (VAL/"phase11b_determinism.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"passed":result["passed"],"files":len(after)},indent=2))
    if not result["passed"]:raise SystemExit(1)
