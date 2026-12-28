"""按同一批编号比较两份分类或判定结果。"""
import argparse
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from paired import compare


@dataclass(frozen=True)
class Case:
    key: str
    truth: str
    before: str
    after: str
    status: str
    detail: str


def read_csv(path, key, label, detail=None):
    values, notes = {}, {}
    fields = [key,label] + ([detail] if detail else [])
    if len(set(fields)) != len(fields):
        raise ValueError("编号、标签和说明必须使用不同列")
    with path.open("r",encoding="utf-8-sig",newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader,[])
            columns = set(header)
            if len(columns)!=len(header) or any(not h.strip() for h in header):
                raise ValueError("列名为空或重复")
            for field in fields:
                if field not in header:
                    raise ValueError(f"缺少列 {field!r}")
            indices = [header.index(f) for f in fields]
            for row in reader:
                if not row:
                    continue
                if row[0].startswith("\ufeff"):
                    raise ValueError("首列以 BOM 开头，请检查是否拼接了带重复表头的文件")
                if len(row)!=len(header):
                    raise ValueError("数据列数与表头不同")
                if set(row) == columns:
                    raise ValueError("疑似重复表头，请检查拼接文件的列顺序")
                ident,answer,*info = [row[j] for j in indices]
                if not ident.strip() or not answer.strip():
                    raise ValueError("编号或标签为空")
                if any(c in ident+answer for c in "\r\n\x00"):
                    raise ValueError("编号或标签含换行或空字符")
                if ident!=ident.strip() or answer!=answer.strip():
                    raise ValueError("编号或标签首尾含空白，请先核对")
                if ident in values:
                    raise ValueError(f"重复编号 {ident!r}")
                values[ident] = answer
                notes[ident] = info[0].replace("\r\n","\n").replace("\r","\n") if info else ""
        except (csv.Error,ValueError) as exc:
            raise ValueError(f"{path.name} 第 {reader.line_num} 行，{exc}") from exc
    if not values:
        raise ValueError(f"{path.name} 没有数据")
    return values,notes


def evaluate(reference, baseline, candidate, key="id", truth="truth", guess="guess", detail=None):
    expected,notes = read_csv(reference,key,truth,detail)
    before,_ = read_csv(baseline,key,guess)
    after,_ = read_csv(candidate,key,guess)
    problems = []
    for label,table in (("旧结果",before),("新结果",after)):
        for kind,ids in (("缺少",expected.keys()-table.keys()),("多出",table.keys()-expected.keys())):
            if ids:
                problems.append(f"{label}{kind} {len(ids)} 条，例如 {sorted(ids)[:3]}")
    if problems:
        raise ValueError("；".join(problems))
    groups = compare(expected,before,after)
    names = {"只甲对":"退步","只乙对":"改善","都错":"都错","都对":"都对"}
    return [Case(i,expected[i],before[i],after[i],names[g],notes[i])
            for g in names for i in groups[g]]


def counts(rows):
    return {k:sum(r.status==k for r in rows) for k in ("退步","改善","都错","都对")}


def summary(rows):
    n = counts(rows)
    return (f"旧结果 {n['都对']+n['退步']}/{len(rows)}   新结果 {n['都对']+n['改善']}/{len(rows)}   "
            + "   ".join(f"{label} {size}" for label,size in n.items()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name,help_text in [("reference","标准答案"),("baseline","旧结果"),("candidate","新结果")]:
        parser.add_argument(name, type=Path, help=help_text+" CSV")
    parser.add_argument("--id",default="id",help="三个文件的编号列，默认 id")
    parser.add_argument("--truth",default="truth",help="标准答案列")
    parser.add_argument("--guess",default="guess",help="两份结果的预测列")
    parser.add_argument("--detail",help="标准答案中的说明列，可选")
    parser.add_argument("--title",default="两次结果对照",help="报告标题")
    parser.add_argument("--html",type=Path,help="另存离线 HTML 报告，不覆盖现有文件")
    parser.add_argument("--json",action="store_true",help="只向标准输出写 JSON")
    args = parser.parse_args(argv)
    try:
        rows = evaluate(args.reference,args.baseline,args.candidate,
                        args.id,args.truth,args.guess,args.detail)
        if args.html:
            from report import render
            page = render(rows,counts(rows),args.title,args.baseline.name,args.candidate.name)
            with args.html.open("x",encoding="utf-8") as f:
                f.write(page)
    except FileExistsError:
        parser.error("报告已存在，请换文件名")
    except (OSError,ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(dict(counts=counts(rows),cases=[vars(r) for r in rows]),ensure_ascii=False))
        return
    print(summary(rows))
    for row in rows:
        if row.status!="都对":
            print(f"{row.status}  {row.key!r}   标准 {row.truth!r}   {row.before!r} → {row.after!r}",
                  repr(row.detail) if row.detail else "")


if __name__=="__main__":
    for stream in (sys.stdout,sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    main()
