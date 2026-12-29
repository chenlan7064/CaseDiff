# 用自己的预测生成鸢尾花报告

[第一次分类](https://chenlan7064.github.io/2026/12/27/2026-12-27-iris-knn/)留出了测试集。这里保持那次划分，只从训练部分再划出验证集，用它比较 3 近邻和 5 近邻。测试集不参与选参。

## 先查一朵花

在仓库根目录运行，只需 Python 标准库。

```sh
python -BS examples/iris/explain.py --html votes.html
python -BS examples/iris/explain.py 71
```

打开 `votes.html`，看 71 号的两次投票。它是验证集第 21 行，真实类别为 1。最近的一票来自训练集第 88 行，即原始编号 150，投给了类别 2。前三票里还有两票给类别 1。改取五个邻居，111 号和 104 号各给类别 2 加了一票。

换成 86 号。先遮住最后两票，分别数出两类的票数，再和报告对照。省略编号会列出所有至少分错一次的花。

## 在自己的训练结果里查

从仓库根目录打开终端，确认能看到 `casediff.py`。运行[重建脚本](rebuild.py)需要 scikit-learn，比较已有 CSV 仍然只用 Python 标准库。

已按[环境教程](https://chenlan7064.github.io/2026/12/27/2026-12-27-uv-windows/)安装 uv，可以直接运行下面两行。第一次使用需要联网安装依赖。

```sh
uv run --python 3.12 --with scikit-learn==1.7.2 python examples/iris/rebuild.py
uv run --python 3.12 python -BS casediff.py predictions/valid.csv predictions/three.csv predictions/five.csv --id iris_id --html report.html
```

已有 Python 3.12 或 3.13 和 scikit-learn 环境，也可以用下面两行代替。

```sh
python examples/iris/rebuild.py
python -BS casediff.py predictions/valid.csv predictions/three.csv predictions/five.csv --id iris_id --html report.html
```

以上两行生成普通报告。要看同一次训练的投票，把数据目录指向 `predictions`。省略 `--folder` 会读取随附示例。

```sh
python -BS examples/iris/explain.py --folder predictions --html my-votes.html
```

输出保存在当前目录。再次运行前把 `predictions` 文件夹和已生成的报告移到别处。仓库中的示例文件不会改动。

只想确认仓库中的 `valid.csv`、`three.csv` 和 `five.csv` 能否重建时，可以在仓库根目录单独运行下面这条命令。它重新训练后按文件顺序核对表头、编号、测量值和预测，保留现有的 `predictions` 与报告。这一步只针对默认划分的三张表，平时比较两份预测仍按编号对齐。用 `python -BS -m unittest test_iris_votes` 可另外核对示例训练表和投票距离。

```sh
uv run --python 3.12 --with scikit-learn==1.7.2 python examples/iris/rebuild.py --check
```

## 对照两次预测

打开 `report.html`。两次都答对了 23 朵。查看退步和改善，找到发生变化的两朵花。

|原始编号 iris_id|真实类别|3 近邻|5 近邻|
|---|---|---|---|
|71|1|1|2|
|86|1|2|1|

两份预测只在这两朵花上不同。若关心类别 1 有没有漏掉，两次各漏一朵，漏掉的对象换了。

`rebuild.py` 先按原数据顺序从 1 编号，让编号跟着数据一起划分。均值和标准差只从 96 条训练记录里计算。原表按类别排列，编号本身就透露了类别，因此只用它回查样本。每次预测后都将结果保存在 `answers[k]`，这样第二次运行不会覆盖第一组预测。

保存时，`three.csv` 按原编号倒序，`five.csv` 保留验证集顺序。打开两张表，第一条数据分别是 149 号和 101 号。可以在三份表中分别找到 `iris_id` 为 71 的记录，对照上表的第一行。`valid_row` 只是验证集中的行号，不能用来对齐这三张表。

重建脚本另存 `train.csv` 和 `votes.csv`。每个模型分别对标准化后的验证样本调用 `kneighbors`，用返回的位置查同一次训练的原始编号，训练行号从 1 开始。两组票独立保存。核票时按训练行找到类别，票数相同取较小的类别编号。程序检查行号和投票结果，不从测量值重算距离。

## 换一批验证样本

已安装 scikit-learn 的环境可运行下面两行。如果用 uv，第一行开头的 `python` 换成 `uv run --python 3.12 --with scikit-learn==1.7.2 python`。

```sh
python examples/iris/rebuild.py --seed 7 --output split7
python -BS examples/iris/explain.py --folder split7
```

只改变第二次划分。先找出两次都错的花，看看加两票后为什么仍未改对。再找出从对变错的花，核对它在原实验中是训练样本还是验证样本。

<details><summary>对照结果</summary>

84 号真实类别为 1，前三票全给了 2，后两票各给 1 和 2 一票。150 号真实类别为 2，前三票是 1、2、2，后两票都是 1。它在原实验里给 71 号投过票，这次自己成了验证样本。两轮分数不宜用来比较同一批花上的优劣。

</details>

数据来自 scikit-learn 收录的 [Iris，R. A. Fisher](https://doi.org/10.24432/C56C76)，沿用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。脚本重新划分数据，加入编号、预测、邻居位置和距离。原目录的 `tree.csv` 不在这次近邻实验范围内。
