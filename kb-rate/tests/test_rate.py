import copy
import csv
import urllib.error
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
from datetime import datetime
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import update as u
STAMP=datetime(2026,12,31,9,tzinfo=u.KST)

def fixture(group, source, old, bump=Decimal("0.05")):
    # Synthetic test HTML; no live/official rate assertion.
    rows=[]
    for key, aliases in source["rows"].items():
        b=Decimal(str(old["base"][u.BASE[key]]))+bump
        a0=old["add"][source["group"]][key]
        a=Decimal(str(a0 if a0 is not None else (2.25 if key=="m5v" else 2.70)))
        p=Decimal("1.10")
        rows.append(f"<tr><th>{aliases[0]}</th><td>{b}</td><td>{a}</td><td>{p}</td><td>{b+a-p}</td><td>{b+a}</td></tr>")
    return f'<h1>{source["product"]}</h1><p>테스트용 신용등급 3등급</p><p>기준일자: 2026.12.31.</p><table><tr><th colspan="2">기준금리</th><th>가산금리</th><th>우대금리</th><th>최저금리</th><th>최고금리</th></tr>{"".join(rows)}</table>'

class RateTest(unittest.TestCase):
    def setUp(self):
        self.c=u.config()
        self.script,self.match,self.old=u.read_script()
        for s in self.c["sources"].values():
            s["conditions"]=["신용등급 3등급"]
            s["approved"]=True
    def rows(self):
        return u.group_rows(self.c,{g:u.parse_product(fixture(g,s,self.old),g,s,7,STAMP)[0] for g,s in self.c["sources"].items()})
    def test_mapping_29(self):
        merged, changed=u.merge(self.old,self.rows(),Decimal(".5"))
        self.assertEqual(len(changed),4+sum(v is None for group in self.old["add"].values() for v in group.values()))
        self.assertEqual(merged["base"]["mor5"],float(Decimal(str(self.old["base"]["mor5"]))+Decimal(".05")))
        self.assertEqual(sum(len(v) for v in merged["add"].values()),25)
        self.assertEqual(merged["stress"],self.old["stress"])
        self.assertEqual(merged["base"]["primeOn"],self.old["base"]["primeOn"])
        self.assertEqual(merged["base"]["primeOff"],self.old["base"]["primeOff"])
    def test_full_block_preserves_site(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)
            names=("script.js","index.html","rate_status.json","rate_history.json")
            for name in names: (dest/name).write_bytes((u.SITE/name).read_bytes())
            previous={name:(dest/name).read_bytes() for name in names}
            with patch.object(u,"SITE",dest),patch.object(u,"REPORT",dest/"report.json"),patch.object(u,"config",return_value=self.c),patch.object(u,"now",return_value=STAMP),patch.object(u,"get",return_value="User-agent: *\nDisallow: /quics"),patch.object(sys,"argv",["update.py","update"]):
                self.assertEqual(u.main(),2)
                report=json.loads((dest/"report.json").read_text())
                self.assertEqual((report["source_count"],report["collected_fields"],report["expected_fields"]),(0,0,29))
                self.assertEqual(len(report["errors"]),8)
                self.assertEqual(previous,{name:(dest/name).read_bytes() for name in names})
    def test_source_codes(self):
        self.assertEqual(len(self.c["sources"]),8)
        self.assertEqual(sum(len(v["rows"]) for v in self.c["sources"].values()),25)
        self.assertEqual(len({v["product_code"] for v in self.c["sources"].values()}),8)
    def test_robots_block_no_page_fetch(self):
        u.ROBOTS_CACHE.clear()
        with patch.object(u,"get",return_value="User-agent: *\nDisallow: /quics") as get:
            for source in self.c["sources"].values():
                with self.assertRaisesRegex(u.GuardError,"불허"):u.fetch(source)
            self.assertEqual(get.call_count,1)
    def test_robots_unavailable_cached(self):
        u.ROBOTS_CACHE.clear()
        e=urllib.error.HTTPError("https://obank.kbstar.com/robots.txt",503,"unavailable",None,None)
        with patch.object(u,"get",side_effect=e) as get:
            for source in self.c["sources"].values():
                with self.assertRaisesRegex(u.GuardError,"503"):u.fetch(source)
            self.assertEqual(get.call_count,1)
    def test_manual_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"inputs.csv"
            u.make_template(self.c,p)
            with p.open(encoding="utf-8-sig") as f: entries=list(csv.DictReader(f))
            for row in entries:
                sid,key=row["source"],row["row"]
                parsed=u.parse_product(fixture(sid,self.c["sources"][sid],self.old),sid,self.c["sources"][sid],7,STAMP)[0][key]
                row.update(disclosure_date="2026-12-31",basis_rate=str(parsed["base"]),spread_rate=str(parsed["add"]),official_discount=str(parsed["official_discount"]),lowest_rate=str(parsed["low"]),highest_rate=str(parsed["high"]),conditions_confirmed="YES")
            with p.open("w",encoding="utf-8-sig",newline="") as f:
                w=csv.DictWriter(f,fieldnames=u.CSV_COLUMNS);w.writeheader();w.writerows(entries)
            rows,dates,details,errors=u.read_csv(self.c,STAMP,p)
            self.assertEqual(len(details),8)
            merged,_=u.merge(self.old,rows,Decimal(".5"))
            self.assertEqual(merged["base"]["primeOffice"],.9)
            self.assertTrue(all(v is not None for v in merged["add"]["office"].values()))
            # Manual update is never labelled official auto-verification.
            dest=Path(temp)/"site";dest.mkdir()
            for name in ("script.js","index.html","rate_status.json","rate_history.json"):
                (dest/name).write_bytes((u.SITE/name).read_bytes())
            # Tests must not depend on the repository's real latest disclosure date/history.
            (dest/"rate_status.json").write_text('{"state":"manual_initial","rate_revision":"manual-initial"}',encoding="utf-8")
            (dest/"rate_history.json").write_text("[]",encoding="utf-8")
            with patch.object(u,"SITE",dest),patch.object(u,"REPORT",dest/"report.json"),patch.object(u,"config",return_value=self.c),patch.object(u,"now",return_value=STAMP),patch.object(sys,"argv",["update.py","apply-csv","--input",str(p),"--confirm-manual"]):
                self.assertEqual(u.main(),0)
                status=json.loads((dest/"rate_status.json").read_text())
                self.assertEqual(status["state"],"manual_validated")
                self.assertEqual(status["validated_fields"],0)
                self.assertEqual(status["manual_validated_fields"],29)
                self.assertEqual(sum(len(v) for v in status["official_discount_observations"].values()),25)
            entries.pop()
            with p.open("w",encoding="utf-8-sig",newline="") as f:
                w=csv.DictWriter(f,fieldnames=u.CSV_COLUMNS);w.writeheader();w.writerows(entries)
            with self.assertRaises(u.GuardError):u.read_csv(self.c,STAMP,p)
    def test_split_mortgage_tables(self):
        source=self.c["sources"]["mort"]
        html=fixture("mort",source,self.old)
        # Separate the first row (mixed) from the other five.
        boundary=html.index("</tr>",html.index("</tr>")+5)+5
        header=html[html.index("<table>"):html.index("</tr>")+5]
        split=html[:boundary]+"</table>"+header+html[boundary:]
        rows,_,table_ref=u.parse_product(split,"mort",source,7,STAMP)
        self.assertEqual(len(rows),6)
        self.assertNotEqual(table_ref["m5"],table_ref["m5v"])
    def test_ambiguous_table(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old)
        with self.assertRaises(u.GuardError):u.parse_product(html+html,"mort",s,7,STAMP)
    def test_missing_row(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old).replace("신규COFIX12개월","신규COFIX9개월")
        with self.assertRaises(u.GuardError):u.parse_product(html,"mort",s,7,STAMP)
    def test_wrong_product(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old).replace(s["product"],"다른 상품")
        with self.assertRaises(u.GuardError):u.parse_product(html,"mort",s,7,STAMP)
    def test_wrong_conditions(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old).replace("신용등급 3등급","신용등급 1등급")
        with self.assertRaises(u.GuardError):u.parse_product(html,"mort",s,7,STAMP)
    def test_old_date(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old).replace("2026.12.31","2026.11.01")
        with self.assertRaises(u.GuardError):u.parse_product(html,"mort",s,7,STAMP)
    def test_formula(self):
        s=self.c["sources"]["mort"]; html=fixture("mort",s,self.old).replace(">1.10<",">0.10<")
        with self.assertRaises(u.GuardError):u.parse_product(html,"mort",s,7,STAMP)
    def test_conflict(self):
        rows=self.rows(); rows["hf"]["n6"]["base"]+=Decimal(".01")
        with self.assertRaises(u.GuardError):u.merge(self.old,rows,Decimal(".5"))
    def test_outlier(self):
        rows=self.rows(); rows["hf"]["n6"]["add"]+=Decimal("2")
        with self.assertRaises(u.GuardError):u.merge(self.old,rows,Decimal(".5"))
    def test_approval_gate(self):
        u.verify_approval(self.c)
        self.c["sources"]["hf_fixed"]["approved"]=False
        with self.assertRaises(u.GuardError):u.verify_approval(self.c)
    def test_url(self):
        with self.assertRaises(u.GuardError):u.official("https://obank.kbstar.com.evil.example/quics")
    def test_patch_only_numeric(self):
        merged,changes=u.merge(self.old,self.rows(),Decimal(".5"))
        result=u.patch_script(self.script,self.match,merged)
        for key in u.MANUAL_BASE|u.MANUAL_STRESS:
            self.assertEqual(self.script.split(key+":",1)[1].split(",",1)[0], result.split(key+":",1)[1].split(",",1)[0])
        self.assertEqual(result[:self.match.start(1)],self.script[:self.match.start(1)])
    def test_integration_update_and_repair(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)
            for name in ("script.js","index.html","rate_status.json","rate_history.json"):
                (dest/name).write_bytes((u.SITE/name).read_bytes())
            (dest/"rate_status.json").write_text('{"state":"manual_initial","rate_revision":"manual-initial"}',encoding="utf-8")
            (dest/"rate_history.json").write_text("[]",encoding="utf-8")
            def fake_get(source): return fixture(next(g for g,s in self.c["sources"].items() if s is source),source,self.old)
            with patch.object(u,"SITE",dest),patch.object(u,"REPORT",dest/"report.json"),patch.object(u,"config",return_value=self.c),patch.object(u,"now",return_value=STAMP),patch.object(u,"collect",side_effect=lambda c,t: original_collect(c,t,fake_get)),patch.object(sys,"argv",["update.py","update"]):
                self.assertEqual(u.main(),0)
                status=json.loads((dest/"rate_status.json").read_text())
                self.assertEqual(status["validated_fields"],29)
                self.assertEqual(len(json.loads((dest/"rate_history.json").read_text())),1)
                snap=(dest/"script.js").read_bytes()
                self.assertEqual(u.main(),0)
                self.assertEqual((dest/"script.js").read_bytes(),snap)
                self.c["sources"]["hug_variable"]["approved"]=False
                self.assertEqual(u.main(),2)
                self.assertEqual((dest/"script.js").read_bytes(),snap)
original_collect=u.collect

if __name__=="__main__": unittest.main()
