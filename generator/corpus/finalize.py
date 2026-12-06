#!/usr/bin/env python3
"""Run the whole pipeline end to end and report what came out."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmd, **kw):
    print("\n$ " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, **kw)
    out = (r.stdout or "") + (r.stderr or "")
    print(out.rstrip()[-3000:], flush=True)
    if r.returncode != 0:
        print("FAILED (%d)" % r.returncode, flush=True)
    return r.returncode


def main():
    py = sys.executable
    run([py, "build.py"])
    run([py, "merge.py"])
    run([py, "validate.py", "litclock_merged.csv"])
    run([py, "validate.py", "litclock_expanded.csv"])
    run([py, "report.py"])
    run([py, "histogram.py", "litclock_merged.csv", "coverage_merged.html"])
    run([py, "histogram.py", "litclock_expanded.csv", "coverage_expanded.html"])
    run([py, "preview.py", "litclock_new.csv", "preview.html"])

    # prove the corpus renders through the real generator
    base = os.path.join(HERE, "base")
    out = "/tmp/gencheck"
    os.makedirs(out, exist_ok=True)
    run([py, os.path.join(base, "generator", "generate.py"),
         "--csv", os.path.join(HERE, "litclock_expanded.csv"),
         "--out", out, "--limit", "8", "--size", "758x1024"])


if __name__ == "__main__":
    main()
