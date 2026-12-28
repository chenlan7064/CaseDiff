import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from casediff import evaluate, counts

ROOT = Path(__file__).resolve().parent
IRIS = ROOT/"examples/iris"
SEARCH = ROOT/"examples/retrieval"


class Examples(unittest.TestCase):
    def test_two_classifiers(self):
        rows = evaluate(IRIS/"valid.csv",IRIS/"three.csv",IRIS/"five.csv",key="iris_id")
        self.assertEqual(counts(rows), {"退步":1,"改善":1,"都错":0,"都对":22})
        self.assertEqual([(r.key,r.status) for r in rows[:2]],[("71","退步"),("86","改善")])

    def test_shared_miss(self):
        rows = evaluate(IRIS/"valid.csv",IRIS/"five.csv",IRIS/"tree.csv",key="iris_id")
        self.assertEqual([(r.key,r.status) for r in rows[:2]],[("53","退步"),("71","都错")])

    def test_retrieval(self):
        rows = evaluate(SEARCH/"target.csv",SEARCH/"keyword.csv",SEARCH/"dense.csv",detail="question")
        self.assertEqual([r.key for r in rows if r.status=="退步"],["M2","S1"])
        self.assertEqual([r.key for r in rows if r.status=="改善"],["M3","T2"])
        self.assertEqual(counts(rows)["都对"],4)
        self.assertTrue(all(r.detail for r in rows))


class AlternateInputs(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="中文 对照 ")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ref,self.old,self.new=[self.root/(s+".csv") for s in ("标准","甲","乙")]
        self.ref.write_text('id,truth,info\n01,猫,"题目,一"\n1,狗,"第二\n行"\n',encoding="utf-8-sig")
        self.old.write_text("id,guess\n1,狗\n01,狗\n",encoding="utf8")
        self.new.write_text("id,guess\n01,牛\n1,猫\n",encoding="utf8")

    def cli(self,*args):
        return subprocess.run([sys.executable,"-BS",str(ROOT/"casediff.py"),
                               self.ref,self.old,self.new,*args],cwd=self.root,
                              capture_output=True,encoding="utf8")

    def test_bom_exact_ids_changed_wrong_and_multiline(self):
        r=self.cli("--json","--detail","info")
        self.assertEqual(r.returncode,0,r.stderr)
        items=json.loads(r.stdout)["cases"]
        self.assertEqual([(i["key"],i["status"]) for i in items],[("1","退步"),("01","都错")])
        self.assertEqual(items[0]["detail"],"第二\n行")
        self.assertEqual(items[1]["detail"],"题目,一")

    def test_order_and_direction(self):
        result=evaluate(self.ref,self.old,self.new)
        self.new.write_text("id,guess\n1,猫\n01,牛\n",encoding="utf8")
        self.assertEqual(evaluate(self.ref,self.old,self.new),result)
        self.assertEqual(evaluate(self.ref,self.new,self.old)[0].status,"改善")

    def test_duplicate_in_each(self):
        for path in (self.ref,self.old,self.new):
            data=path.read_bytes()
            with path.open("a",encoding="utf8") as f:
                f.write("01,猫,题目\n" if path==self.ref else "01,猫\n")
            with self.assertRaisesRegex(ValueError,"重复编号"):
                evaluate(self.ref,self.old,self.new)
            path.write_bytes(data)

    def test_missing_extra_does_not_write(self):
        self.new.write_text("id,guess\n01,猫\n2,狗\n",encoding="utf8")
        report=self.root/"out.html"
        result=self.cli("--html",report)
        self.assertEqual(result.returncode,2)
        self.assertFalse(report.exists())
        self.assertEqual(result.stdout,"")
        self.assertIn("缺少",result.stderr)
        self.assertIn("多出",result.stderr)

    def test_reordered_header_in_appended_batch(self):
        report = self.root / "combined.html"
        paths = (self.ref, self.old, self.new)
        for broken in paths:
            with self.subTest(file=broken.name):
                for path in paths:
                    field = "truth" if path == self.ref else "guess"
                    text = f"id,{field},scope,split\nA,命中,文件,dev\n"
                    if path == broken:
                        text += f"id,{field},split,scope\nB,命中,dev,段落\n"
                    else:
                        text += "B,命中,文件,dev\n"
                    path.write_text(text, encoding="utf8")
                result = self.cli("--json", "--html", report)
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"{broken.name} 第 3 行", result.stderr)
                self.assertIn("重复表头", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertFalse(report.exists())

        # 同时拼错三张表时，编号集合仍相同，不能靠缺号检查兜底。
        for path in paths:
            field = "truth" if path == self.ref else "guess"
            scope = "段落" if path == self.new else "文件"
            path.write_text(f"id,{field},scope,split\nA,命中,文件,dev\n"
                            f"id,{field},split,scope\nB,命中,dev,{scope}\n", encoding="utf8")
        result = self.cli("--json", "--html", report)
        self.assertEqual(result.returncode, 2)
        self.assertIn("重复表头", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertFalse(report.exists())

        # 不同文件可以有不同列序，单个值与列名相同也合法。
        self.ref.write_text("id,truth\nid,猫\n", encoding="utf8")
        self.old.write_text("guess,id\n猫,id\n", encoding="utf8")
        self.new.write_text("id,guess\nid,猫\n", encoding="utf8")
        self.assertEqual(self.cli("--json").returncode, 0)

    def test_repeated_header_after_concatenation(self):
        for f in (self.ref,self.old,self.new):
            header = "id,truth" if f==self.ref else "id,guess"
            f.write_text(header+"\n1,A\n"+header+"\n2,B\n",encoding="utf8")
        path=self.root/"out.html"
        result=self.cli("--html",path)
        self.assertEqual(result.returncode,2)
        self.assertIn("标准.csv 第 3 行",result.stderr)
        self.assertIn("重复表头",result.stderr)
        self.assertFalse(path.exists())
        self.assertEqual(result.stdout,"")

    def test_concatenated_utf8_bom(self):
        for i, id_field in enumerate(("id", '"id"')):
            path = self.root/f"out-{i}.html"
            with self.subTest(id_field=id_field):
                for f in (self.ref, self.old, self.new):
                    header = id_field + (",truth" if f == self.ref else ",guess")
                    f.write_bytes((header+"\r\n1,A\r\n").encode("utf-8-sig") +
                                  (header+"\r\n2,B\r\n").encode("utf-8-sig"))
                result = self.cli("--html", path)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn("标准.csv 第 3 行", result.stderr)
                self.assertIn("BOM", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertFalse(path.exists())

    def test_one_bom_and_quoted_multiline_detail(self):
        self.ref.write_bytes('id,truth,note\n01,A,"第一行\n\ufeff第二行"\n02,B,注\n'.encode("utf-8-sig"))
        for f in (self.old,self.new):
            f.write_bytes("id,guess\n02,B\n01,A\n".encode("utf-8-sig"))
        rows = evaluate(self.ref,self.old,self.new,detail="note")
        self.assertEqual(counts(rows)["都对"],2)
        self.assertEqual(next(r.detail for r in rows if r.key=="01"),"第一行\n\ufeff第二行")

    def test_bad_csv(self):
        for data in ["","id,guess\n","id,guess\n01,A \n1,B","id,guess\n 01,A\n1,B","id,guess,guess\n01,a,b","id,guess\n1,",
                     "id,guess\n,b","id,guess\n1,b,c",'id,guess\n1,"b',
                     "id,guess\n01,a\n1", "id,missing\n1,a"]:
            with self.subTest(data=data):
                self.new.write_text(data,encoding="utf8")
                with self.assertRaises(ValueError):
                    evaluate(self.ref,self.old,self.new)

    def test_escaped_report_and_no_overwrite(self):
        self.new.write_text('id,guess\n01,<b>hi</b>\n1,狗\n',encoding="utf8")
        path=self.root/"查看.html"
        r=self.cli("--title","A<B","--html",path)
        self.assertEqual(r.returncode,0,r.stderr)
        page=path.read_text("utf8")
        self.assertIn("A&lt;B",page)
        self.assertIn("&lt;b&gt;hi&lt;/b&gt;",page)
        self.assertNotIn(str(self.root),page)
        self.assertNotIn("<script",page)
        self.assertEqual(self.cli("--html",path).returncode,2)
        self.assertEqual(page,path.read_text("utf8"))


if __name__=="__main__":
    unittest.main()
