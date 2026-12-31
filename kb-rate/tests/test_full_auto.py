"""Offline DOM fixtures and real local Git push (never touches KB or GitHub)."""
import copy,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import full_auto as f, update as u, publish as p

def snap(c,sid,old,stamp):
    src=c["sources"][sid]
    date=stamp.date().isoformat()
    header=[["기준금리",2,1],*[[v,1,1] for v in u.HEADERS[1:]]]
    tables=[]
    batches=[list(src["rows"])]
    if sid=="mort": batches=[["m5v","n6","n12","s6","s12"],["m5"]]
    for keys in batches:
        title="테스트 조건 신용등급 3등급 대출금액 2억원"
        if sid=="mort":
            title+="\nKB 주택담보대출_"+("혼합" if keys==["m5"] else "변동")+"(주택구입자금)"
        rows=[copy.deepcopy(header)]
        for key in keys:
            label="금융채5년" if key in ("m5","m5v") else src["rows"][key][0]
            b=Decimal(str(old["base"][u.BASE[key]]))+Decimal(".03")
            a0=old["add"][src["group"]][key]
            a=Decimal(str(a0 if a0 is not None else 2.70))
            d=Decimal(".90")
            rows.append([[str(v),1,1] for v in [label,b,a,d,b+a-d,b+a]])
        tables.append({"context":title,"rows":rows})
    return {"url":src["url"],"tab_clicked":True,"product_text":src["product"],
            "panel_text":"기준일자: "+date,"panel_context":"기준일자: "+date+"\n테스트 조건 신용등급 3등급 대출금액 2억원","tables":tables}

class AutoTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.old=u.read_script()[2];self.stamp=u.now()
    def snap(self,sid="mort"):
        return snap(self.c,sid,self.old,self.stamp)
    def parse(self,doc=None,sid="mort"):
        return f.read_dom(self.c,sid,doc or self.snap(sid),self.stamp)
    def products(self):
        return {sid:self.parse(sid=sid) for sid in u.SOURCE_IDS}
    def test_mapping(self):
        products=self.products()
        self.assertEqual(sum(len(x["rows"]) for x in products.values()),25)
        merged,changes=u.merge(self.old,u.group_rows(self.c,{sid:x["rows"] for sid,x in products.items()}),Decimal(".5"))
        self.assertEqual(sum(len(x) for x in merged["add"].values()),25)
        self.assertEqual(merged["stress"],self.old["stress"])
        for k in u.MANUAL_BASE:self.assertEqual(merged["base"][k],self.old["base"][k])
    def test_mort_two_titles_and_different_rates(self):
        doc=self.snap(); row=doc["tables"][0]["rows"][1]
        for i in (2,4,5):row[i][0]=str(Decimal(row[i][0])+Decimal(".01"))
        rows=self.parse(doc)["rows"]
        self.assertEqual(rows["m5v"]["add"],Decimal(row[2][0]))
        doc["tables"][0]["context"]="테스트 조건"
        with self.assertRaisesRegex(u.GuardError,"제목 미확인"):self.parse(doc)
    def test_duplicate(self):
        doc=self.snap();doc["tables"].append(copy.deepcopy(doc["tables"][1]))
        with self.assertRaisesRegex(u.GuardError,"중복"):self.parse(doc)
    def test_wrong_url_title_or_tab(self):
        for k,v in [("url",self.c["sources"]["office"]["url"]),("product_text","다른 상품"),("tab_clicked",False)]:
            doc=self.snap();doc[k]=v
            with self.assertRaises(u.GuardError):self.parse(doc)
    def test_missing_row(self):
        doc=self.snap();doc["tables"][0]["rows"].pop()
        with self.assertRaisesRegex(u.GuardError,"필수 행"):self.parse(doc)
    def test_formula(self):
        doc=self.snap();doc["tables"][0]["rows"][1][4][0]="1.00"
        with self.assertRaisesRegex(u.GuardError,"산술"):self.parse(doc)
    def test_date_required_and_not_guessed(self):
        for d in ("2027-01-01","기준일자: 2001.01.01","기준일자: 2099.01.01","기준일자: 2027.02.30"):
            doc=self.snap();doc["panel_text"]=d
            with self.assertRaises(u.GuardError):self.parse(doc)
    def test_date_suffix(self):
        doc=self.snap();doc["panel_text"]=self.stamp.date().isoformat()+" 기준"
        self.assertEqual(self.parse(doc)["date"],self.stamp.date().isoformat())
    def test_shared_base_guard(self):
        products=self.products();products["hf_fixed"]["rows"]["m2"]["base"]+=Decimal(".01")
        report,merged=f.candidate(self.c,products,{},self.stamp)
        self.assertEqual(report["state"],"blocked");self.assertIsNone(merged)
    def test_missing_source_guard(self):
        products=self.products();products.pop("office")
        report,merged=f.candidate(self.c,products,{"office":"failure"},self.stamp)
        self.assertEqual(report["validated_fields"],0);self.assertIsNone(merged)
    def test_profile_changes_when_conditions_change(self):
        doc=self.snap();sig=self.parse(doc)["signature"]
        doc["tables"][0]["context"]=doc["tables"][0]["context"].replace("2억원","3억원")
        self.assertNotEqual(self.parse(doc)["signature"],sig)
        doc=self.snap();doc["panel_context"]="기준일자: 2026-12-30\n테스트 조건 신용등급 3등급 대출금액 2억원"
        self.assertEqual(self.parse(doc)["signature"],sig)
    def test_robots_block_all_no_browser(self):
        with patch.object(u,"get",return_value="User-agent: *\nDisallow: /quics"),patch.object(f.Collector,"start") as launch:
            rows,errors=f.collect(self.c,self.stamp)
        self.assertEqual(len(errors),8);self.assertFalse(rows);launch.assert_not_called()
    def test_collect_allowed_fixture(self):
        with patch.object(u,"get",return_value="User-agent: *\nDisallow:"):
            rows,errors=f.collect(self.c,self.stamp,fetch=lambda c,sid:self.snap(sid))
        self.assertFalse(errors);self.assertEqual(len(rows),8)
    def test_git_e2e(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"kb";remote=Path(td)/"remote.git"
            shutil.copytree(u.ROOT,root,ignore=shutil.ignore_patterns(".git","__pycache__","last_check.json","inputs"))
            (root/"interest"/"rate_status.json").write_text('{"state":"manual_initial"}')
            (root/"interest"/"rate_history.json").write_text("[]")
            def git(*args,cwd=root):
                return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.STDOUT).strip()
            git("init","--bare",str(remote),cwd=Path(td));git("init","-b","main");git("config","user.name","Test");git("config","user.email","test@example.invalid")
            git("add",".");git("commit","-m","baseline");git("remote","add","origin",str(remote));git("push","origin","main")
            inputs=root/"kb-rate"/"inputs";inputs.mkdir()
            with patch.object(u,"ROOT",root),patch.object(u,"SITE",root/"interest"),patch.object(u,"CONFIG",root/"kb-rate"/"rate_sources.json"),patch.object(p,"JOURNAL",inputs/"pending.json"),patch.object(p,"ORIGIN_URLS",{str(remote)}),patch.object(f,"PROFILE",inputs/"profile.json"):
                products=self.products()
                report,merged=f.candidate(self.c,products,{},self.stamp)
                self.assertEqual(report["state"],"candidate")
                original={n:(root/n).read_bytes() for n in p.FILES}
                with self.assertRaises(u.GuardError):f.apply(self.c,report,merged)
                self.assertEqual(original,{n:(root/n).read_bytes() for n in p.FILES})
                u.atomic(f.PROFILE,u.dump({"version":"1.3","config_signature":report["config_signature"],"profile":report["profile"]}))
                self.assertTrue(f.approved(report));report.update(state="verified",validated_fields=29)
                head=p.git("rev-parse","HEAD")
                original_git=p.git
                def fail(*args):
                    if args[0]=="push":raise u.GuardError("test push failure")
                    return original_git(*args)
                with patch.object(p,"git",side_effect=fail):
                    with self.assertRaisesRegex(u.GuardError,"test push failure"):f.publish(self.c,report,merged,head)
                self.assertTrue(p.JOURNAL.exists())
                self.assertEqual(p.retry()["state"],"pushed")
                self.assertEqual(git("rev-parse","HEAD"),git("--git-dir",str(remote),"rev-parse","main"))
                self.assertLessEqual(set(git("diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines()),set(p.FILES))
                status=json.loads((u.SITE/"rate_status.json").read_text())
                self.assertEqual((status["source_mode"],status["validated_fields"],status["manual_validated_fields"]),("pc_browser",29,0))
                self.assertEqual(u.read_script()[2]["stress"],self.old["stress"])
                for k in u.MANUAL_BASE:self.assertEqual(u.read_script()[2]["base"][k],self.old["base"][k])
                next_report,values=f.candidate(self.c,products,{},self.stamp)
                next_report.update(state="verified",validated_fields=29)
                self.assertEqual(f.publish(self.c,next_report,values,p.git("rev-parse","HEAD"))["state"],"unchanged")

if __name__=="__main__":unittest.main()
