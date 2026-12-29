"""从原始数据重建两组近邻预测。在仓库根目录运行，需 scikit-learn。"""

import argparse
import csv
from itertools import zip_longest
from pathlib import Path

from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--seed", type=int, default=42, help="只改变验证集划分")
mode = cli.add_mutually_exclusive_group()
mode.add_argument("--check", action="store_true", help="只核对随附验证表和两份预测")
mode.add_argument("--output", type=Path, metavar="DIR", help="保存本次训练的五张表")
args = cli.parse_args()
folder = args.output or Path("predictions")
if args.check and args.seed != 42:
    cli.error("随附表使用固定划分。换划分时请改用 --output 保存结果。")
if not args.check and folder.exists():
    cli.error(f"{folder} 已存在，请换输出目录。")
if not 0 <= args.seed < 2**32:
    cli.error("seed 须在 0 至 4294967295 之间")

X, y = load_iris(return_X_y=True)
# 与数据一起切分原始行号。无论输出怎么排序，同一朵花的编号都不变。
ids = range(1, len(y) + 1)
X_train, X_test, y_train, y_test, id_train, id_test = train_test_split(
    X, y, ids, test_size=0.2, random_state=42, stratify=y
)

X_fit, X_val, y_fit, y_val, id_fit, id_val = train_test_split(
    X_train, y_train, id_train, test_size=0.2, random_state=args.seed, stratify=y_train
)

answers = {}
votes = []
for k in (3, 5):
    model = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=k))
    model.fit(X_fit, y_fit)
    answers[k] = model.predict(X_val)

    # 对同一条已拟合的流水线取邻居。两个 k 分开取，距离相同的邻居可能交换次序。
    scaler, knn = model
    distances, positions = knn.kneighbors(scaler.transform(X_val))
    for iris_id, indices, lengths in zip(id_val, positions, distances, strict=True):
        for rank, (pos, length) in enumerate(zip(indices, lengths, strict=True), 1):
            votes.append((iris_id, k, rank, pos + 1, id_fit[pos], float(length)))
    print(k, (answers[k] == y_val).sum(), "/", len(y_val))

# 把四项测量值和原始行号放在同一张表里。编号不参与模型训练。
valid = []
for row, (iris_id, features, label) in enumerate(zip(id_val, X_val, y_val), 1):
    valid.append((row, iris_id, *features, label))
    if answers[3][row - 1] != answers[5][row - 1]:
        print("valid_row", row, "iris_id", iris_id)

# 两张预测表用不同的顺序，比较时要认准 iris_id。
three = sorted(zip(id_val, answers[3]), reverse=True)
five = list(zip(id_val, answers[5]))


tables = {
    "valid.csv": [
        "valid_row iris_id sepal_length sepal_width petal_length petal_width truth".split(),
        *valid,
    ],
    "three.csv": [["iris_id", "guess"], *three],
    "five.csv": [["iris_id", "guess"], *five],
}


def compare(path, expected):
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = csv.reader(f, strict=True)
            for i, (saved, rebuilt) in enumerate(zip_longest(rows, expected)):
                if saved is None or rebuilt is None:
                    raise SystemExit(f"{path.name} 记录数不符，首次差异在第 {i} 条")
                if saved != list(map(str, rebuilt)):
                    where = "表头" if i == 0 else f"第 {i} 条记录"
                    raise SystemExit(f"{path.name} {where}与重建结果不符")
    except (OSError, UnicodeError, csv.Error) as exc:
        raise SystemExit(f"无法读取 {path.name}，{exc}") from exc


if args.check:
    for name, records in tables.items():
        compare(Path(__file__).with_name(name), records)
    print("验证集、3 近邻和 5 近邻三张表与重建结果一致。")
else:
    train = [
        (i, n, *x, label)
        for i, (n, x, label) in enumerate(zip(id_fit, X_fit, y_fit, strict=True), 1)
    ]
    tables["train.csv"] = [
        "train_row iris_id sepal_length sepal_width petal_length petal_width truth".split(),
        *train,
    ]
    tables["votes.csv"] = ["iris_id k rank train_row train_id distance".split(), *votes]
    folder.mkdir()
    for name, records in tables.items():
        with (folder / name).open("x", encoding="utf8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(records)
