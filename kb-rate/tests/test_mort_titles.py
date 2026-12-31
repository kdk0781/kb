import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import hybrid as h,update as u

# Exact rate-table shape/numbers supplied by user. No actual date was supplied;
# tests use current KST date only as a fixture input. Never publish these rates.
COPIED="""기준금리\t가산금리\t우대금리\t최저금리\t최고금리
금융채5년\t3.89\t2.17\t1.40\t4.66\t6.06
신규COFIX6개월\t3.74\t2.63\t1.40\t4.97\t6.37
신규COFIX12개월\t3.74\t2.81\t1.40\t5.15\t6.55
신잔액COFIX6개월\t3.02\t3.25\t1.40\t4.87\t6.27
신잔액COFIX12개월\t3.02\t3.21\t1.40\t4.83\t6.23

KB 주택담보대출_혼합(주택구입자금)
기준금리\t가산금리\t우대금리\t최저금리\t최고금리
금융채5년\t3.89\t2.17\t1.40\t4.66\t6.06"""
class MortgageTitles(unittest.TestCase):
    def parse(self,text=COPIED,confirmed=False):
        c=u.config();stamp=u.now()
        return {r["row"]:r for r in h.parse_text(c,"mort",text,c["sources"]["mort"]["url"],stamp.strftime("%Y%m%d"),True,stamp,first_variable_confirmed=confirmed)}
    def test_user_sample(self):
        r=self.parse(confirmed=True)
        self.assertEqual(len(r),6)
        self.assertEqual(r["m5"]["spread_rate"],"2.17")
        self.assertEqual(r["m5v"]["spread_rate"],"2.17")
        self.assertEqual(r["n6"]["basis_rate"],"3.74")
        self.assertEqual(r["s12"]["spread_rate"],"3.21")
        self.assertEqual(r["m5"]["official_discount"],"1.40")
    def test_full_title(self):
        self.assertEqual(len(self.parse("KB 주택담보대출_변동(주택구입자금)\n"+COPIED)),6)
    def test_distinct_spreads(self):
        text=COPIED.replace("3.89\t2.17\t1.40\t4.66\t6.06","3.89\t2.27\t1.40\t4.76\t6.16",1)
        r=self.parse(text,True)
        self.assertEqual(r["m5v"]["spread_rate"],"2.27")
        self.assertEqual(r["m5"]["spread_rate"],"2.17")
    def test_missing_confirmation(self):
        with self.assertRaisesRegex(u.GuardError,"표 유형 미확인"):self.parse()
    def test_conflicting_title(self):
        with self.assertRaises(u.GuardError):self.parse("KB 주택담보대출_혼합(주택구입자금)\n"+COPIED,True)
    def test_unlabeled_second_table(self):
        with self.assertRaises(u.GuardError):self.parse(COPIED.replace("KB 주택담보대출_혼합(주택구입자금)",""),True)
    def test_date_format(self):
        self.assertEqual(h.normalize_date("20270101").isoformat(),"2027-01-01")
        self.assertEqual(h.normalize_date("2027-01-01").isoformat(),"2027-01-01")
        for bad in ("20270230","20271301","2027-1-1"):
            with self.assertRaises(u.GuardError):h.normalize_date(bad)
    def test_duplicate_rows(self):
        with self.assertRaises(u.GuardError):self.parse(COPIED+"\n금융채5년\t3.89\t2.17\t1.40\t4.66\t6.06",True)
if __name__=="__main__":unittest.main()
