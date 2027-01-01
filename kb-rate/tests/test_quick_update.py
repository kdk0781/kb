import copy, os, subprocess, sys, tempfile, unittest, types
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assist as a, update as u, quick_update as q, quick_nav as nav
from test_hybrid import sample

class QuickTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name);self.c=u.config();self.stamp=u.now();self.old=u.read_script()[2]
    def record(self,sid):
        return a.parse_record(self.c,sid,sample(self.c,sid,self.old,self.stamp),self.c["sources"][sid]["url"],"",True,stamp=self.stamp)
    def test_live_lock_and_release(self):
        path=self.folder/"lock"
        with q.SessionLock(path):
            with self.assertRaises(u.GuardError):q.SessionLock(path).acquire()
        with q.SessionLock(path):self.assertTrue(path.exists())
    def test_process_crash_recovery(self):
        path=self.folder/"lock"
        code="import sys,os;sys.path.insert(0,sys.argv[1]);from quick_update import SessionLock;lock=SessionLock(sys.argv[2]);lock.acquire();os._exit(9)"
        proc=subprocess.run([sys.executable,"-c",code,str(Path(q.__file__).parent),str(path)])
        self.assertEqual(proc.returncode,9)
        with q.SessionLock(path):pass
    def test_legacy_bridge(self):
        path=self.folder/"legacy"
        bridge=q.LegacyBridge(path);bridge.acquire()
        self.assertTrue((path/bridge.MARK).exists())
        recovered=q.LegacyBridge(path);recovered.acquire();self.assertTrue(recovered.recovered)
        recovered.close();self.assertFalse(path.exists())
        path.mkdir()
        with self.assertRaises(u.GuardError):q.LegacyBridge(path).acquire()
        recovered=q.LegacyBridge(path);recovered.acquire(allow_empty=True);recovered.close()
    def test_unknown_lock_preserved(self):
        path=self.folder/"legacy";path.mkdir();(path/"unknown").write_text("keep")
        with self.assertRaises(u.GuardError):q.LegacyBridge(path).acquire(allow_empty=True)
        self.assertTrue((path/"unknown").exists())
    def test_review_preserves_old_and_tracks_new(self):
        d=a.Draft(self.c,self.folder/"draft.json")
        for sid in u.SOURCE_IDS:d.add(sid,self.record(sid))
        old=copy.deepcopy(d.records);backup=self.folder/"previous.json"
        q.begin_review(d,backup)
        self.assertEqual(d.progress(),(0,0))
        for sid in u.SOURCE_IDS:
            rec=q.previous_record(self.c,sid,backup)
            self.assertEqual(rec,old[sid])
            renewed=q.confirm_unchanged(self.c,sid,rec,True)
            self.assertEqual(renewed["rows"],rec["rows"])
            self.assertEqual(renewed["date"],rec["date"])
            d.add(sid,renewed)
        self.assertEqual(d.progress(),(8,25))
        _,report=a.preview(d,self.folder/"preview.csv",self.folder/"check.json")
        self.assertEqual(report["manual_validated_fields"],29)
        self.assertEqual(report["official_online_validated_fields"],0)
    def test_declined_or_stale_reuse_rejected(self):
        rec=self.record("office")
        with self.assertRaises(u.GuardError):q.confirm_unchanged(self.c,"office",rec,False)
        with self.assertRaises(u.GuardError):q.confirm_unchanged(self.c,"office",rec,True,self.stamp+u.timedelta(days=8))
        with self.assertRaises(u.GuardError):q.confirm_unchanged(self.c,"mort",rec,True)
    def test_change_detection(self):
        rec=self.record("mort")
        # Hybrid fixtures intentionally add .05 to bases and populate missing rate slots.
        baseline=copy.deepcopy(self.old)
        for r in rec["rows"]:
            baseline["base"][u.BASE[r["row"]]]=u.numeric(r["basis_rate"])
            baseline["add"]["mort"][r["row"]]=u.numeric(r["spread_rate"])
        self.assertEqual(q.row_changes(self.c,"mort",rec,baseline),[])
        rec["rows"][0]["spread_rate"]=str(u.numeric(rec["rows"][0]["spread_rate"])+u.Decimal(".10"))
        changes=q.row_changes(self.c,"mort",rec,baseline)
        self.assertEqual(len(changes),1);self.assertIn("+0.10",changes[0])
    def test_all_8_urls_and_wrong_code(self):
        with patch.object(u,"robots_check") as check:
            for sid in u.SOURCE_IDS:nav.check_navigation(self.c,sid,self.c["sources"][sid]["url"])
            self.assertEqual(check.call_count,8)
            with self.assertRaises(u.GuardError):nav.check_navigation(self.c,"mort",self.c["sources"]["office"]["url"])
            with self.assertRaises(u.GuardError):nav.check_navigation(self.c,"mort","https://evil.invalid/")
    def test_robots_block_no_browser(self):
        import threading
        notify=Mock()
        start=Mock();fake=types.ModuleType("playwright.sync_api");fake.sync_playwright=start
        with patch.object(u,"robots_check",side_effect=u.GuardError("robots.txt 확인 실패")),patch.dict(sys.modules,{"playwright":types.ModuleType("playwright"),"playwright.sync_api":fake}):
            nav.navigate(self.c,"mort",threading.Event(),notify)
            start.assert_not_called()
        self.assertEqual(notify.call_args.args[0],False)
    def fake_page(self,count=1,body="공개 페이지",selected="true"):
        p=Mock();p.url=self.c["sources"]["office"]["url"];p.locator.return_value.inner_text.return_value=body
        loc=p.get_by_text.return_value;loc.count.return_value=count
        loc.nth.side_effect=lambda i: Mock(**{"is_visible.return_value":True,"evaluate.side_effect":[True,selected]})
        return p
    def test_tab_click(self):
        p=self.fake_page()
        self.assertEqual(nav.click_tab(p),p.url)
    def test_tab_ambiguous_block_or_inactive(self):
        for p in (self.fake_page(2),self.fake_page(body="Access denied"),self.fake_page(selected="false")):
            with self.assertRaises(u.GuardError):nav.click_tab(p)
    def test_preexisting_backup_not_overwritten_by_partial(self):
        d=a.Draft(self.c,self.folder/"draft.json");backup=self.folder/"previous.json"
        for sid in u.SOURCE_IDS:d.add(sid,self.record(sid))
        q.begin_review(d,backup);raw=backup.read_bytes()
        d.add("mort",self.record("mort"));q.begin_review(d,backup)
        self.assertEqual(raw,backup.read_bytes())

if __name__=="__main__":unittest.main()
