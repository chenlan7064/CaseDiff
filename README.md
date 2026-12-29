# CaseDiff

比较两次实验，直接列出哪些样本从对变错、从错变对、两次都错。输入是标准答案和两份预测，按编号匹配。适用于分类标签或已有明确判分规则的任务。

## 两分钟试用

解压后在含 `casediff.py` 的目录打开终端。需要 Python 3.12 或 3.13，仅使用标准库。若用 PowerShell 且解释器不在 PATH，可将命令开头的 `python` 换成 `& '解释器的完整路径'`。

```sh
python -BS casediff.py examples/iris/valid.csv examples/iris/three.csv examples/iris/five.csv --id iris_id --title "鸢尾花 · 3 近邻换成 5 近邻" --html flowers.html
```

双击新生成的 `flowers.html`。两次都是 23/24。按原始编号看，71 号退步、86 号改善。

运行 `python -BS examples/iris/explain.py --html votes.html` 查看每一票。用 71 号作例子，先数前三票，再看哪两朵花改变了结果。

再用同一批验证样本比较 5 近邻和决策树。把报告另存为 `tree.html`，保留上次的结果。

```sh
python -BS casediff.py examples/iris/valid.csv examples/iris/five.csv examples/iris/tree.csv --id iris_id --title "鸢尾花 · 5 近邻换成决策树" --html tree.html
```

这次 53 号退步，71 号两次都错。报告文件不会被覆盖，重跑时换文件名，或省略 `--html 文件名`。

[从训练到报告](examples/iris/README.md) 可以用 scikit-learn 重新训练两个近邻分类器，保存自己的预测，再按原始编号找出两次各自分错的花。运行其中的 `--check` 命令能核对测量值和预测是否与训练结果一致。标准库测试可从随附的测量值复算邻居距离，不重新训练模型。

## 比较检索结果

把同一批问题的关键词排名换成向量排名，比较**去重后的前三篇是否包含指定文件**。

```sh
python -BS casediff.py examples/retrieval/target.csv examples/retrieval/keyword.csv examples/retrieval/dense.csv --match scope --match question --match corpus --detail question --title "中文查找 · 前三篇是否找到指定文件" --html search.html
```

两边都是 6/8。M2、S1 退步，M3、T2 改善。点击报告底部的“都对”查看其他四题。这里给程序的是上游算好的命中标记。找到文件不代表找到了完整段落，也不代表模型答对了问题。

要从排名重新计算，按[检索练习](examples/retrieval/README.md)在另一批 44 篇笔记上复做。上面的旧例用 41 篇，只有判分表。

### 把结果交给别人复核

在项目根目录执行下面的命令。报告会写明标准表、旧结果和新结果的文件名，显示评分规则和语料版本。题目逐行核对，内容留在本地。

```sh
cd examples/retrieval
python -BS ../../casediff.py target.csv keyword.csv dense.csv --match question --show-match scope --show-match corpus --html handoff.html
cd ../..
```

回到根目录后，单独分享 `examples/retrieval/handoff.html`。前面的 `search.html` 含全部题目，折叠的记录也在文件里。

`--show-match` 会先按编号检查三张表，再要求整列只有一个值。每道题不同的字段用 `--match`。若两份预测同名，先改成便于区分的文件名。自填标题不参与校验。

### 改变评分规则后

`keyword.csv` 和 `passage.csv` 来自同一次关键词排名。前者看前三篇文件有没有指定笔记，后者看前三段有没有完整原文。S2 找到了文件，目标 SQL 却在前三段之外。直接比较命中标记会把它列为退步，检索算法其实没有变化。

```sh
python -BS casediff.py examples/retrieval/target.csv examples/retrieval/keyword.csv examples/retrieval/passage.csv --match scope --match question --match corpus
```

这条命令应当停止。第一题 M1 的评分规则 `scope` 就已不同，即使它在两张表里的命中标记相同，也不会继续打分。把末尾的 `passage.csv` 换成 `updated.csv`，程序会指出另一个差别。这次题目和评分规则没变，学习笔记从 41 篇变为 44 篇，部分原文也有调整。关键词检索新找到了 T2。语料版本 `corpus` 能帮助区分资料变化和算法变化。

要单独观察评分规则或语料变化，可去掉相应的 `--match 列名`，保留其余检查。

## 交接分类预测

两份表都写着 `1`，旧表用它表示垃圾邮件，新表却用它表示正常邮件。直接比较数字会把正确的分类算错。交接时保留原始样本编号，另存每次导出实际使用的标签映射。若映射不同，先把两份预测还原为类别名，再按同一套标准判分。

如果三份 CSV 都带有整表一致的 `label_map` 列（例如 `0=ham|1=spam`），可以在比较命令后加 `--show-match label_map`。映射不一致时程序停止。通过后，列值会显示在报告中。只需核对、不希望报告显示值时用 `--match label_map`。程序无法推断缺失或误填的映射。仓库中的鸢尾花预测只有 `iris_id` 和 `guess`，要查标签含义需回看生成预测的代码。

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
- `--match` 按编号核对三张表中的同名列，可以多次指定。缺列、空值或内容不一致时停止，不生成报告。只统一换行符，保留大小写和首尾空格。未指定时只按编号对齐。普通模式会在标准错误流显示一行提醒，成功时退出码仍为 0。`--json` 不显示这行提醒。
- `--detail` 可指定标准答案表的一列作为说明。`--json` 输出各组数量和全部样本，适合下游读取。用 `python -BS -m unittest -v` 运行测试。

三份文件的编号必须唯一、非空且集合一致。UTF-8 文件开头可带 BOM（字节顺序标记）。数据行首列以该标记开头时会报错，请核对是否直接拼接了两份文件。不同文件可以各用自己的列顺序。同一个文件内，若一整行恰好包含全部列名，即使顺序不同，也按疑似重复表头拒绝。合并分批导出的 CSV 前，先把每批列顺序对齐，再保留一个表头。没有第二个表头时，程序无法从普通数据行判断是否换过列序。缺列、多列、重复列名、编号和标签首尾留白也会导致输入失败。报告包含输入文件名、编号、标准答案、预测值和选填说明。核对列默认只显示列名。用 `--show-match` 时，终端和 HTML 都会显示选定的值和三个文件名，JSON 增加 conditions 和 sources。另选作说明的列会显示内容。分享前检查是否含敏感信息。

## 适用范围和数据

本地原型将小文件读入内存，逐条等权比较。输入文件应记录真实的样本和评分规则。三张表若都填错了同一个值，程序无法识别。它无法判断开放式文本的语义正确性，也不计算差异的统计显著性。

- 鸢尾花沿用此前的学习实验，从 [Fisher, R. (1936). Iris. UCI](https://doi.org/10.24432/C56C76) 的 scikit-learn 版本抽取 96 条训练和 24 条验证记录，重排并增加原始编号，另附模型预测和近邻投票。数据采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- 中文检索样例使用 8 个改写问题。原实验有 41 篇笔记、351 个片段，更新后有 44 篇笔记、386 个片段。`corpus` 标识当次笔记片段与问题清单的版本。两次都有判分表，44 篇的实验还提供匿名片段位置和逐段得分，可重算排名。重跑上游检索还需要原笔记和模型。
- [设计与验收](DESIGN.md) · [命令行](casediff.py) · [原逐例比较函数](paired.py) · [报告生成](report.py)
