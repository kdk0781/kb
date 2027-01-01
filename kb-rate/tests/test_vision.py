"""OCR parser fixtures, agreement, safe recovery and existing end-to-end validation."""
import copy, io, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assist as a, update as u, vision as v
from test_hybrid import sample

class VisionTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.old=u.read_script()[2];self.stamp=u.now()
    def fixture(self,sid):
        lines=sample(self.c,sid,self.old,self.stamp).splitlines()
        out=[(x.replace("\t"," "),95.0) for x in lines[:2]]
        for line in lines[2:]:
            parts=line.split("\t")
            out.append((" ".join([parts[0],*[f"{u.numeric(x):.2f}%" for x in parts[1:]]]),95.0))
        return out
    def parsed(self,sid):
        return v.agreement(self.c,sid,[self.fixture(sid)]*2)
    def test_8_products_29_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);draft=a.Draft(self.c,root/"draft.json")
            for sid in u.SOURCE_IDS:
                part=self.parsed(sid)
                self.assertEqual(set(part["rows"]),u.SOURCE_KEYS[sid])
                text=v.canonical(self.c,sid,part)
                rec=a.parse_record(self.c,sid,text,self.c["sources"][sid]["url"],"",True,stamp=self.stamp)
                draft.add(sid,rec)
            path,report=a.preview(draft,root/"preview.csv",root/"report.json")
            self.assertEqual(draft.progress(),(8,25))
            self.assertEqual(report["manual_validated_fields"],29)
            self.assertEqual(report["official_online_validated_fields"],0)
            self.assertEqual(report["version"],"1.6.4")
    def test_date_extraction_and_disagreement(self):
        lines=self.fixture("office");self.assertEqual(self.parsed("office")["date"],self.stamp.date().isoformat())
        newer=(self.stamp-u.timedelta(days=1)).date().isoformat()
        other=[(lines[0][0].replace(self.stamp.date().isoformat(),newer),95)]+lines[1:]
        with self.assertRaisesRegex(u.GuardError,"공시일 상충"):v.agreement(self.c,"office",[lines,other])
    def test_date_one_pass_requires_manual(self):
        lines=self.fixture("office")
        result=v.agreement(self.c,"office",[lines,lines[1:]])
        self.assertIsNone(result["date"])
    def test_partial_merge_and_conflict(self):
        lines=self.fixture("office")
        part=v.agreement(self.c,"office",[lines[:4]]*2)
        other=v.agreement(self.c,"office",[lines[:2]+lines[4:]]*2)
        saved=copy.deepcopy(part)
        merged=v.combine(self.c,"office",part,other)
        self.assertEqual(set(merged["rows"]),u.SOURCE_KEYS["office"])
        self.assertEqual(part,saved)
        changed=copy.deepcopy(part);key=next(iter(changed["rows"]));changed["rows"][key]=("8.00",)*5
        with self.assertRaises(u.GuardError):v.combine(self.c,"office",part,changed)
        self.assertEqual(part,saved)
    def test_retry_recovers_from_bad_pass(self):
        lines=self.fixture("hf_fixed")
        self.assertEqual(v.agreement(self.c,"hf_fixed",[[],lines,lines]),self.parsed("hf_fixed"))
    def test_one_pass_not_enough(self):
        with self.assertRaises(u.GuardError):v.agreement(self.c,"hf_fixed",[[],self.fixture("hf_fixed")])
    def test_disagree_even_when_both_arithmetic_valid(self):
        lines=self.fixture("hf_fixed"); label,*numbers=lines[-1][0].split()
        numbers=[u.numeric(x) for x in numbers]
        for i in (0,3,4):numbers[i]+=u.Decimal(".10")
        other=lines[:-1]+[(label+" "+" ".join(f"{x:.2f}" for x in numbers),99)]
        with self.assertRaisesRegex(u.GuardError,"숫자 상충"):v.agreement(self.c,"hf_fixed",[lines,other,lines])
    def test_no_guessed_decimal(self):
        lines=self.fixture("hf_fixed");line,conf=lines[-1];fields=line.split();fields[-5]=fields[-5].replace(".","")
        with self.assertRaises(u.GuardError):v.parse_lines(self.c,"hf_fixed",lines[:-1]+[(" ".join(fields),conf)])
    def test_arithmetic_guard(self):
        lines=self.fixture("hf_fixed");line,conf=lines[-1];fields=line.split();fields[-1]="9.99"
        with self.assertRaisesRegex(u.GuardError,"산식"):v.parse_lines(self.c,"hf_fixed",lines[:-1]+[(" ".join(fields),conf)])
    def test_low_confidence_guard(self):
        lines=self.fixture("office");lines[-1]=(lines[-1][0],25)
        with self.assertRaises(u.GuardError):v.parse_lines(self.c,"office",lines)
    def test_header_order_and_prefix(self):
        order=v.header_order("구분 기준 금리 가산 금리 최대우대금리 최고금리 최저금리")
        self.assertEqual(order,(*u.HEADERS[:3],"최고금리","최저금리"))
        self.assertIsNone(v.header_order("가산금리 기준금리 우대금리 최저금리 최고금리"))
    def test_swapped_min_max(self):
        lines=self.fixture("office");lines[1]=("기준금리 가산금리 우대금리 최고금리 최저금리",95)
        for i in range(2,len(lines)):
            f=lines[i][0].split();f[-1],f[-2]=f[-2],f[-1];lines[i]=(" ".join(f),95)
        self.assertEqual(v.parse_lines(self.c,"office",lines),self.parsed("office"))
    def test_mortgage_role_required_and_explicit(self):
        lines=self.fixture("mort")
        # Same label in two official tables, differentiated by titles.
        first=next(x for x in lines if "혼합형" in x[0])
        f=first[0].split();f[0]="금융채5년"
        with self.assertRaisesRegex(u.GuardError,"제목"):v.parse_lines(self.c,"mort",lines[:2]+[(" ".join(f),95)])
        subset=[lines[0],("KB 주택담보대출_혼합(주택구입자금)",95),lines[1],(" ".join(f),95)]
        self.assertEqual(set(v.parse_lines(self.c,"mort",subset)["rows"]),{"m5"})
    def test_tsv_geometry_across_blocks(self):
        header="level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        data=["5\t1\t1\t1\t1\t1\t180\t20\t20\t10\t89\t3.82","5\t1\t2\t1\t1\t1\t10\t21\t70\t10\t95\t금융채2년","5\t1\t3\t1\t1\t1\t12\t60\t60\t10\t70\t공시일"]
        self.assertEqual(v.words_to_lines(header+"\n".join(data)),[("금융채2년 3.82",89),("공시일",70)])
    def test_wrong_product_url_guard(self):
        part=self.parsed("office")
        with self.assertRaises(u.GuardError):a.parse_record(self.c,"office",v.canonical(self.c,"office",part),self.c["sources"]["mort"]["url"],"",True)
    def test_no_capture_non_windows(self):
        with patch.object(v.sys,"platform","linux"):
            with self.assertRaises(u.GuardError):v.capture_browser()
    def test_reject_wrong_product_keys(self):
        part=self.parsed("office");part["rows"]["m2"]=("1.00",)*5
        with self.assertRaises(u.GuardError):v.combine(self.c,"office",None,part)
    def test_visible_foreign_product_code_rejected(self):
        lines=[("LN20000041",98)]+self.fixture("office")
        with self.assertRaisesRegex(u.GuardError,"상품 코드"):v.parse_lines(self.c,"office",lines)
    def test_retry_pipeline(self):
        from types import SimpleNamespace
        lines=self.fixture("office")
        image=SimpleNamespace(width=100,height=100)
        with patch.object(v,"scan",side_effect=[u.GuardError("timeout"),lines,lines]) as scan:
            result=v.recognize(self.c,"office",image,"fake-engine")
            self.assertEqual(result,self.parsed("office"));self.assertEqual(scan.call_count,3)
    def test_reject_date_without_human_confirmation(self):
        part=self.parsed("office")
        with self.assertRaises(u.GuardError):a.parse_record(self.c,"office",v.canonical(self.c,"office",part),self.c["sources"]["office"]["url"],"",False)

if __name__=="__main__":unittest.main()
