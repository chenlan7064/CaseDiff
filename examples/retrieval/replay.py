"""从保存的逐段得分生成两份 CaseDiff 报告，不加载模型。"""

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
METHODS = ("keyword", "dense")


def ranked(passages, scores):
    if len(passages) != len(scores) or any(
        s is not None and (type(s) not in (float, int) or not math.isfinite(s))
        for s in scores
    ):
        raise ValueError("得分与片段数量不符，或不是有限数值")
    # Python 的稳定排序保留快照内同分片段的先后次序。空值表示无匹配。
    pairs = [(p, s) for p, s in zip(passages, scores) if s is not None]
    return sorted(pairs, key=lambda pair: pair[1], reverse=True)


def locate(order, target):
    """分别返回目标文件、完整覆盖目标行的第一个片段的名次。"""
    wanted, first, last = target
    files = {}
    rank = None
    for i, ((doc, start, end), _) in enumerate(order, 1):
        files.setdefault(doc, len(files) + 1)
        if rank is None and doc == wanted and start <= first and last <= end:
            rank = i
    return files.get(wanted), rank


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as out:
        csv.writer(out, lineterminator="\n").writerows(rows)


def build(data, output, k):
    if k < 1:
        raise ValueError("名次上限应为正整数")
    trace = [["id", "method", "rank", "doc", "start", "end", "score"]]
    results = []
    for case in data["cases"]:
        ranks = {}
        for method in METHODS:
            order = ranked(data["passages"], case[method])
            ranks[method] = locate(order, case["target"])
            for n, (span, score) in enumerate(order, 1):
                trace.append([case["id"], method, n, *span, score])
        results.append((case, ranks))

    output.mkdir()
    write(output / "ranking.csv", trace)
    for column, (unit, title) in enumerate(
        [
            ("file", f"去重后前 {k} 篇含指定文件"),
            ("passage", f"前 {k} 段中有一段覆盖指定行"),
        ]
    ):
        # 与旧版表使用相同的列名和判分规则描述，便于交叉核对。
        limit = "三" if k == 3 else str(k)
        scope = (
            f"前{limit}篇含指定文件" if unit == "file" else f"前{limit}段覆盖指定原文"
        )
        corpus = "notes-" + data["snapshot"][:12]
        fields = ["scope", "question", "corpus"]
        tables = {m: [["id", "guess", *fields]] for m in METHODS}
        truth = [["id", "truth", *fields, "detail"]]
        for case, ranks in results:
            context = [scope, case["question"], corpus]
            doc, start, end = case["target"]
            notes = [case["question"], f"目标 {doc} 第 {start}–{end} 行"]
            for method, label in zip(METHODS, ("关键词", "向量")):
                rank = ranks[method][column]
                hit = rank is not None and rank <= k
                tables[method].append(
                    [case["id"], "命中" if hit else "未命中", *context]
                )
                notes.append(f"{label}第 {rank} 名" if rank else f"{label}无匹配")
            truth.append([case["id"], "命中", *context, "\n".join(notes)])
        folder = output / unit
        folder.mkdir()
        write(folder / "target.csv", truth)
        for method in METHODS:
            write(folder / (method + ".csv"), tables[method])
        print(title, flush=True)
        subprocess.run(
            [
                sys.executable,
                "-BS",
                str(HERE.parents[1] / "casediff.py"),
                "target.csv",
                "keyword.csv",
                "dense.csv",
                "--match",
                "question",
                "--show-match",
                "scope",
                "--show-match",
                "corpus",
                "--detail",
                "detail",
                "--title",
                "44 篇笔记 · " + title,
                "--html",
                "report.html",
            ],
            cwd=folder,
            check=True,
        )


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="一个尚不存在的输出目录")
    parser.add_argument("--top", type=int, default=3, help="检查到第几名，默认 3")
    args = parser.parse_args()
    try:
        build(json.loads((HERE / "scores-44.json").read_bytes()), args.output, args.top)
    except FileExistsError:
        parser.error("请换一个尚不存在的输出目录")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
