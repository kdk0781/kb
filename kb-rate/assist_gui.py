"""Windows Tk SMART ASSIST app. Clipboard capture is opt-in and scoped to one product."""
import ctypes
import hashlib
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
import assist as a
import hybrid as h
import publish as p
import update as u
import quick_update as q
import quick_nav as nav
import vision as v
import smart_text as st

def seq():
    if sys.platform=="win32":
        ctypes.windll.user32.GetClipboardSequenceNumber.restype=ctypes.c_uint
        value=ctypes.windll.user32.GetClipboardSequenceNumber()
        return value or None
    return None

class AssistApp:
    def __init__(self,root):
        self.root=root;self.c=u.config();self.draft=a.Draft(self.c)
        self.active=None;self.armed=False;self.last_sequence=None;self.last_hash=None
        self.vision_part=None;self.vision_sid=None;self.vision_diagnostics=[]
        self.vision_jobs=queue.Queue()
        self.nav_stop=None;self.nav_events=queue.Queue();self.nav_token=0;self.nav_thread=None
        self.busy=False;self.jobs=queue.Queue();self.action_buttons=[];self.loading=False;self.latest_preview=None
        root.title("KB SMART RATE  v1.6.3 SMART TEXT");root.geometry("1190x850");root.minsize(900,670)
        style=ttk.Style(root)
        style.configure("Title.TLabel",font=("Malgun Gothic",17,"bold"),foreground="#173b54")
        style.configure("Sub.TLabel",font=("Malgun Gothic",10,"bold"))
        style.configure("Treeview",rowheight=29)
        frame=ttk.Frame(root,padding=15);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="KB SMART RATE  |  SMART TEXT",style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame,text="공식 페이지 열기 → 공개 페이지 Ctrl+A → Ctrl+C / OCR → 확인·등록 → 전체 검증 → GitHub 업로드",
                  wraplength=1100).pack(anchor="w",pady=(4,7))
        self.progress=tk.StringVar();ttk.Label(frame,textvariable=self.progress,style="Sub.TLabel").pack(anchor="w")
        self.bar=ttk.Progressbar(frame,maximum=8);self.bar.pack(fill="x",pady=(4,9))
        body=ttk.Panedwindow(frame,orient="horizontal");body.pack(fill="both",expand=True)
        left=ttk.Frame(body,padding=(0,0,10,0));right=ttk.Frame(body,padding=(8,0,0,0))
        body.add(left,weight=1);body.add(right,weight=3)
        ttk.Label(left,text="공식 상품 8개",style="Sub.TLabel").pack(anchor="w")
        self.list=ttk.Treeview(left,columns=("name","state","rows"),show="headings",height=9,selectmode="browse")
        for key,title,w in [("name","상품",135),("state","상태",75),("rows","행",40)]:
            self.list.heading(key,text=title);self.list.column(key,width=w,anchor="w" if key=="name" else "center",stretch=(key=="name"))
        self.list.pack(fill="x",pady=5)
        for sid in u.SOURCE_IDS:self.list.insert("","end",iid=sid,values=(h.LABELS[sid],"대기","0/"+str(len(u.SOURCE_KEYS[sid]))))
        self.list.bind("<<TreeviewSelect>>",self.selection)
        self.auto_tab=tk.BooleanVar(value=True)
        ttk.Checkbutton(left,text="자동 금리 탭 이동 (허용 시)",variable=self.auto_tab).pack(anchor="w",pady=3)
        self.button(left,"다음 미등록 상품 열기",self.next_open).pack(fill="x",pady=3)
        self.button(left,"일반 브라우저로 열기",lambda:self.open_product(manual=True)).pack(fill="x",pady=3)
        self.button(left,"새 검증 시작 (이전 자료 보관)",self.begin_review).pack(fill="x",pady=3)
        self.button(left,"이전 금리와 동일 확인 후 다음",self.reuse).pack(fill="x",pady=3)
        self.button(left,"선택 상품 공식 페이지 열기",self.open_product).pack(fill="x",pady=3)
        self.button(left,"선택 상품 등록 취소",self.remove).pack(fill="x",pady=3)
        self.button(left,"새 작업 시작 (모두 초기화)",self.reset).pack(fill="x",pady=3)
        self.summary=tk.StringVar(value="등록한 자료만 PC에 임시 저장합니다.")
        ttk.Label(left,textvariable=self.summary,wraplength=265).pack(fill="x",pady=10)
        self.title=tk.StringVar();ttk.Label(right,textvariable=self.title,style="Sub.TLabel").pack(anchor="w")
        self.capture=tk.StringVar(value="클립보드 감시 꺼짐");ttk.Label(right,textvariable=self.capture,foreground="#246b60",wraplength=720).pack(anchor="w",pady=5)
        row=ttk.Frame(right);row.pack(fill="x")
        self.button(row,"텍스트 감지 시작",self.arm).pack(side="left")
        self.button(row,"감지 중지",self.disarm).pack(side="left",padx=5)
        self.button(row,"금리표 화면 자동 인식",self.vision_capture).pack(side="left",padx=5)
        self.button(row,"OCR 누적 초기화",self.vision_reset).pack(side="left")
        self.button(row,"OCR 진단 보기",self.vision_show_diagnostics).pack(side="left",padx=5)
        modebar=ttk.Frame(right);modebar.pack(fill="x",pady=(5,0))
        ttk.Label(modebar,text="주택담보 OCR 유형:").pack(side="left")
        self.vision_mode=tk.StringVar(value="자동 (두 표 동시 인식)")
        self.vision_mode_box=ttk.Combobox(modebar,textvariable=self.vision_mode,width=29,state="readonly",
            values=("자동 (두 표 동시 인식)","변동형 표만 (직접 확인)","혼합형 표만 (직접 확인)"))
        self.vision_mode_box.pack(side="left",padx=5)
        ttk.Label(modebar,text="단일 표만 보이게 캡처").pack(side="left")
        ttk.Label(right,text="① 실제 공식 페이지 주소 (주소창 Ctrl+L → Ctrl+C)").pack(anchor="w",pady=(8,0))
        self.url_var=tk.StringVar();self.url=ttk.Entry(right,textvariable=self.url_var);self.url.pack(fill="x")
        ttk.Label(right,text="② 공시일 (표와 함께 복사하면 자동 추출, 없으면 YYYYMMDD 직접 입력)").pack(anchor="w",pady=(8,0))
        datebar=ttk.Frame(right);datebar.pack(fill="x")
        self.date_var=tk.StringVar();self.date=ttk.Entry(datebar,width=18,textvariable=self.date_var);self.date.pack(side="left")
        self.date_hint=tk.StringVar(value="미확인");ttk.Label(datebar,textvariable=self.date_hint).pack(side="left",padx=6)
        ttk.Label(right,text="③ 공개 금리 및 이율 탭에서 Ctrl+A → Ctrl+C (드래그 불필요)").pack(anchor="w",pady=(8,0))
        holder=ttk.Frame(right);holder.pack(fill="both",expand=True)
        self.text=tk.Text(holder,height=8,wrap="word",font=("Malgun Gothic",10),undo=False)
        sc=ttk.Scrollbar(holder,command=self.text.yview);self.text.configure(yscrollcommand=sc.set);self.text.pack(side="left",fill="both",expand=True);sc.pack(side="right",fill="y")
        self.confirm=tk.BooleanVar();self.first=tk.BooleanVar()
        self.confirm_button=ttk.Checkbutton(right,text="실제 공식 주소·상품/보증기관·고정/변동형·공시일·대출조건이 모두 일치합니다.",variable=self.confirm)
        self.confirm_button.pack(anchor="w",pady=(6,3))
        self.first_button=ttk.Checkbutton(right,text="주택담보 첫 표 제목 누락 시: 첫 표가 변동형임을 공식 페이지에서 직접 확인했습니다.",variable=self.first)
        self.first_button.pack(anchor="w")
        row=ttk.Frame(right);row.pack(fill="x",pady=(6,0))
        self.button(row,"상품 매핑 확인",self.check_one).pack(side="left")
        self.button(row,"이 상품 등록",self.accept).pack(side="left",padx=6)
        self.button(row,"등록 후 다음 페이지",lambda:self.accept(True)).pack(side="left")
        toolbar=ttk.Frame(frame);toolbar.pack(fill="x",pady=(12,4))
        self.button(toolbar,"29개 금리 변경 비교",self.compare).pack(side="left")
        self.button(toolbar,"8개 전체 검증 / CSV",self.validate).pack(side="left",padx=5)
        self.button(toolbar,"검증 후 GitHub 자동 업로드",self.upload).pack(side="left",padx=5)
        self.button(toolbar,"미완료 Push 재시도",lambda:self.job(p.retry,self.done)).pack(side="left",padx=5)
        self.status=tk.StringVar(value="첫 번째 상품을 선택해 주세요.")
        ttk.Label(frame,textvariable=self.status,wraplength=1100).pack(anchor="w",pady=(3,0))
        # Any hand edit invalidates the confirmation. No raw clipboard is written to disk.
        for var in (self.url_var,self.date_var):var.trace_add("write",lambda *_:self.edited())
        self.text.bind("<<Modified>>",self.text_edited)
        try:self.draft.load()
        except Exception as e:
            messagebox.showwarning("이전 작업 복구 불가",str(e)+"\n기존 작업은 덮어쓰지 않습니다. 새 작업 시작으로 초기화 후 계속하세요.")
            self.restore_failed=True
        else:self.restore_failed=False
        self.refresh();self.select(self.draft.next() or u.SOURCE_IDS[0])
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(350,self.poll_clip)
        root.after(150,self.poll_nav)
    def button(self,parent,label,cmd):
        b=ttk.Button(parent,text=label,command=cmd);self.action_buttons.append(b);return b
    def edited(self,event=None):
        if not self.loading:
            self.confirm.set(False);self.first.set(False)
    def text_edited(self,event=None):
        if self.text.edit_modified():
            self.edited();self.text.edit_modified(False)
    def refresh(self):
        products,rows=self.draft.progress()
        dates={r["date"] for r in self.draft.records.values()}
        self.progress.set(f"상품 등록 {products}/8 ({products*100//8}%)   |   금리표 행 {rows}/25   |   전체 검증은 8개 등록 후 실행")
        self.bar["value"]=products
        for sid in u.SOURCE_IDS:
            d=self.draft.records.get(sid)
            self.list.item(sid,values=(h.LABELS[sid],("변경" if q.row_changes(self.c,sid,d) else "동일") if d else "대기",f"{len(d['rows']) if d else 0}/{len(u.SOURCE_KEYS[sid])}"))
        self.summary.set("작업 공시일: "+(", ".join(sorted(dates)) if dates else "미등록")+"\n\n원본 클립보드 내용은 저장하지 않습니다. 등록한 금리 행만 로컬에 저장합니다.")
    def select(self,sid):
        if self.busy:return
        self.list.selection_set(sid);self.list.focus(sid);self.set_active(sid)
    def selection(self,event=None):
        ids=self.list.selection()
        if self.busy:
            if self.active and ids!=(self.active,):self.list.selection_set(self.active)
            return
        if ids and ids[0]!=self.active:self.set_active(ids[0])
    def set_active(self,sid):
        if self.active==sid:return
        self.stop_nav();self.disarm();self.active=sid
        self.vision_part=None;self.vision_sid=None;self.vision_diagnostics=[]
        self.vision_mode.set("자동 (두 표 동시 인식)")
        self.vision_mode_box.configure(state="readonly" if sid=="mort" else "disabled")
        self.loading=True
        self.title.set(f"{h.LABELS[sid]}  |  {u.SOURCE_CODES[sid]}  |  {len(u.SOURCE_KEYS[sid])}행")
        for widget in (self.url,self.date):widget.delete(0,"end")
        self.text.delete("1.0","end");self.text.edit_modified(False)
        self.date_hint.set("미확인");self.confirm.set(False);self.first.set(False)
        self.first_button.state(["!disabled"] if sid=="mort" else ["disabled"])
        self.loading=False
        old=self.draft.records.get(sid)
        self.status.set(f"{h.LABELS[sid]}: 기존 등록 {old['date']} (다시 등록 가능)" if old else f"{h.LABELS[sid]}: 공식 페이지를 열고 복사하세요.")
    def clipboard(self):
        try:return self.root.clipboard_get()
        except tk.TclError:return None
    def arm(self):
        if self.busy or not self.active:return
        self.last_sequence=seq()
        self.last_hash=None
        if self.last_sequence is None:
            current=self.clipboard()
            if current is not None:self.last_hash=hashlib.sha256(current.encode("utf-8","surrogatepass")).digest()
        self.armed=True;self.capture.set(f"감지 중 ● {h.LABELS[self.active]} — 주소/공시일/금리표만 인식")
        self.status.set("주소창 Ctrl+L/Ctrl+C 후 본문 클릭 → Ctrl+A/Ctrl+C. 금리표만 자동 추출합니다.")
    def disarm(self):
        self.armed=False;self.capture.set("클립보드 감시 꺼짐")
    def stop_nav(self):
        if self.nav_stop:self.nav_stop.set()
        self.nav_token+=1
    def manual_browser(self,sid):
        try:
            if not webbrowser.open(self.c["sources"][sid]["url"],new=2):
                self.status.set("브라우저 열기 실패 — 직접 공식 URL을 여세요");self.disarm()
        except Exception:self.disarm();self.status.set("브라우저 실행 실패")
    def open_product(self,manual=False):
        if not self.active:return
        self.stop_nav()
        sid=self.active;self.active=None;self.set_active(sid);self.arm()
        if manual or not self.auto_tab.get():
            self.manual_browser(sid);return
        token=self.nav_token;stop=threading.Event();self.nav_stop=stop
        self.status.set("공식 자동 탐색 허용 여부 확인 중… 실패 시 일반 브라우저로 전환합니다.")
        self.start_nav(token,sid,stop,0)
    def start_nav(self,token,sid,stop,attempt):
        if token!=self.nav_token or stop.is_set():return
        if self.nav_thread and self.nav_thread.is_alive():
            if attempt<40:
                self.root.after(150,lambda:self.start_nav(token,sid,stop,attempt+1))
            else:
                self.manual_browser(sid)
                self.status.set("이전 자동 브라우저 종료 대기 초과 — 일반 브라우저 이용")
            return
        self.nav_thread=threading.Thread(target=nav.navigate,args=(self.c,sid,stop,lambda ok,msg,url:self.nav_events.put((token,sid,ok,msg,url))),daemon=True)
        self.nav_thread.start()
    def poll_nav(self):
        try:
            while True:
                token,sid,ok,msg,url=self.nav_events.get_nowait()
                if token!=self.nav_token or sid!=self.active or self.busy:continue
                if ok:
                    # Only fill the verified actual URL; never mark product or date confirmed.
                    if not self.url.get() and not self.text.get("1.0","end-1c"):
                        self.url.insert(0,url)
                    self.status.set(msg)
                else:
                    self.auto_tab.set(False)
                    self.manual_browser(sid)
                    self.status.set(msg+" 자동 탭 이동은 이번 실행에서 꺼졌습니다. Ctrl+F로 금리 및 이율을 찾으세요.")
        except queue.Empty:pass
        finally:self.root.after(150,self.poll_nav)
    def begin_review(self):
        self.disarm()
        if self.restore_failed:
            messagebox.showwarning("복구","저장 자료를 읽을 수 없습니다. 기존 새 작업 시작 버튼을 사용하세요.");return
        if not messagebox.askyesno("새 검증","등록 자료를 보관한 뒤 새 검증을 시작합니다. 사이트와 이력은 수정하지 않습니다. 계속할까요?"):return
        try:
            q.begin_review(self.draft);self.refresh();self.active=None;self.select(u.SOURCE_IDS[0]);self.open_product()
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def reuse(self):
        self.disarm()
        try:
            if self.restore_failed:raise u.GuardError("새 작업 시작 필요")
            sid=self.active
            a.check_url(self.c,sid,self.url.get())
            rec=q.previous_record(self.c,sid)
            if not rec:raise u.GuardError("보관된 이전 상품 자료 없음 — 금리표 복사 후 등록하세요.")
            lines=[f"{a.KEY_LABELS[r['row']]}: {r['basis_rate']} / {r['spread_rate']} / {r['official_discount']} / {r['lowest_rate']} / {r['highest_rate']}" for r in rec["rows"]]
            question=f"{h.LABELS[sid]} · 공시일 {rec['date']}\n기준 / 가산 / 우대 / 최저 / 최고\n\n"+"\n".join(lines)+"\n\n공식 페이지를 직접 열어 상품, 조건, 공시일, 모든 숫자가 완전히 동일한 것을 확인했습니까? 하나라도 다르면 아니오를 누르고 새 금리표를 복사하세요."
            if not messagebox.askyesno("공식 금리 동일 확인",question):return
            renewed=q.confirm_unchanged(self.c,sid,rec,True);renewed["capture_method"]="previous_reconfirmed"
            self.draft.add(sid,renewed)
            self.refresh();self.next_open()
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def next_open(self):
        sid=self.draft.next()
        if sid is None:self.status.set("8개 모두 등록했습니다. 전체 검증을 진행하세요.");return
        self.select(sid);self.open_product()
    def poll_clip(self):
        try:
            if self.armed and not self.busy:
                current_seq=seq()
                if current_seq is None or current_seq!=self.last_sequence:
                    text=self.clipboard()
                    if text is not None:
                        # Windows clipboard can change while reading; retry next poll.
                        end_seq=seq()
                        if current_seq is None or current_seq==end_seq:
                            digest=hashlib.sha256(text.encode("utf-8","surrogatepass")).digest()
                            fresh=current_seq is not None or digest!=self.last_hash
                            self.last_hash=digest;self.last_sequence=end_seq
                            if fresh:self.consume(text)
        except Exception as e:
            self.status.set(str(e) if isinstance(e,u.GuardError) else "클립보드 읽기 실패 — 다시 복사하세요")
        finally:self.root.after(350,self.poll_clip)
    def consume(self,text):
        kind,value=a.classify(text)
        if kind=="ignore":return
        self.vision_part=None;self.vision_sid=None;self.vision_diagnostics=[]
        self.confirm.set(False);self.first.set(False)
        if kind=="url":
            # Rejecting wrong address also clears pending table and date, avoiding stale pairing.
            self.url.delete(0,"end");self.date.delete(0,"end");self.text.delete("1.0","end")
            self.text.edit_modified(False);self.date_hint.set("미확인")
            try: a.check_url(self.c,self.active,value)
            except Exception: self.status.set("선택 상품과 다른 URL — 올바른 공식 주소를 다시 복사하세요");return
            self.url.insert(0,value);self.status.set("공식 주소 인식 완료. 금리 및 이율 탭 본문 클릭 → Ctrl+A → Ctrl+C.")
        elif kind=="date":
            value=a.check_date(value,self.c,u.now())
            self.date.delete(0,"end");self.date.insert(0,value);self.date_hint.set("복사 공시일 (직접 대조)")
            self.status.set("공시일 인식 완료. 금리표와 같은 날짜인지 확인하세요.")
        elif kind=="table":
            extracted=False
            try:
                value,table_date=st.extract(self.c,self.active,value)
                extracted=True
            except u.GuardError as e:
                if not st.selected_snippet(value):
                    self.text.delete("1.0","end");self.text.edit_modified(False)
                    self.date.delete(0,"end");self.date_hint.set("미확인")
                    self.status.set("전체 페이지 금리표 추출 실패 — "+str(e)+" / 해당 금리표만 복사해 주세요.")
                    return
            previous_text=self.text.get("1.0","end-1c")
            prior_date=self.date.get().strip() if not previous_text else ""
            self.text.delete("1.0","end");self.text.insert("1.0",value);self.text.edit_modified(False)
            self.date.delete(0,"end")
            self.date_hint.set("표 공시일 없음 — 직접 입력 / 별도 복사")
            if prior_date:
                self.date.insert(0,prior_date);self.date_hint.set("별도 입력/복사한 날짜")
            date=a.explicit_date(value)
            if date:
                date=a.check_date(date,self.c,u.now())
                if prior_date and a.check_date(prior_date,self.c,u.now())!=date:
                    raise u.GuardError("표 공시일과 이전 입력 날짜 불일치 — 실제 날짜를 확인하세요")
                self.date.delete(0,"end");self.date.insert(0,date);self.date_hint.set("표 안에서 자동 추출")
            self.status.set(("SMART TEXT: 금리표만 자동 추출 완료. " if extracted else "금리표 복사 인식 완료. ")+"주소·공시일·상품 조건과 숫자를 확인 후 등록하세요.")
    def vision_reset(self):
        self.vision_part=None;self.vision_sid=None;self.vision_diagnostics=[]
        self.confirm.set(False);self.first.set(False)
        self.text.delete("1.0","end");self.text.edit_modified(False)
        self.date.delete(0,"end");self.date_hint.set("미확인")
        self.status.set("OCR 누적만 초기화했습니다. 등록 자료와 사이트는 유지됩니다.")
    def vision_show_diagnostics(self):
        win=tk.Toplevel(self.root);win.title("SMART VISION · 최근 OCR 진단")
        win.geometry("850x560")
        ttk.Label(win,text="최근 인식한 금리 관련 OCR 텍스트 / 오류 (메모리만, 저장하지 않음)").pack(anchor="w",padx=10,pady=8)
        box=tk.Text(win,wrap="word");scroll=ttk.Scrollbar(win,command=box.yview);box.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");box.pack(fill="both",expand=True,padx=10,pady=5)
        box.insert("1.0","\n".join(self.vision_diagnostics) or "아직 OCR 진단 없음");box.configure(state="disabled")
    def vision_capture(self):
        if self.busy or not self.active:return
        self.disarm()
        try:
            u.require(not self.restore_failed,"이전 자료 복구 실패 — 새 작업 시작 필요")
            a.check_url(self.c,self.active,self.url.get())
            exe=v.check_engine()
        except Exception as e:
            messagebox.showerror("SMART VISION",str(e));return
        scope={"변동형 표만 (직접 확인)":"m5v","혼합형 표만 (직접 확인)":"m5"}.get(self.vision_mode.get(),"auto") if self.active=="mort" else "auto"
        first=bool(self.active=="mort" and scope=="auto" and self.first.get())
        warning=("선택한 "+("변동형" if scope=="m5v" else "혼합형")+" 표만 화면에 보이게 하세요. 실제 공식 표 유형을 직접 확인한 경우에만 진행하세요.\n") if scope!="auto" else ("첫 표가 변동형임을 확인한 상태로 촬영합니다.\n" if first else "")
        if not messagebox.askokcancel("공개 금리표 인식",warning+"확인 후 7초 안에 국민은행 공개 금리표 브라우저를 앞으로 가져오세요.\n주택담보 자동 모드는 변동형·혼합형 두 표의 전체 헤더와 숫자를 한 화면에 표시하세요. 매핑이 끝날 때까지 프로그램은 최소화됩니다.\n이미지 저장·전송 없이 PC에서만 인식합니다. 개인/로그인 화면은 열지 마세요."):return
        self.busy=True
        for b in self.action_buttons:b.state(["disabled"])
        self.vision_diagnostics=[]
        sid=self.active
        context=(self.url.get(),self.date.get(),self.text.get("1.0","end-1c"))
        self.status.set("7초 후 활성 브라우저 금리표 촬영…")
        self.root.iconify()
        self.root.after(7000,lambda:self.vision_grab(sid,exe,scope,first,context))
    def vision_restore(self):
        self.root.deiconify();self.root.lift()
        try:
            self.root.attributes("-topmost",True)
            self.root.after(300,lambda:self.root.attributes("-topmost",False))
        except tk.TclError:pass
        self.busy=False
        for b in self.action_buttons:b.state(["!disabled"])
    def vision_grab(self,sid,exe,scope="auto",first=False,context=None,retry=0):
        try:image=v.capture_browser()
        except Exception as e:
            if retry<4 and any(token in str(e) for token in ("화면 앞","앞으로 가져오세요","활성 창이 변경")):
                self.root.after(1000,lambda:self.vision_grab(sid,exe,scope,first,context,retry+1));return
            self.vision_diagnostics=[str(e)]
            self.vision_restore();self.status.set("촬영 중단 — 기존 등록 자료 유지")
            messagebox.showerror("SMART VISION",str(e));return
        # Keep minimized while OCR is running; restore only after the result has been mapped.
        self.status.set("OCR 재인식 및 금리 매핑 중…")
        def work():
            notes=[]
            try:
                part=v.recognize(self.c,sid,image,exe,scope=scope,first_variable=first,diagnostics=notes)
                self.vision_jobs.put((True,sid,context,part,notes))
            except Exception as e:self.vision_jobs.put((False,sid,context,str(e),notes))
        threading.Thread(target=work,daemon=True).start()
        self.root.after(100,self.vision_poll)
    def vision_poll(self):
        try:ok,sid,context,data,notes=self.vision_jobs.get_nowait()
        except queue.Empty:self.root.after(100,self.vision_poll);return
        self.vision_diagnostics=notes
        if context is not None and (self.url.get(),self.date.get(),self.text.get("1.0","end-1c"))!=context:
            self.vision_restore();messagebox.showerror("SMART VISION","인식 중 주소/공시일 변경 — 다시 인식하세요.");return
        if ok:self.vision_result(sid,data)
        else:
            self.vision_restore();self.status.set("OCR 인식 중단 — 기존 등록 금리 유지")
            messagebox.showerror("SMART VISION",data+"\nOCR 진단 보기에서 인식한 제목·헤더·행을 확인하세요.")
    def vision_result(self,sid,part):
        if sid!=self.active:self.vision_restore();return
        try:
            a.check_url(self.c,sid,self.url.get())
            merged=v.combine(self.c,sid,self.vision_part if self.vision_sid==sid else None,part)
            manual=self.date.get().strip()
            if manual:manual=a.check_date(manual,self.c,u.now())
            if merged["date"]:
                a.check_date(merged["date"],self.c,u.now())
                u.require(not manual or manual==merged["date"],"OCR 공시일과 입력 날짜 불일치")
            text=v.canonical(self.c,sid,merged)
            self.vision_part=merged;self.vision_sid=sid
            self.text.delete("1.0","end");self.text.insert("1.0",text);self.text.edit_modified(False)
            self.date.delete(0,"end")
            if merged["date"]:self.date.insert(0,merged["date"]);self.date_hint.set("OCR 2회 이상 일치")
            elif manual:self.date.insert(0,manual);self.date_hint.set("직접 입력한 공시일")
            else:self.date_hint.set("공시일 미인식 — 직접 확인/입력")
            self.confirm.set(False);self.first.set(False)
            missing=u.SOURCE_KEYS[sid]-set(merged["rows"])
            if missing:
                self.vision_restore()
                self.status.set(f"OCR {len(merged['rows'])}/{len(u.SOURCE_KEYS[sid])}행 누적. 나머지 표 헤더·행·제목을 화면에 표시하여 다시 인식하세요.")
                messagebox.showinfo("부분 인식","미인식: "+", ".join(a.KEY_LABELS[k] for k in sorted(missing)));return
            if not self.date.get().strip():
                self.vision_restore()
                self.status.set("금리표 인식 완료 — 공식 공시일 직접 입력, 숫자 대조 후 기존 등록 버튼을 사용하세요.");return
            rec=a.parse_record(self.c,sid,text,self.url.get(),self.date.get(),True)
            self.vision_restore()
            lines=[f"{a.KEY_LABELS[r['row']]}: {r['basis_rate']} / {r['spread_rate']} / {r['official_discount']} / {r['lowest_rate']} / {r['highest_rate']}" for r in rec["rows"]]
            prompt=f"{h.LABELS[sid]} · 공시일 {rec['date']}\n기준 / 가산 / 우대 / 최저 / 최고\n\n"+"\n".join(lines)+"\n\n실제 공식 페이지 주소·공시일·대출조건과 모든 숫자를 직접 대조해 일치합니까? 예: 등록 후 다음 상품, 아니오: 미등록."
            if messagebox.askyesno("OCR 금리 검증 및 등록",prompt):
                self.confirm.set(True);self.accept(True)
            else:self.status.set("OCR 미등록 — 공식 표와 확인 후 등록하거나 다시 인식하세요.")
        except Exception as e:
            self.vision_restore();messagebox.showerror("SMART VISION / RATE GUARD",str(e))
    def record(self):
        if self.restore_failed:raise u.GuardError("저장 작업 복구 실패 — 새 작업 시작으로 먼저 초기화하세요")
        text=self.text.get("1.0","end-1c")
        rec=a.parse_record(self.c,self.active,text,self.url.get(),self.date.get(),self.confirm.get(),self.first.get() if self.active=="mort" else False)
        rec["capture_method"]="vision_user_confirmed" if self.vision_sid==self.active and self.vision_part and text==v.canonical(self.c,self.active,self.vision_part) else "manual_text"
        return rec
    def check_one(self):
        self.disarm()
        try:
            rec=self.record()
            lines=[f"{a.KEY_LABELS[r['row']]}: 기준 {r['basis_rate']} / 가산 {r['spread_rate']} / 우대 {r['official_discount']} / 최저 {r['lowest_rate']} / 최고 {r['highest_rate']}" for r in rec["rows"]]
            messagebox.showinfo("상품 매핑 확인",rec["date"]+"\n\n"+"\n".join(lines))
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def accept(self,advance=False):
        self.disarm()
        try:
            rec=self.record()
            if self.active in self.draft.records and not messagebox.askyesno("기존 등록 교체","선택 상품의 기존 등록을 교체할까요?"):return
            self.draft.add(self.active,rec)
            self.refresh()
            changes=q.row_changes(self.c,self.active,rec)
            self.status.set(f"{h.LABELS[self.active]} 등록 완료 — "+("변경 "+str(len(changes))+"행" if changes else "사이트 기준·가산 동일"))
            if changes:messagebox.showinfo("금리 변경 감지","\n".join(changes))
            self.confirm.set(False);self.first.set(False)
            if advance:self.next_open()
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def remove(self):
        self.disarm()
        if self.restore_failed:return
        if self.active in self.draft.records and messagebox.askyesno("등록 취소","선택 상품의 저장 자료를 제거할까요?"):
            try:self.draft.remove(self.active);self.refresh()
            except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def reset(self):
        self.disarm()
        if not messagebox.askyesno("새 작업","등록 자료만 초기화합니다. 사이트 금리와 이력은 변경하지 않습니다. 계속할까요?"):return
        try:
            self.draft.reset();self.restore_failed=False;self.refresh()
            self.active=None;self.select(u.SOURCE_IDS[0])
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def show_compare(self,items,heading):
        win=tk.Toplevel(self.root);win.title(heading);win.geometry("880x680");win.transient(self.root)
        box=ttk.Frame(win,padding=12);box.pack(fill="both",expand=True)
        ttk.Label(box,text=heading,style="Sub.TLabel").pack(anchor="w")
        ttk.Label(box,text="금리 단위 % / 변동 폭 %p · 기존 우대/스트레스 유지 · 미등록은 대기").pack(anchor="w",pady=5)
        table=ttk.Treeview(box,columns=("label","before","after","delta","state"),show="headings")
        for key,title,w in [("label","금리 항목",320),("before","기존",90),("after","수집",90),("delta","변동",90),("state","상태",85)]:
            table.heading(key,text=title);table.column(key,width=w,anchor="w" if key=="label" else "center")
        sc=ttk.Scrollbar(box,command=table.yview);table.configure(yscrollcommand=sc.set);sc.pack(side="right",fill="y");table.pack(fill="both",expand=True)
        table.tag_configure("급변동",foreground="#c0392b");table.tag_configure("변경",foreground="#176f6b");table.tag_configure("신규",foreground="#176f6b")
        for r in items:
            disp=lambda v:"—" if v is None else f"{v:.2f}"
            table.insert("","end",values=(r["label"],disp(r["before"]),disp(r["after"]),"—" if r["delta"] is None else f"{r['delta']:+.2f}",r["state"]),tags=(r["state"],))
        ttk.Button(box,text="닫기",command=win.destroy).pack(anchor="e",pady=5)
    def compare(self):
        self.disarm()
        try:self.show_compare(a.comparison(self.c,self.draft.records),"29개 금리 변경 비교 (등록 자료 기준)")
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def get_preview(self):
        if self.restore_failed:raise u.GuardError("새 작업 시작 필요")
        return a.preview(self.draft)
    def validate(self):
        self.disarm()
        try:
            path,result=self.get_preview()
            self.status.set(f"수동 자료 산술 검증 29/29 · {result['date']} · 변경 {len(result['changes'])}개")
            self.show_compare(result["comparison"],"전체 검증 통과 · 기존 대비 29개")
            messagebox.showinfo("RATE GUARD",f"8개 / 29개 통과\nCSV: {path.name}\n아직 사이트/GitHub 수정 없음")
        except Exception as e:messagebox.showerror("RATE GUARD",str(e))
    def job(self,fn,done):
        if self.busy:return
        self.disarm();self.busy=True
        for b in self.action_buttons:b.state(["disabled"])
        self.status.set("GitHub 처리 중... 인증 창이 나타나면 직접 인증하세요.")
        def work():
            try:self.jobs.put((True,fn(),done))
            except Exception as e:self.jobs.put((False,str(e),done))
        threading.Thread(target=work,daemon=True).start();self.root.after(100,self.poll_job)
    def poll_job(self):
        try:ok,data,done=self.jobs.get_nowait()
        except queue.Empty:self.root.after(100,self.poll_job);return
        self.busy=False
        for b in self.action_buttons:b.state(["!disabled"])
        if ok:done(data)
        elif done is None:self.status.set("OCR 인식 중단 — 기존 등록 금리 유지");messagebox.showerror("SMART VISION",data)
        else:self.status.set("중단 — 기존 사이트/로컬 Git 확인");messagebox.showerror("RATE GUARD / GitHub",data)
    def upload(self):
        self.disarm()
        try:path,local=self.get_preview()
        except Exception as e:messagebox.showerror("RATE GUARD",str(e));return
        def confirmed(plan):
            v=plan["preview"]
            if v["date"]!=local["date"] or v["changes"]!=local["changes"]:
                messagebox.showerror("RATE GUARD","검증 이후 데이터 변경 — 다시 검증하세요.");return
            detail="\n".join(f"{x['key']}: {x['before']} → {x['after']}" for x in v["changes"]) or "금리 값 변경 없음"
            self.show_compare(local["comparison"],"GitHub 업로드 전 금리 비교")
            if messagebox.askyesno("GitHub 자동 업로드",f"저장/직접 확인 자료 산술 검증 29/29 · 공시일 {v['date']}\n(공식 온라인 자동 검증 아님)\n변경 {len(v['changes'])}개\n\n{detail}\n\n금리가 같으면 검증 시각만 갱신합니다(동일 분 중복 방지).\n검증된 자료를 기존 kb/main에 자동 커밋 및 Push하시겠습니까?"):
                self.job(lambda:p.publish(path,plan),self.done)
            else:self.status.set("업로드 취소 — 사이트 수정 없음")
        self.job(lambda:p.prepare(path,refresh_status=True),confirmed)
    def done(self,result):
        self.status.set(result["message"])
        messagebox.showinfo("GitHub 결과",result["message"]+("\n"+result["commit"] if result.get("commit") else ""))
    def close(self):
        if self.busy:messagebox.showwarning("처리 중","OCR/Git 작업 종료 후 닫아 주세요.")
        else:self.stop_nav();self.disarm();self.root.destroy()

def main():
    a.FOLDER.mkdir(parents=True,exist_ok=True)
    lock=q.SessionLock();bridge=q.LegacyBridge()
    if sys.platform=="win32":
        try:ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:pass
    root=tk.Tk();root.withdraw()
    try:
        lock.acquire()
        # A v1.4 empty directory has no owner data. Never assume it is stale.
        if a.LOCK.is_dir() and not any(a.LOCK.iterdir()):
            if not messagebox.askyesno("이전 잠금 복구","v1.4 이전 잠금이 남아 있습니다. 이전 SMART ASSIST 및 Git 작업이 모두 종료됐음을 직접 확인한 경우에만 예를 눌러 복구하세요."):
                return 2
            bridge.acquire(allow_empty=True)
        else:bridge.acquire()
        app=AssistApp(root)
        if bridge.recovered:app.status.set("이전 비정상 종료 잠금 복구 완료. 기존 등록 자료 유지.")
        root.deiconify();root.mainloop();return 0
    except u.GuardError as e:messagebox.showerror("SMART QUICK UPDATE",str(e));return 2
    finally:
        bridge.close();lock.close()
        try:root.destroy()
        except tk.TclError:pass
if __name__=="__main__":sys.exit(main())
