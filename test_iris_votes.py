"""不安装 scikit-learn 也能重算随附的近邻距离。"""

import csv
import math
from pathlib import Path
import shutil
from statistics import pstdev
from tempfile import TemporaryDirectory
import unittest

from examples.iris.explain import HERE, count_votes, explain, read_run, report


def measures(file):
    with file.open(encoding="utf8", newline="") as f:
        return {r[1]: [float(x) for x in r[2:6]] for r in list(csv.reader(f))[1:]}


def verify_distances(folder):
    cases, groups = read_run(folder)
    train, valid = measures(folder / "train.csv"), measures(folder / "valid.csv")
    scales = [pstdev(col) for col in zip(*train.values())]
    for case in cases:
        q = valid[case.key]
        distances = {
            n: math.hypot(*[(a - b) / s for a, b, s in zip(q, row, scales)])
            for n, row in train.items()
        }
        # 同距的花可以交换先后，核对实际取到的编号和对应排名的距离。
        expected = sorted(distances.values())
        for k in (3, 5):
            for rank, _, n, _, d in groups[case.key, k]:
                for target in (expected[rank - 1], distances[n]):
                    if not math.isclose(d, target, abs_tol=1e-10, rel_tol=1e-10):
                        raise ValueError(f"{case.key} 号第 {rank} 票不符")


class VoteTests(unittest.TestCase):
    def test_distances(self):
        verify_distances(HERE)
        self.assertEqual(count_votes(["2", "1", "0"]), "0")

    def test_by_original_id(self):
        self.assertIn("验证行 21", explain(HERE, "71"))
        self.assertIn("验证行 12", explain(HERE, "86"))
        self.assertIn("原始编号 101", explain(HERE, "101"))
        self.assertNotIn("原始编号 101", explain(HERE))
        self.assertIn("111号投2、104号投2", report(HERE))
        with self.assertRaisesRegex(ValueError, "不在本次验证集"):
            explain(HERE, "150")

    def test_reordering_and_wrong_rows(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for key in ("votes", "valid", "train", "three", "five"):
                src = HERE / (key + ".csv")
                lines = src.read_text("utf8").splitlines()
                (folder / src.name).write_text(
                    "\n".join([lines[0]] + lines[:0:-1]), encoding="utf8"
                )
            self.assertEqual(explain(HERE, "71"), explain(folder, "71"))
            votes = folder / "votes.csv"
            original = votes.read_text("utf8")
            lines = original.splitlines()
            for last in ("", lines[-2], lines[-1].replace(",1,", ",0,", 1)):
                votes.write_text("\n".join(lines[:-1] + [last]), encoding="utf8")
                with self.assertRaises(ValueError):
                    read_run(folder)
            shutil.copyfile(HERE / "votes.csv", votes)
            five = folder / "five.csv"
            five.write_text(
                five.read_text("utf8").replace("\n71,2", "\n71,1"), encoding="utf8"
            )
            with self.assertRaisesRegex(ValueError, "投票与预测不同"):
                read_run(folder)
