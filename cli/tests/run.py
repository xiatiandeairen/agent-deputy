#!/usr/bin/env python3
"""Runs every test, the classes side by side: nearly all of the time goes into waiting for git and ad.

run.py [FILE]   FILE gets one line per test, `test <name> ... ok|FAILED|ignored`, the form agent-verify reads.
"""

import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Without descriptions every test keeps to one line, also one with a docstring.
CHILD = """import unittest
unittest.main(module=None, testRunner=unittest.TextTestRunner(verbosity=2, descriptions=False))"""


def names(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from names(test)
        else:
            yield test.id()


def run(group):
    """One line per test, and what went wrong."""
    p = subprocess.run([sys.executable, "-c", CHILD, *group], cwd=HERE, capture_output=True, text=True)
    out = p.stderr
    words = {}
    for line in out.splitlines():
        for name in group:
            if line.startswith(name.rsplit(".", 1)[-1] + " ") and " ... " in line:
                word = line.rsplit(" ... ", 1)[-1]
                words[name] = "ok" if word == "ok" else "ignored" if word.startswith("skipped") else "FAILED"
    # A test without a line of its own did not finish.
    return {name: words.get(name, "FAILED") for name in group}, "" if p.returncode == 0 else out, p.returncode


def main():
    loader = unittest.defaultTestLoader
    groups = {}
    for name in names(loader.discover(str(HERE))):
        groups.setdefault(name.rsplit(".", 1)[0], []).append(name)
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(run, groups.values()))
    words = {name: word for part, _, _ in results for name, word in part.items()}
    for _, out, _ in results:
        sys.stderr.write(out)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text("".join(f"test {n.rsplit('.', 1)[-1]} ... {w}\n" for n, w in words.items()))
    bad = [n for n, w in words.items() if w == "FAILED"]
    print(f"{len(words)} tests, {len(bad)} failed" + "".join(f"\n  {n}" for n in bad))
    return 1 if bad or not words or any(code for _, _, code in results) else 0


if __name__ == "__main__":
    sys.exit(main())
