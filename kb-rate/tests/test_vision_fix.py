"""v1.6.1 regression fixtures, including user's previously pasted official table."""
import sys, unittest
from pathlib import Path
from unittest.mock import Mock,patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import vision as v, update as u, assist as a
from assist_gui import AssistApp

class VisionFixTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config()
        self.date=u.now().date().isoformat()
        self.header="기준금리 가산금리 우대금리 최저금리 최고금리"
        self.variable=[
            "금융채5년 3.89 2.17 1.40 4.66 6.06",
            "신규COFIX6개월 3.74 2.63 1.40 4.97 6.37",
            "신규COFIX12개월 3.74 2.81 1.40 5.15 6.55",
            "신잔액COFIX6개월 3.02 3.25 1.40 4.87 6.27",
            "신잔액COFIX12개월 3.02 3.21 1.40 4.83 6.23"]
        self.mixed="금융채5년 3.89 2.17 1.40 4.66 6.06"
    def lines(self,*xs):return [(x,95) for x in xs]
    def two(self,lines,**kw):return v.agreement(self.c,"mort",[lines,lines],**kw)
    def test_first_checkbox_full_mapping(self):
        lines=self.lines("공시일: "+self.date,self.header,*self.variable,"KB 주택담보대출_혼합(주택구입자금)",self.header,self.mixed)
        result=self.two(lines,first_variable=True)
        self.assertEqual(set(result["rows"]),u.SOURCE_KEYS["mort"])
        rec=a.parse_record(self.c,"mort",v.canonical(self.c,"mort",result),self.c["sources"]["mort"]["url"],"",True)
        self.assertEqual(len(rec["rows"]),6)
    def test_no_title_unconfirmed_keeps_only_known_cofix(self):
        result=self.two(self.lines(self.header,*self.variable))
        self.assertEqual(set(result["rows"]),u.COFIX_KEYS)
        self.assertNotIn("m5v",result["rows"])
    def test_scoped_two_captures(self):
        variable=self.two(self.lines(self.header,*self.variable),scope="m5v")
        mixed=self.two(self.lines(self.header,self.mixed),scope="m5")
        result=v.combine(self.c,"mort",variable,mixed)
        self.assertEqual(set(result["rows"]),u.SOURCE_KEYS["mort"])
    def test_scope_conflicting_title(self):
        lines=self.lines("KB주택담보대출_혼합",self.header,self.mixed)
        with self.assertRaisesRegex(u.GuardError,"제목 불일치"):self.two(lines,scope="m5v")
    def test_scope_two_headers_rejected(self):
        lines=self.lines(self.header,*self.variable,self.header,self.mixed)
        with self.assertRaisesRegex(u.GuardError,"여러 헤더"):self.two(lines,scope="m5v")
    def test_scope_cofix_conflicts_mixed(self):
        with self.assertRaisesRegex(u.GuardError,"제목 불일치"):self.two(self.lines(self.header,*self.variable),scope="m5")
    def test_first_checkbox_conflicting_mixed(self):
        with self.assertRaisesRegex(u.GuardError,"상충"):self.two(self.lines("KB주택담보대출_혼합",self.header,self.mixed),first_variable=True)
    def test_role_does_not_carry_to_next_header(self):
        lines=self.lines("KB주택담보대출_변동",self.header,*self.variable,self.header,self.mixed)
        result=self.two(lines)
        self.assertEqual(set(result["rows"]),{"m5v"}|u.COFIX_KEYS)
    def test_partial_bad_numeric_keeps_others(self):
        wrong=self.variable[1].replace("4.97","9.97")
        result=self.two(self.lines(self.header,self.variable[0],wrong,*self.variable[2:]),first_variable=True)
        self.assertEqual(set(result["rows"]),{"m5v","n12","s6","s12"})
    def test_header_wrap_and_units(self):
        lines=self.lines("구분 기준 금리 (%) 가산 금리 (%)","우대 금리 (%) 최저 금리 (%) 최고 금리 (%)",self.mixed)
        result=self.two(lines,scope="m5")
        self.assertEqual(result["rows"]["m5"][0],"3.89")
    def test_split_visible_decimal_not_guess(self):
        row=self.mixed.replace("3.89","3 . 89").replace("2.17","2.17 %")
        self.assertEqual(self.two(self.lines(self.header,row),scope="m5")["rows"]["m5"][:2],("3.89","2.17"))
        with self.assertRaises(u.GuardError):self.two(self.lines(self.header,self.mixed.replace("3.89","389")),scope="m5")
    def test_title_variants(self):
        self.assertEqual(v.mortgage_role("주택 담보 대출 - 혼합형 (주택구입자금)"),"m5")
        self.assertEqual(v.mortgage_role("KB 주택담보대출(주기형)"),"m5v")
        self.assertIsNone(v.mortgage_role("기타 대출 취급 조건 혼합"))
    def test_focused_retry(self):
        image=SimpleNamespace(width=100,height=100,size=(100,100),crop=Mock(return_value=Mock()))
        lines=self.lines(self.header,self.mixed)
        with patch.object(v,"scan",side_effect=[[],[],[],lines,lines]) as scan:
            result=v.recognize(self.c,"mort",image,"engine",scope="m5")
            self.assertEqual(set(result["rows"]),{"m5"});self.assertEqual(scan.call_count,5)
            self.assertEqual(image.crop.call_count,2)
    def test_diagnostics_filter(self):
        lines=self.lines("금리표 기준금리","https://bank.test 금리","계좌번호 금리","unrelated")
        self.assertEqual(v.diagnostic_lines(lines),["95 | 금리표 기준금리"])
    def test_gui_restores_only_when_worker_result_arrives(self):
        app=AssistApp.__new__(AssistApp)
        app.root=Mock();app.status=Mock();app.c=self.c;app.vision_jobs=Mock()
        app.vision_poll=Mock();app.vision_restore=Mock()
        class ImmediateThread:
            def __init__(self,target,daemon):self.target=target
            def start(self):self.target()
        with patch("assist_gui.v.capture_browser",return_value=Mock()),patch("assist_gui.v.recognize",return_value={"rows":{},"date":None}),patch("assist_gui.threading.Thread",ImmediateThread):
            app.vision_grab("mort","engine","m5",False,None)
        app.vision_restore.assert_not_called()
        app.root.deiconify.assert_not_called()
        app.vision_jobs.put.assert_called_once()
        app.root.after.assert_called_once_with(100,app.vision_poll)
    def test_gui_retry_when_browser_not_front(self):
        app=AssistApp.__new__(AssistApp);app.root=Mock();app.status=Mock();app.vision_restore=Mock()
        with patch("assist_gui.v.capture_browser",side_effect=u.GuardError("브라우저가 화면 앞에 있어야 합니다.")):
            app.vision_grab("mort","engine")
        app.root.after.assert_called_once();app.vision_restore.assert_not_called()
    def test_gui_failure_restores(self):
        app=AssistApp.__new__(AssistApp);app.root=Mock();app.status=Mock();app.vision_restore=Mock();app.vision_jobs=Mock()
        app.vision_jobs.get_nowait.return_value=(False,"mort",None,"OCR 오류",["OCR 진단"])
        with patch("assist_gui.messagebox.showerror") as error:app.vision_poll()
        app.vision_restore.assert_called_once();error.assert_called_once()
    def test_gui_success_dispatches_to_mapping_before_restore(self):
        app=AssistApp.__new__(AssistApp);app.vision_jobs=Mock();app.vision_restore=Mock();app.vision_result=Mock()
        data={"rows":{"m5":("3.89","2.17","1.40","4.66","6.06")},"date":self.date}
        app.vision_jobs.get_nowait.return_value=(True,"mort",None,data,[])
        app.vision_poll()
        app.vision_result.assert_called_once_with("mort",data);app.vision_restore.assert_not_called()

if __name__=="__main__":unittest.main()
