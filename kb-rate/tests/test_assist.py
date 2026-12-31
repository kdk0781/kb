"""SMART ASSIST fixtures, UI handler mocks, and a real local Git publication."""
import copy,json,shutil,subprocess,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assist as a, hybrid as h, update as u, publish as p
from test_hybrid import sample
from test_mort_titles import COPIED

class AssistTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.stamp=u.now();self.old=u.read_script()[2];self.date=self.stamp.date().isoformat()
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.draft=a.Draft(self.c,self.folder/"draft.json")
    def text(self,sid):
        return sample(self.c,sid,self.old,self.stamp)
    def record(self,sid="mort",text=None,manual="",url=None,confirmed=True,first=False):
        return a.parse_record(self.c,sid,self.text(sid) if text is None else text,url or self.c["sources"][sid]["url"],manual,confirmed,first,self.stamp)
    def all(self):
        for sid in u.SOURCE_IDS:self.draft.add(sid,self.record(sid))
    def test_explicit_date_formats(self):
        for v in ("기준일자: 2027.1.1.","금리 기준일 2027년 1월 1일","(2027-01-01 기준)","공시일자: 20270101","2027/01/01 현재"):
            self.assertEqual(a.explicit_date(v),"2027-01-01")
        self.assertIsNone(a.explicit_date("등록번호 20270101 / 2027-01-01"))
        for v in ("기준일자: 2027.02.30","공시일 2027-01-01\n기준일 2027-01-02"):
            with self.assertRaises(u.GuardError):a.explicit_date(v)
    def test_classifier(self):
        self.assertEqual(a.classify(self.c["sources"]["mort"]["url"])[0],"url")
        self.assertEqual(a.classify(self.text("mort"))[0],"table")
        self.assertEqual(a.classify("기준일: 20270101"),("date","2027-01-01"))
        for text in ("내 개인 정보", "https://example.com/", "20270101", "x"*100001):
            self.assertEqual(a.classify(text),("ignore",None))
    def test_date_required_no_guess(self):
        text=self.text("office").split("\n",1)[1]
        with self.assertRaisesRegex(u.GuardError,"공시일 누락"):self.record("office",text)
        r=self.record("office",text,self.stamp.strftime("%Y%m%d"))
        self.assertEqual(r["date_source"],"user_confirmed")
        self.assertEqual(r["date"],self.date)
    def test_date_mismatch_and_future(self):
        for date in ("20000101","20990101"):
            with self.assertRaises(u.GuardError):self.record("office",manual=date)
        other=(self.stamp-u.timedelta(days=1)).date().isoformat()
        with self.assertRaisesRegex(u.GuardError,"불일치"):self.record("office",manual=other)
    def test_url_and_confirm(self):
        with self.assertRaises(u.GuardError):self.record("mort",url=self.c["sources"]["office"]["url"])
        with self.assertRaises(u.GuardError):self.record("mort",confirmed=False)
        wrong=self.c["sources"]["mort"]["url"].replace("C103557","C103507")
        with self.assertRaises(u.GuardError):self.record("mort",url=wrong)
    def test_foreign_code_heading(self):
        for prefix in ("LN20001162\n","KB일반부동산담보대출\n"):
            with self.assertRaises(u.GuardError):self.record("mort",prefix+self.text("mort"))
    def test_user_mortgage_example(self):
        text="공시일: "+self.date+"\n"+COPIED
        with self.assertRaises(u.GuardError):self.record("mort",text)
        r=self.record("mort",text,first=True)
        self.assertEqual(len(r["rows"]),6)
        self.assertEqual({x["row"]:x["spread_rate"] for x in r["rows"]}["m5"],"2.17")
        title="KB 주택담보대출_변동(주택구입자금)\n기준일자: "+self.date+"\n"+COPIED
        self.assertEqual(len(self.record("mort",title)["rows"]),6)
    def test_progress_and_resume(self):
        self.draft.add("mort",self.record())
        self.assertEqual(self.draft.progress(),(1,6));self.assertEqual(self.draft.next(),"hf_fixed")
        saved=self.draft.path.read_text();self.assertNotIn("기준일자",saved)
        d=a.Draft(self.c,self.draft.path);d.load();self.assertEqual(d.records,self.draft.records)
        d.remove("mort");self.assertEqual(d.progress(),(0,0))
    def test_bad_draft_no_overwrite(self):
        self.draft.add("mort",self.record())
        raw=self.draft.path.read_bytes();bad=self.record("office")
        bad["rows"][0]["lowest_rate"]="0.01"
        with self.assertRaises(u.GuardError):self.draft.add("office",bad)
        self.assertEqual(self.draft.path.read_bytes(),raw)
    def test_cross_base_conflict(self):
        self.draft.add("mort",self.record())
        r=self.record("office")
        for row in r["rows"]:
            for k in ("basis_rate","lowest_rate","highest_rate"):
                row[k]=str(Decimal(row[k])+Decimal(".01"))
        with self.assertRaisesRegex(u.GuardError,"공통 기준금리"):self.draft.add("office",r)
        self.assertEqual(self.draft.progress(),(1,6))
    def test_date_conflict(self):
        self.draft.add("mort",self.record())
        yesterday=(self.stamp-u.timedelta(days=1)).date().isoformat()
        r=self.record("office",self.text("office").replace(self.date,yesterday))
        with self.assertRaisesRegex(u.GuardError,"공시일 불일치"):self.draft.add("office",r)
    def test_29_comparison_partial(self):
        self.draft.add("mort",self.record())
        comp=a.comparison(self.c,self.draft.records)
        self.assertEqual(len(comp),29);self.assertTrue(any(r["state"]=="대기" for r in comp))
        self.assertEqual(len({r["key"] for r in comp}),29)
        with self.assertRaises(u.GuardError):self.draft.csv(self.folder/"partial.csv")
    def test_complete_preflight(self):
        self.all();self.assertEqual(self.draft.progress(),(8,25));self.assertIsNone(self.draft.next())
        path,result=a.preview(self.draft,self.folder/"preview.csv",self.folder/"report.json")
        self.assertEqual(result["manual_validated_fields"],29)
        self.assertEqual(result["official_online_validated_fields"],0)
        self.assertEqual(len(result["comparison"]),29);self.assertTrue(path.exists())
    def test_blocked_report(self):
        self.draft.add("mort",self.record())
        file=self.folder/"blocked.json"
        with self.assertRaises(u.GuardError):a.preview(self.draft,self.folder/"preview.csv",file)
        report=json.loads(file.read_text())
        self.assertEqual((report["state"],report["source_count"],report["manual_validated_fields"]),("blocked",1,0))
    def test_config_draft_mismatch(self):
        self.draft.add("mort",self.record())
        c=copy.deepcopy(self.c);c["max_age_days"]=6
        with self.assertRaises(u.GuardError):a.Draft(c,self.draft.path).load()
    def test_clipboard_handler_mock(self):
        # Test the actual GUI's state handler without requiring an active desktop.
        try:from assist_gui import AssistApp
        except ImportError:self.skipTest("Tkinter unavailable")
        class Var:
            def __init__(self):self.v=""
            def set(self,v):self.v=v
            def get(self,*args):return self.v
            def delete(self,*args):self.v=""
            def insert(self,*args):self.v=args[-1]
            def edit_modified(self,*args):return False
        app=AssistApp.__new__(AssistApp);app.c=self.c;app.active="office"
        for field in ("url","date","text","date_hint","status","confirm","first"):setattr(app,field,Var())
        app.consume(self.c["sources"]["office"]["url"])
        app.consume(self.text("office"))
        self.assertEqual(app.date.get(),self.date);self.assertEqual(app.text.get(),self.text("office"))
        app.consume("unrelated personal text")
        self.assertEqual(app.text.get(),self.text("office"))
        app.consume(self.c["sources"]["mort"]["url"])
        self.assertEqual(app.url.get(),"");self.assertEqual(app.text.get(),"")
        app.consume(self.c["sources"]["office"]["url"])
        app.consume("기준일자: "+self.date)
        app.consume(self.text("office").split("\n",1)[1])
        self.assertEqual(app.date.get(),self.date)
    def test_git_publication(self):
        root=self.folder/"kb";remote=self.folder/"remote.git"
        shutil.copytree(u.ROOT,root,ignore=shutil.ignore_patterns(".git","__pycache__","last_check.json","inputs"))
        def git(*args,cwd=root):
            return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.STDOUT).strip()
        git("init","--bare",str(remote),cwd=self.folder);git("init","-b","main")
        git("config","user.name","Test");git("config","user.email","test@example.invalid")
        git("add",".");git("commit","-m","baseline");git("remote","add","origin",str(remote));git("push","origin","main")
        inputs=root/"kb-rate"/"inputs"
        with patch.object(u,"ROOT",root),patch.object(u,"SITE",root/"interest"),patch.object(u,"CONFIG",root/"kb-rate"/"rate_sources.json"),patch.object(p,"JOURNAL",inputs/"pending.json"),patch.object(p,"ORIGIN_URLS",{str(remote)}):
            d=a.Draft(self.c,inputs/"draft.json")
            for sid in u.SOURCE_IDS:d.add(sid,self.record(sid))
            path,result=a.preview(d,inputs/"preview.csv",inputs/"report.json")
            plan=p.prepare(path)
            original=path.read_bytes();path.write_bytes(original+b"\n")
            with self.assertRaises(u.GuardError):p.publish(path,plan)
            path.write_bytes(original)
            realgit=p.git
            def fail(*args):
                if args[0]=="push":raise u.GuardError("test push failure")
                return realgit(*args)
            with patch.object(p,"git",side_effect=fail):
                with self.assertRaisesRegex(u.GuardError,"test push failure"):p.publish(path,plan)
            self.assertTrue(p.JOURNAL.exists())
            self.assertEqual(p.retry()["state"],"pushed")
            self.assertEqual(git("rev-parse","HEAD"),git("--git-dir",str(remote),"rev-parse","main"))
            self.assertLessEqual(set(git("diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines()),set(p.FILES))
            status=json.loads((u.SITE/"rate_status.json").read_text())
            self.assertEqual((status["manual_validated_fields"],status["validated_fields"]),(29,0))
            after=u.read_script()[2]
            self.assertEqual(after["stress"],self.old["stress"])
            for k in u.MANUAL_BASE:self.assertEqual(after["base"][k],self.old["base"][k])
            self.assertEqual(p.publish(path,p.prepare(path))["state"],"unchanged")

if __name__=="__main__":unittest.main()
