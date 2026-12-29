"""从原始数据重建两组近邻预测。在仓库根目录运行，需 scikit-learn。"""

import argparse
import csv
from pathlib import Path

from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--seed", type=int, default=42, help="只改变验证集划分")
cli.add_argument("--output", type=Path, default=Path("predictions"))
args = cli.parse_args()
folder = args.output
if folder.exists():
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


def save(name, header, records):
    with (folder / name).open("x", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(records)


folder.mkdir()
save(
    "valid.csv",
    "valid_row iris_id sepal_length sepal_width petal_length petal_width truth",
    valid,
)
save("three.csv", "iris_id guess", three)
save("five.csv", "iris_id guess", five)
train = [
    (i, n, *x, label)
    for i, (n, x, label) in enumerate(zip(id_fit, X_fit, y_fit, strict=True), 1)
]
save(
    "train.csv",
    "train_row iris_id sepal_length sepal_width petal_length petal_width truth",
    train,
)
save("votes.csv", "iris_id k rank train_row train_id distance", votes)
