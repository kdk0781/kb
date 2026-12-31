import csv,copy,json,shutil,subprocess,tempfile,unittest,sys
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import hybrid as h, update as u, publish as p

def sample(c,sid,old,stamp,vertical=False,reverse=False):
    lines=["기준일자: "+stamp.date().isoformat()]
    headers=list(u.HEADERS)
    if reverse:headers[-2:]=headers[-2:][::-1]
    sep="\n" if vertical else "\t"
    lines.append(sep.join(headers))
    for key,aliases in c["sources"][sid]["rows"].items():
        b=Decimal(str(old["base"][u.BASE[key]]))+Decimal(".05")
        a0=old["add"][c["sources"][sid]["group"]][key]
        a=Decimal(str(a0 if a0 is not None else 2.70))
        d=Decimal(".90")
        nums=[b,a,d,b+a-d,b+a]
        if reverse:nums[-2:]=nums[-2:][::-1]
        lines.append(sep.join([aliases[0],*[str(n)+"%" for n in nums]]))
    return "\n".join(lines)
class TestHybrid(unittest.TestCase):
    def setUp(self):
        self.c=u.config();self.old=u.read_script()[2];self.stamp=u.now()
    def row(self,sid="mort",**kw):
        s=self.c["sources"][sid]
        return h.parse_text(self.c,sid,sample(self.c,sid,self.old,self.stamp,**kw),s["url"],self.stamp.date().isoformat(),True,self.stamp)
    def test_25_rows(self):
        self.assertEqual(sum(len(self.row(sid)) for sid in u.SOURCE_IDS),25)
    def test_vertical_and_reverse(self):
        self.assertEqual(self.row(vertical=True,reverse=True),self.row())
    def test_missing_and_wrong_url(self):
        text=sample(self.c,"mort",self.old,self.stamp)
        for t,url,ok in [(text.splitlines()[0],self.c["sources"]["mort"]["url"],True),(text,self.c["sources"]["office"]["url"],True),(text,self.c["sources"]["mort"]["url"],False),(text+"\n"+text,self.c["sources"]["mort"]["url"],True)]:
            with self.assertRaises(u.GuardError):h.parse_text(self.c,"mort",t,url,self.stamp.date().isoformat(),ok,self.stamp)
    def test_header_wrong_order(self):
        text=sample(self.c,"mort",self.old,self.stamp).replace("기준금리\t가산금리","가산금리\t기준금리")
        with self.assertRaises(u.GuardError):h.parse_text(self.c,"mort",text,self.c["sources"]["mort"]["url"],self.stamp.date().isoformat(),True,self.stamp)
    def test_date_mismatch(self):
        text=sample(self.c,"mort",self.old,self.stamp).replace(self.stamp.date().isoformat(),"2000-01-01")
        with self.assertRaises(u.GuardError):h.parse_text(self.c,"mort",text,self.c["sources"]["mort"]["url"],self.stamp.date().isoformat(),True,self.stamp)
    def test_formula(self):
        text=sample(self.c,"office",self.old,self.stamp).replace("0.90%","0.00%",1)
        with self.assertRaises(u.GuardError):h.parse_text(self.c,"office",text,self.c["sources"]["office"]["url"],self.stamp.date().isoformat(),True,self.stamp)
    def test_csv_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"in.csv";h.make_csv({sid:self.row(sid) for sid in u.SOURCE_IDS},path)
            report=h.preflight(path)
            self.assertEqual((report["manual_validated_fields"],report["official_online_validated_fields"]),(29,0))
    def git_e2e(self,fail_push=False):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"kb"; remote=Path(temp)/"origin.git"
            shutil.copytree(u.ROOT,root,ignore=shutil.ignore_patterns(".git","__pycache__","last_check.json","inputs"))
            def git(*args,cwd=root):
                return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.STDOUT).strip()
            git("init","--bare",str(remote),cwd=Path(temp));git("init","-b","main")
            git("config","user.name","Test");git("config","user.email","test@example.invalid")
            git("add",".");git("commit","-m","baseline");git("remote","add","origin",str(remote));git("push","origin","main")
            path=root/"kb-rate"/"inputs"/"test.csv";h.make_csv({sid:self.row(sid) for sid in u.SOURCE_IDS},path)
            with patch.object(u,"ROOT",root),patch.object(u,"SITE",root/"interest"),patch.object(u,"CONFIG",root/"kb-rate"/"rate_sources.json"),patch.object(p,"JOURNAL",root/"kb-rate"/"inputs"/"pending.json"),patch.object(p,"ORIGIN_URLS",{str(remote)}):
                plan=p.prepare(path)
                original=path.read_bytes()
                path.write_bytes(original+b"\n")
                with self.assertRaisesRegex(u.GuardError,"입력 변경"):p.publish(path,plan)
                path.write_bytes(original)
                dirty=root/"unrelated.txt";dirty.write_text("test")
                with self.assertRaisesRegex(u.GuardError,"변경 파일"):p.publish(path,plan)
                dirty.unlink()
                if fail_push:
                    orig=p.git
                    def bad(*args):
                        if args[0]=="push":raise u.GuardError("synthetic push failure")
                        return orig(*args)
                    with patch.object(p,"git",side_effect=bad):
                        with self.assertRaisesRegex(u.GuardError,"synthetic"):p.publish(path,plan)
                    self.assertTrue(p.JOURNAL.exists())
                    result=p.retry()
                else:result=p.publish(path,plan)
                self.assertEqual(result["state"],"pushed")
                self.assertEqual(git("rev-parse","HEAD"),git("--git-dir",str(remote),"rev-parse","refs/heads/main"))
                self.assertLessEqual(set(git("diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines()),set(p.FILES))
                status=json.loads((root/"interest"/"rate_status.json").read_text())
                self.assertEqual(status["manual_validated_fields"],29);self.assertEqual(status["validated_fields"],0)
                self.assertFalse(p.JOURNAL.exists())
    def test_git_publish(self):self.git_e2e()
    def test_git_retry(self):self.git_e2e(True)
if __name__=="__main__":unittest.main()
