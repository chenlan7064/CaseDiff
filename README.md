# CaseDiff

比较两次实验，直接列出哪些样本从对变错、从错变对、两次都错。输入是标准答案和两份预测，按编号匹配。适用于分类标签或已有明确判分规则的任务。

## 两分钟试用

解压后在含 `casediff.py` 的目录打开终端。需要 Python 3.12 或 3.13，仅使用标准库。若用 PowerShell 且解释器不在 PATH，可将命令开头的 `python` 换成 `& '解释器的完整路径'`。

```sh
python -BS casediff.py examples/iris/valid.csv examples/iris/three.csv examples/iris/five.csv --id iris_id --title "鸢尾花 · 3 近邻换成 5 近邻" --html flowers.html
```

双击新生成的 `flowers.html`。两次都是 23/24。按原始编号看，71 号退步、86 号改善。把 `three.csv` 和 `five.csv` 换成 `five.csv` 和 `tree.csv`，应看到 53 号退步，71 号两次都错。报告文件不会被覆盖，重跑时换文件名，或省略 `--html 文件名`。

用 `python -BS examples/iris/explain.py --html votes.html` 查看每朵花的投票。先数 71 号的前三票，再看另外两票来自哪两朵。按[从训练到报告](examples/iris/README.md)可以用 scikit-learn 重训并核对另一批验证样本。

再看一个检索例子。把同一批问题的关键词排名换成向量排名，比较**去重后的前三篇是否包含指定文件**。

```sh
python -BS casediff.py examples/retrieval/target.csv examples/retrieval/keyword.csv examples/retrieval/dense.csv --detail question --title "中文查找 · 前三篇是否找到指定文件" --html search.html
```

两边都是 6/8。M2、S1 退步，M3、T2 改善。点击报告底部的“都对”查看其他四题。这里给程序的是上游算好的命中标记。找到文件不代表找到了完整段落，也不代表模型答对了问题。

想从排名开始算，可以[核对检索命中](examples/retrieval/README.md)。另一次实验保留了 44 篇笔记的分段位置和得分。用相同的排名分别检查文件和原文，找出文件排第一却没拿到 SQL 的原因。上面 41 篇的旧样例保留原结果。

## 换成自己的结果

把下面三张表分别存成 UTF-8 编码的 CSV，可以带 BOM。编号不要让电子表格自动转成数值。

`truth.csv`

```csv
id,truth,question
01,通过,有效请求
02,拒绝,缺少编号
```

`old.csv`

```csv
id,guess
02,通过
01,通过
```

`new.csv`

```csv
id,guess
01,拒绝
02,拒绝
```

```sh
python -BS casediff.py truth.csv old.csv new.csv --detail question
```

旧版和新版各答对一题。编号 01 退步，02 改善。删掉新表中的 02 再运行，程序应指出缺失编号，退出码为 2，且不会给出分数。

- `--id` 指定三份文件的公共编号列，默认 id。编号 01 和 1 分开处理。
- `--truth` 指定标准答案列，默认 truth。`--guess` 指定两份预测共用的结果列，默认 guess。按文本精确匹配，区分大小写。
- `--detail` 可指定标准答案表的一列作为说明。`--json` 输出各组数量和全部样本，适合下游读取。用 `python -BS -m unittest -v` 运行测试。

三份文件的编号必须唯一、非空且集合一致。UTF-8 文件开头可带 BOM（字节顺序标记）。数据行首列以该标记开头时会报错，请核对是否直接拼接了两份文件。不同文件可以各用自己的列顺序。同一个文件内，若一整行恰好包含全部列名，即使顺序不同，也按疑似重复表头拒绝。合并分批导出的 CSV 前，先把每批列顺序对齐，再保留一个表头。没有第二个表头时，程序无法从普通数据行判断是否换过列序。缺列、多列、重复列名、编号和标签首尾留白也会导致输入失败。报告包含输入文件名、编号、标准答案、预测值和选填说明。分享前检查是否含敏感信息。

## 适用范围和数据

本地原型将小文件读入内存，逐条等权比较。编号相同仍需确认样本内容和判分标准一致。它无法判断开放式文本的语义正确性，也不计算差异的统计显著性。

- 鸢尾花沿用此前的学习实验，从 [Fisher, R. (1936). Iris. UCI](https://doi.org/10.24432/C56C76) 的 scikit-learn 版本抽取 24 条验证记录，重排并增加原始编号，另附三份模型预测。数据采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- 中文检索样例来自 41 篇学习笔记的 8 个改写问题。两种方法分别在 351 个片段上排名，再按文件首次出现的位置去重。样例不含全文或模型。
- [设计与验收](DESIGN.md) · [命令行](casediff.py) · [原逐例比较函数](paired.py) · [报告生成](report.py)
