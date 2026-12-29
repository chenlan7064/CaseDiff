import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.retrieval.replay import HERE, locate, ranked


class RankingTest(unittest.TestCase):
    def test_distinct_docs(self):
        spans = [["A", 1, 10], ["A", 6, 15], ["B", 1, 10], ["B", 6, 15]]
        order = ranked(spans, [3, 3, 2, 1])
        self.assertEqual(locate(order, ["B", 8, 11]), (2, 4))
        self.assertEqual(locate(order, ["B", 1, 10]), (2, 3))
        self.assertEqual(locate(order, ["A", 6, 7]), (1, 1))
        self.assertEqual(locate(order, ["B", 2, 11]), (2, None))
        self.assertEqual(locate(order, ["C", 1, 10]), (None, None))

    def test_no_implicit_hits(self):
        spans = [["A", 1, 2], ["B", 1, 2], ["C", 1, 2]]
        order = ranked(spans, [None, -1, 0])
        self.assertEqual(locate(order, ["A", 1, 2]), (None, None))
        self.assertEqual(locate(order, ["B", 1, 2]), (2, 2))
        self.assertEqual(locate([], ["B", 1, 2]), (None, None))
        for scores in [[1], [1, 2, float("nan")]]:
            with self.assertRaises(ValueError):
                ranked(spans, scores)

    def test_generated_conditions(self):
        from casediff import evaluate
        from examples.retrieval.replay import build
        from unittest.mock import patch

        data = json.loads((HERE / "scores-44.json").read_bytes())
        with tempfile.TemporaryDirectory() as tmp, patch(
            "examples.retrieval.replay.subprocess.run"
        ), patch("builtins.print"):
            output = Path(tmp) / "new"
            build(data, output, 3)
            docs = output / "file"

            def check(other):
                return evaluate(
                    docs / "target.csv",
                    docs / "keyword.csv",
                    other,
                    match=["question", "scope", "corpus"],
                )

            with self.assertRaisesRegex(ValueError, "scope"):
                check(output / "passage/dense.csv")
            with self.assertRaisesRegex(ValueError, "corpus"):
                check(HERE / "keyword.csv")
            self.assertTrue(
                all(r.before == r.after for r in check(HERE / "updated.csv"))
            )
            build(data, Path(tmp) / "ten", 10)
            with self.assertRaisesRegex(ValueError, "scope"):
                check(Path(tmp) / "ten/file/dense.csv")

    def test_snapshot(self):
        data = json.loads((HERE / "scores-44.json").read_bytes())
        self.assertEqual(len(data["passages"]), 386)
        self.assertEqual(len(set(c[0] for c in data["passages"])), 44)
        self.assertEqual(len(data["cases"]), 8)
        with tempfile.TemporaryDirectory() as tmp:

            def run(*args):
                return subprocess.run(
                    [sys.executable, "-BS", str(HERE / "replay.py"), *args],
                    cwd=tmp,
                    env=dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="gbk"),
                    timeout=20,
                    capture_output=True,
                )

            root = Path(tmp) / "trial"
            self.assertEqual(run("trial", "--top", "0").returncode, 2)
            self.assertFalse(root.exists())
            result = run("trial")
            self.assertEqual(result.returncode, 0, result.stderr)
            output = result.stdout.decode("utf8")
            self.assertIn("去重后前 3 篇", output)
            self.assertIn("旧结果 7/8", output)
            self.assertEqual(run("trial").returncode, 2)
            for unit, kw, dense in [
                ("file", "M1 M2 S1 S2 S3 T1 T2", "M1 M3 S2 S3 T1"),
                ("passage", "M1 M2 S1 S3 T1", ""),
            ]:
                folder = root / unit
                page = (folder / "report.html").read_text("utf8")
                self.assertIn("S2", page)
                self.assertIn("notes-c6e595416488", page)
                self.assertIn(
                    "前三篇含指定文件" if unit == "file" else "前三段覆盖指定原文", page
                )
                for method, hits in [("keyword", kw), ("dense", dense)]:
                    with (folder / (method + ".csv")).open(
                        encoding="utf8", newline=""
                    ) as f:
                        rows = list(csv.DictReader(f))
                    self.assertEqual(len(rows), 8)
                    self.assertEqual(
                        {r["id"] for r in rows if r["guess"] == "命中"},
                        set(hits.split()),
                    )
