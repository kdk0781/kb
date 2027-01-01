"""Actual HF variable 6-row layout from user screenshot; legacy balance is not new balance."""
import unittest,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import smart_text as st,assist as a,update as u

class BalanceTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.stamp=u.now();self.date=self.stamp.date().isoformat()
        self.header="기준금리\t가산금리\t우대금리\t최저금리\t최고금리"
        self.data=[
            ("신규COFIX6개월","3.74","2.55","1.40","4.89","6.29"),
            ("신규COFIX12개월","3.74","2.65","1.40","4.99","6.39"),
            ("잔액COFIX6개월","3.38","2.52","1.40","4.50","5.90"),
            ("잔액COFIX12개월","3.38","2.46","1.40","4.44","5.84"),
            ("신잔액COFIX6개월","3.02","3.18","1.40","4.80","6.20"),
            ("신잔액COFIX12개월","3.02","3.09","1.40","4.71","6.11")]
    def raw(self,rows=None,vertical=False):
        sep="\n" if vertical else "\t"
        return "개인뱅킹\n금리 및 이율\n대출금리\n기준일자 : "+self.date.replace("-",".")+" (연이율, %)\n"+self.header+"\n"+"\n".join(sep.join(r) for r in (rows if rows is not None else self.data))+"\n잔액COFIX 금리는 2019.7.16부터 신규약정중단"
    def run_extract(self,sid="hf_variable",rows=None,vertical=False):
        text,date=st.extract(self.c,sid,self.raw(rows,vertical))
        self.assertEqual(date,self.date)
        self.assertNotIn("\n잔액COFIX",text)
        rec=a.parse_record(self.c,sid,text,self.c["sources"][sid]["url"],"",True,stamp=self.stamp)
        by={r["row"]:r for r in rec["rows"]}
        self.assertEqual(set(by),u.COFIX_KEYS)
        self.assertEqual(by["s6"]["basis_rate"],"3.02")
        self.assertEqual(by["s6"]["spread_rate"],"3.18")
        self.assertEqual(by["s12"]["spread_rate"],"3.09")
        return rec
    def test_current_hf_actual(self):self.run_extract()
    def test_vertical_clipboard(self):self.run_extract(vertical=True)
    def test_other_four_row_products(self):
        for sid in ("hug_variable","sgi_variable","office"):
            with self.subTest(sid=sid):self.run_extract(sid)
    def test_without_legacy_rows(self):self.run_extract(rows=self.data[:2]+self.data[4:])
    def test_korean_legacy_labels(self):
        rows=[(r[0].replace("COFIX","코픽스"),*r[1:]) for r in self.data]
        self.run_extract(rows=rows)
    def test_absent_new_balance_cannot_use_legacy(self):
        with self.assertRaises(u.GuardError):st.extract(self.c,"hf_variable",self.raw(self.data[:4]))
    def test_bad_legacy_arithmetic_blocks(self):
        rows=list(self.data);rows[2]=(*rows[2][:-2],"9.50",rows[2][-1])
        with self.assertRaises(u.GuardError):st.extract(self.c,"hf_variable",self.raw(rows))
    def test_missing_new_balance_after_unknown_row(self):
        rows=list(self.data);rows[2]=("미확인COFIX6개월",*rows[2][1:])
        with self.assertRaises(u.GuardError):st.extract(self.c,"hf_variable",self.raw(rows))
    def test_resume_2_registered_products_then_hf(self):
        from test_smart_text import SmartTextTests
        from test_hybrid import sample
        prior=SmartTextTests();prior.setUp()
        mort,date=st.extract(self.c,"mort",prior.raw)
        fixed=sample(self.c,"hf_fixed",u.read_script()[2],self.stamp)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"assist_draft.json"
            draft=a.Draft(self.c,path)
            draft.add("mort",a.parse_record(self.c,"mort",mort,self.c["sources"]["mort"]["url"],date,True,stamp=self.stamp))
            draft.add("hf_fixed",a.parse_record(self.c,"hf_fixed",fixed,self.c["sources"]["hf_fixed"]["url"],date,True,stamp=self.stamp))
            reopened=a.Draft(self.c,path);reopened.load()
            self.assertEqual(reopened.progress(),(2,7));self.assertEqual(reopened.next(),"hf_variable")
            reopened.add("hf_variable",self.run_extract())
            self.assertEqual(reopened.progress(),(3,11));self.assertEqual(reopened.next(),"hug_fixed")
    def test_duplicate_legacy_blocks(self):
        rows=self.data[:3]+self.data[2:]
        with self.assertRaises(u.GuardError):st.extract(self.c,"hf_variable",self.raw(rows))
if __name__=="__main__":unittest.main()
