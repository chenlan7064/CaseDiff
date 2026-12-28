"""从命令行生成离线报告，检查实际输入与允许展示的字段。"""
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples/retrieval"


class Handoff(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="只在本机 ")
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name)
        self.page = self.path/"view.html"

    def call(self, tables, *args, fail=False):
        process = subprocess.run(
            [sys.executable, "-BS", ROOT/"casediff.py", *tables, *args,
             "--json", "--html", self.page],
            cwd=self.path, capture_output=True, encoding="utf8", timeout=15)
        self.assertEqual(process.returncode, 2 if fail else 0, process.stderr)
        if fail:
            self.assertFalse(self.page.exists())
            self.assertEqual(process.stdout, "")
            return process.stderr
        return json.loads(process.stdout), self.page.read_text("utf8")

    def test_retrieval(self):
        tables = [EXAMPLES/name for name in ("target.csv","keyword.csv","dense.csv")]
        data, page = self.call(tables, "--match","question","--show-match","scope",
                               "--show-match","corpus")
        self.assertEqual(data["matched_columns"], ["question","scope","corpus"])
        self.assertEqual(data["conditions"], {"scope":"前三篇含指定文件","corpus":"notes-93d305d574a8"})
        self.assertEqual(data["sources"], {"reference":"target.csv","baseline":"keyword.csv","candidate":"dense.csv"})
        self.assertEqual(data["counts"], {"改善":2,"退步":2,"都对":4,"都错":0})
        for value in [*data["conditions"].values(), *data["sources"].values()]:
            self.assertIn(value,page)
        self.assertNotIn("标准化时怎么",page+json.dumps(data,ensure_ascii=False))

    def write_tables(self, values):
        tables=[]
        for label,file in (("truth","标准"),("guess","旧"),("guess","新")):
            dest=self.path/(file+".csv")
            with dest.open("w",encoding="utf8",newline="") as f:
                writer=csv.writer(f)
                writer.writerow(["id",label,"scope","input"])
                for key,item in enumerate(values[file],1):
                    writer.writerow([key,"B" if file=="旧" else "A",item,"隐藏"+str(key)])
            tables.append(dest)
        return tables

    def test_reject_another_metric_and_mixed_rows(self):
        for kind in ("mixed","different"):
            values={name:["原范围","私人实验"] for name in ("标准","旧","新")}
            if kind=="different":
                values["新"]=["原范围","另一条私人记录"]
            error=self.call(self.write_tables(values),"--show-match","scope",fail=True)
            self.assertIn("scope",error)
            self.assertIn("多个值" if kind=="mixed" else "新结果",error)
            self.assertNotIn("私人",error)

    def test_private_by_default(self):
        tables=self.write_tables({name:["私人实验","私人实验"] for name in ("标准","旧","新")})
        data,page=self.call(tables,"--match","scope")
        self.assertNotIn("conditions",data)
        self.assertNotIn("sources",data)
        self.assertNotIn("私人实验",page+json.dumps(data,ensure_ascii=False))

    def test_actual_direction_and_escaped_text(self):
        scope='<b>确认 & 回查</b>'
        ref,a,b=self.write_tables({name:[scope,scope] for name in ("标准","旧","新")})
        data,page=self.call([ref,b,a],"--title","一份自填标题","--match","input",
                            "--match","scope","--show-match","scope")
        self.assertEqual(data["sources"]["baseline"],b.name)
        self.assertEqual(data["sources"]["candidate"],a.name)
        self.assertEqual(data["matched_columns"],["input","scope"])
        self.assertEqual(data["counts"]["退步"],2)
        self.assertIn("&lt;b&gt;确认 &amp; 回查&lt;/b&gt;",page)
        self.assertIn("旧 · 新.csv",page)
        self.assertIn("新 · 旧.csv",page)
        for secret in ("隐藏1", "隐藏2", self.path.name):
            self.assertNotIn(secret, page+json.dumps(data,ensure_ascii=False))

    def test_same_basename(self):
        ref,old,new=self.write_tables({name:["核对","核对"] for name in ("标准","旧","新")})
        pair=[]
        for src in (old,new):
            dest=self.path/src.stem/"results.csv"
            dest.parent.mkdir()
            dest.write_bytes(src.read_bytes())
            pair.append(dest)
        _,page=self.call([ref,*pair],"--show-match","scope")
        self.assertIn("两份预测文件同名",page)
        self.assertNotIn(self.path.name,page)

    def test_invalid_fields(self):
        tables=self.write_tables({name:["核对","核对"] for name in ("标准","旧","新")})
        for fields in [("id",), ("none",), ("scope","scope"), ("truth",), (" ",)]:
            args=[arg for name in fields for arg in ("--show-match",name)]
            error=self.call(tables,*args,fail=True)
            self.assertNotIn("unrecognized arguments",error)


if __name__ == "__main__":
    unittest.main()
