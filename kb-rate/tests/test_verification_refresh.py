import json,shutil,subprocess,sys,tempfile,unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assist as a,update as u,publish as p,cleanup_legacy as cl
from test_hybrid import sample

class Refresh(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"kb"
        shutil.copytree(u.ROOT,self.root,ignore=shutil.ignore_patterns(".git","__pycache__","inputs","last_check.json"))
        self.c=u.config();self.old=u.read_script()[2];self.stamp=u.now().replace(second=15,microsecond=0)
        self.inputs=self.root/"kb-rate"/"inputs"
        self.csv=self.inputs/"sample.csv"
        d=a.Draft(self.c,self.inputs/"draft.json")
        # Use fixture data, not the user's live rates.
        for sid in u.SOURCE_IDS:
            rec=a.parse_record(self.c,sid,sample(self.c,sid,self.old,self.stamp),self.c["sources"][sid]["url"],"",True,stamp=self.stamp)
            d.records[sid]=rec
        hrows={sid:rec["rows"] for sid,rec in d.records.items()}
        import hybrid
        hybrid.make_csv(hrows,self.csv)
    def run_direct(self,stamp,refresh=True):
        argv=["update.py","apply-csv","--input",str(self.csv),"--confirm-manual"]
        if refresh:argv.append("--refresh-verified-time")
        with patch.object(u,"ROOT",self.root),patch.object(u,"SITE",self.root/"interest"),patch.object(u,"CONFIG",self.root/"kb-rate"/"rate_sources.json"),patch.object(u,"REPORT",self.inputs/"last_check.json"),patch.object(u,"now",return_value=stamp),patch.object(sys,"argv",argv):
            return u.main()
    def site_bytes(self):
        return {n:(self.root/n).read_bytes() for n in p.FILES}
    def test_refresh_only_and_same_minute(self):
        self.assertEqual(self.run_direct(self.stamp),0)
        original=self.site_bytes()
        next_stamp=self.stamp+timedelta(minutes=2)
        self.assertEqual(self.run_direct(next_stamp),0)
        updated=self.site_bytes()
        self.assertEqual({n for n in original if original[n]!=updated[n]},{"interest/rate_status.json"})
        before=json.loads(original["interest/rate_status.json"]);after=json.loads(updated["interest/rate_status.json"])
        self.assertEqual(after["checked_at"],next_stamp.isoformat(timespec="seconds"));before.pop("checked_at");after.pop("checked_at");self.assertEqual(before,after)
        self.assertEqual(self.run_direct(next_stamp+timedelta(seconds=20)),0)
        self.assertEqual(self.site_bytes(),updated)
    def test_clock_reverse_and_legacy_noop(self):
        self.run_direct(self.stamp);before=self.site_bytes()
        self.assertEqual(self.run_direct(self.stamp-timedelta(minutes=1)),0);self.assertEqual(before,self.site_bytes())
        self.assertEqual(self.run_direct(self.stamp+timedelta(minutes=2),False),0);self.assertEqual(before,self.site_bytes())
    def test_failed_input_does_not_refresh(self):
        self.run_direct(self.stamp);before=self.site_bytes()
        self.csv.write_text("bad csv")
        self.assertEqual(self.run_direct(self.stamp+timedelta(minutes=2)),2);self.assertEqual(before,self.site_bytes())
    def test_git_status_only(self):
        self.run_direct(self.stamp-timedelta(minutes=2));original=self.site_bytes()
        remote=Path(self.tmp.name)/"remote.git"
        def git(*args,cwd=self.root):return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.STDOUT).strip()
        git("init","--bare",str(remote),cwd=remote.parent);git("init","-b","main")
        git("config","user.name","Test");git("config","user.email","test@example.invalid")
        git("add",".");git("commit","-m","baseline");git("remote","add","origin",str(remote));git("push","origin","main")
        with patch.object(u,"ROOT",self.root),patch.object(u,"SITE",self.root/"interest"),patch.object(u,"CONFIG",self.root/"kb-rate"/"rate_sources.json"),patch.object(p,"JOURNAL",self.inputs/"pending.json"),patch.object(p,"ORIGIN_URLS",{str(remote)}):
            # Run actual subprocess with current time, and confirm remote only changed status.
            result=p.publish(self.csv,p.prepare(self.csv,refresh_status=True))
            self.assertTrue(result["status_only"])
            self.assertEqual(git("rev-parse","HEAD"),git("--git-dir",str(remote),"rev-parse","main"))
            self.assertEqual(git("diff-tree","--no-commit-id","--name-only","-r","HEAD"),"interest/rate_status.json")
            self.assertEqual({k for k,v in original.items() if self.site_bytes()[k]!=v},{"interest/rate_status.json"})
    def test_cleanup_guard(self):
        remote=Path(self.tmp.name)/"remote.git"
        def git(*args):return subprocess.check_output(["git",*args],cwd=self.root,text=True,stderr=subprocess.STDOUT).strip()
        # Fixture for the exact deletion allowlist; never use production files.
        targets=dict.fromkeys(cl.LEGACY,"fixture")
        for n in targets:
            f=self.root/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_text("legacy fixture")
            targets[n]=cl.digest(f)
        git("init","-b","main");git("config","user.name","Test");git("config","user.email","test@example.invalid")
        git("add",".");git("commit","-m","baseline");git("remote","add","origin",str(remote))
        with patch.object(u,"ROOT",self.root),patch.object(p,"JOURNAL",self.inputs/"pending.json"),patch.object(p,"ORIGIN_URLS",{str(remote)}),patch.object(cl,"LEGACY",targets):
            names=cl.candidates();self.assertEqual(len(names),5)
            changed=self.root/names[0];changed.write_text("user changed")
            with self.assertRaises(u.GuardError):cl.remove(names)
            self.assertEqual(git("diff","--cached","--name-only"),"")
            changed.write_text("legacy fixture")
            cl.remove(names)
            self.assertEqual(set(git("diff","--cached","--name-only").splitlines()),set(names))
            self.assertTrue((self.root/"interest/script.js").exists())
            self.assertTrue((self.root/"kb-rate/assist.py").exists())
            self.assertEqual(cl.candidates(),[])
if __name__=="__main__":unittest.main()
