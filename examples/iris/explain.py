"""按 CaseDiff 报告中的原始编号查找同一次训练的两组票。"""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import replace
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from casediff import evaluate, read_csv, counts
from report import render


def count_votes(labels):
    counts = Counter(labels)
    # 此例用均匀权重，票数相同取较小的数字标签。
    return min(counts, key=lambda y: (-counts[y], int(y)))


def read_run(folder):
    cases = evaluate(
        folder / "valid.csv",
        folder / "three.csv",
        folder / "five.csv",
        key="iris_id",
        detail="valid_row",
    )
    labels, ids = read_csv(folder / "train.csv", "train_row", "truth", "iris_id")
    valid = {c.key for c in cases}
    if (
        len(valid) != 24
        or {c.detail for c in cases} != {str(n) for n in range(1, 25)}
        or set(ids) != {str(n) for n in range(1, 97)}
        or len(set(ids.values())) != 96
        or not (valid | set(ids.values())) <= {str(n) for n in range(1, 151)}
        or valid.intersection(ids.values())
    ):
        raise ValueError("请核对训练和验证划分")
    groups = defaultdict(list)
    with (folder / "votes.csv").open(encoding="utf-8-sig", newline="") as f:
        for item in csv.DictReader(f):
            key, k = item["iris_id"], int(item["k"])
            row, original = item["train_row"], item["train_id"]
            distance = float(item["distance"])
            if key not in valid or k not in (3, 5) or ids.get(row) != original:
                raise ValueError("投票的样本编号或训练行与本次划分不符")
            if distance < 0 or not math.isfinite(distance):
                raise ValueError("无效的邻居距离")
            groups[key, k].append(
                (int(item["rank"]), row, original, labels[row], distance)
            )

    for case in cases:
        for k, guess in [(3, case.before), (5, case.after)]:
            rows = groups[case.key, k]
            rows.sort()
            if (
                [v[0] for v in rows] != list(range(1, k + 1))
                or len({v[2] for v in rows}) != k
                or any(a[4] > b[4] for a, b in zip(rows, rows[1:]))
            ):
                raise ValueError(f"{case.key} 号的 {k} 近邻名次、编号或距离异常")
            if count_votes([v[3] for v in rows]) != guess:
                raise ValueError(f"{case.key} 号的 {k} 近邻投票与预测不同")
    return cases, groups


def report(folder):
    cases, groups = read_run(folder)
    annotated = []
    for case in cases:
        lines = [f"验证行 {case.detail}，按距离从近到远"]
        for k in (3, 5):
            pairs = "、".join(f"{n}号投{y}" for _, _, n, y, _ in groups[case.key, k])
            lines.append(f"{k} 近邻　{pairs}")
        annotated.append(replace(case, detail="\n".join(lines)))
    return render(
        annotated, counts(cases), "鸢尾花验证集 · 近邻投票", "3 近邻", "5 近邻"
    )


def explain(folder, sample=None):
    cases, groups = read_run(folder)
    if sample is None:
        selected = [c for c in cases if c.status != "都对"]
        if not selected:
            return "两次都答对了全部样本。"
    else:
        selected = [c for c in cases if c.key == sample]
        if not selected:
            raise ValueError("此编号不在本次验证集，请查 valid.csv 的 iris_id 列")
    lines = []
    for c in selected:
        lines.append(
            f"原始编号 {c.key}　验证行 {c.detail}　真实类别 {c.truth}　{c.status}"
        )
        for k, guess in [(3, c.before), (5, c.after)]:
            rows = groups[c.key, k]
            lines.append(
                f"{k} 近邻　类别依次为 "
                + "、".join(v[3] for v in rows)
                + f"　预测 {guess}"
            )
            lines.append("名次   训练行   原始编号   类别   标准化距离")
            for rank, row, n, y, d in rows:
                lines.append(f"{rank:4d}   {row:>6}   {n:>8}   {y:>4}   {d:.5f}")
    return "\n".join(lines)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf8")
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("iris_id", nargs="?", help="省略时列出至少分错一次的花")
    mode.add_argument("--html", type=Path, help="生成全部验证样本的投票报告")
    cli.add_argument(
        "--folder",
        type=Path,
        default=HERE,
        help="存放同一次实验五张表的目录，默认读随附示例",
    )
    args = cli.parse_args()
    try:
        if args.html:
            body = report(args.folder)
            with args.html.open("x", encoding="utf8") as out:
                out.write(body)
            print("已写入", args.html)
        else:
            result = explain(args.folder, args.iris_id)
            print(
                "数据目录",
                args.folder if args.folder != HERE else "随附示例 examples/iris",
            )
            print(result)
    except FileExistsError:
        cli.error("报告已存在，请换文件名")
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as err:
        cli.error(str(err))
