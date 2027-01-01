"""Regression from the user's real copied-table screenshot, plus whole-page text."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import smart_text as st,assist as a,update as u,hybrid as h,vision_grid as grid
from test_hybrid import sample
try:from PIL import Image,ImageDraw
except ImportError:Image=None

class SmartTextTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.date=u.now().date().isoformat();self.dot=self.date.replace("-",".")
        self.header="기준금리\t가산금리\t우대금리\t최저금리\t최고금리"
        self.variable="\n".join(["금융채6개월\t3.82\t2.50\t1.40\t4.92\t6.32","금융채12개월\t3.80\t2.46\t1.40\t4.86\t6.26","금융채5년\t3.89\t2.17\t1.40\t4.66\t6.06","신규COFIX6개월\t3.74\t2.63\t1.40\t4.97\t6.37","신규COFIX12개월\t3.74\t2.81\t1.40\t5.15\t6.55","신잔액COFIX6개월\t3.02\t3.25\t1.40\t4.87\t6.27","신잔액COFIX12개월\t3.02\t3.21\t1.40\t4.83\t6.23"])
        self.mixed="금융채5년\t3.89\t2.17\t1.40\t4.66\t6.06"
        self.meta=f"기준일자 : {self.dot} (연이율, %)\n\n대출금리표\n"
        self.raw=f"KB 주택담보대출_변동(주택구입자금)\n{self.meta}{self.header}\n{self.variable}\nKB 주택담보대출_혼합(주택구입자금)\n{self.meta}{self.header}\n{self.mixed}"
    def check(self,raw):
        text,date=st.extract(self.c,"mort",raw)
        self.assertEqual(date,self.date)
        rec=a.parse_record(self.c,"mort",text,self.c["sources"]["mort"]["url"],"",True)
        self.assertEqual({x["row"] for x in rec["rows"]},u.SOURCE_KEYS["mort"])
        self.assertNotIn("금융채6개월",text)
        self.assertNotIn("금융채12개월",text)
        return rec
    def test_user_exact_copied_table(self):self.check(self.raw)
    def test_raw_legacy_parser_caption_and_date(self):
        rec=a.parse_record(self.c,"mort",self.raw,self.c["sources"]["mort"]["url"],"",True)
        self.assertEqual(len(rec["rows"]),6)
    def test_whole_page(self):
        rec=self.check("개인뱅킹\n금융상품\n상품안내\n금리 및 이율\n이용안내\n"+self.raw+"\n대출조건 안내\n고객센터\n기준일자: 2000.01.01")
        self.assertEqual(rec["date"],self.date)
    def test_wrapped_title_and_vertical_cells(self):
        self.check(self.raw.replace("(주택구입자금)","\n(주택구입자금)").replace("\t","\n"))
    def test_wrong_or_missing_title(self):
        for raw in (self.raw.replace("_혼합","_변동"),self.raw.replace("KB 주택담보대출_혼합(주택구입자금)","")):
            with self.assertRaises(u.GuardError):st.extract(self.c,"mort",raw)
    def test_conflicting_dates(self):
        raw=self.raw.replace(self.dot,"2026.12.31",1)
        if self.dot=="2026.12.31":raw=self.raw.replace(self.dot,"2026.12.30",1)
        with self.assertRaises(u.GuardError):st.extract(self.c,"mort",raw)
    def test_header_count_and_wrong_code(self):
        for raw in (self.raw+"\n"+self.header,"LN20000041\n"+self.raw):
            with self.assertRaises(u.GuardError):st.extract(self.c,"mort",raw)
    def test_invalid_or_missing_numeric(self):
        for raw in (self.raw.replace("4.97","9.97"),self.raw.replace("신규COFIX6개월","신규COFIX9개월"),self.raw.replace("3.89","389")):
            with self.assertRaises(u.GuardError):st.extract(self.c,"mort",raw)
    def test_all_other_products(self):
        old=u.read_script()[2]
        for sid in u.SOURCE_IDS:
            if sid=="mort":continue
            raw=sample(self.c,sid,old,u.now())
            # fixture may use one decimal: mimic bank's two decimal presentation
            lines=raw.splitlines()
            for i in range(2,len(lines)):
                xs=lines[i].split("\t")
                lines[i]="\t".join([xs[0],*[f"{u.numeric(x):.2f}" for x in xs[1:]]])
            text,date=st.extract(self.c,sid,"금융상품\n금리 및 이율\n"+"\n".join(lines)+"\n대출 안내")
            rec=a.parse_record(self.c,sid,text,self.c["sources"][sid]["url"],"",True)
            self.assertEqual(len(rec["rows"]),len(u.SOURCE_KEYS[sid]))
    def test_human_confirmation_still_needed(self):
        text,_=st.extract(self.c,"mort",self.raw)
        with self.assertRaises(u.GuardError):a.parse_record(self.c,"mort",text,self.c["sources"]["mort"]["url"],"",False)
    @unittest.skipIf(Image is None,"Pillow not installed")
    def test_real_geometry_recreated_merged_header_and_55px_gap(self):
        im=Image.new("RGB",(1894,1037),"white");d=ImageDraw.Draw(im)
        xs=[1314,1451,1534,1616,1698,1781,1863]
        for ys in ([347,382,417,452,487,523,558,593,628],[683,718,753]):
            for y in ys:d.line((xs[0],y,xs[-1],y),fill="#e6e6e6")
            for x in xs:d.line((x,ys[1] if x==xs[1] else ys[0],x,ys[-1]),fill="#e6e6e6")
        found=grid.locate(im)
        self.assertEqual([len(x.ys) for x in found],[9,3])

if __name__=="__main__":unittest.main()
