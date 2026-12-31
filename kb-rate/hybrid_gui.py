"""Local-only PC wizard. Browser opens only on explicit user click; no browser automation."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
import threading,queue,webbrowser
import update as u
import hybrid as h
import publish as p

root=tk.Tk();root.title("KB SMART RATE v1.2.1 HYBRID");root.geometry("1040x780");root.minsize(850,650)
style=ttk.Style();style.configure("Title.TLabel",font=("Malgun Gothic",17,"bold"))
main=ttk.Frame(root,padding=14);main.pack(fill="both",expand=True)
ttk.Label(main,text="KB SMART RATE  |  HYBRID",style="Title.TLabel").pack(anchor="w")
ttk.Label(main,text="공식 페이지 열기 → 금리 및 이율 탭 → 주소창 URL과 금리표 복사 → 검증 → GitHub 업로드\n공식 자동 수집이 아닙니다. 고객 정보는 복사하지 마세요. 8개 동일 기준일 / 조건을 직접 확인하세요.",wraplength=950).pack(anchor="w",pady=(5,10))
book=ttk.Notebook(main);book.pack(fill="both",expand=True)
tabs={}; c=u.config(); busy=False; tasks=queue.Queue(); buttons=[]
result= tk.StringVar(value="8개 상품을 입력하세요.")
for sid in u.SOURCE_IDS:
    source=c["sources"][sid];frame=ttk.Frame(book,padding=12);book.add(frame,text=h.LABELS[sid]);tabs[sid]={}
    ttk.Label(frame,text=f"{h.LABELS[sid]}  |  {source['product_code']}  |  {len(source['rows'])}행").pack(anchor="w")
    b=ttk.Button(frame,text="공식 페이지 브라우저에서 열기",command=lambda url=source["url"]:webbrowser.open(url,new=2));b.pack(anchor="w",pady=4);buttons.append(b)
    ttk.Label(frame,text="주소창의 전체 URL (상품 코드 확인용)").pack(anchor="w")
    url=ttk.Entry(frame);url.pack(fill="x");tabs[sid]["url"]=url
    ttk.Label(frame,text="공시 기준일 YYYY-MM-DD 또는 YYYYMMDD (실제 페이지 날짜를 직접 확인)").pack(anchor="w",pady=(5,0))
    date=ttk.Entry(frame,width=18);date.pack(anchor="w");tabs[sid]["date"]=date
    ttk.Label(frame,text="금리표 전체 선택 후 복사 & 붙여넣기 (기준/가산/우대/최저/최고 헤더 포함)").pack(anchor="w",pady=(6,0))
    holder=ttk.Frame(frame);holder.pack(fill="both",expand=True)
    t=tk.Text(holder,wrap="word",height=10);scroll=ttk.Scrollbar(holder,command=t.yview);t.configure(yscrollcommand=scroll.set);t.pack(side="left",fill="both",expand=True);scroll.pack(side="right",fill="y");tabs[sid]["text"]=t
    confirm=tk.BooleanVar(value=False);tabs[sid]["confirm"]=confirm
    ttk.Checkbutton(frame,text="공식 URL, 상품/보증기관, 고정·변동형, 공시일 및 대출조건을 직접 대조했습니다.",variable=confirm).pack(anchor="w",pady=4)
    if sid=="mort":
        first=tk.BooleanVar(value=False);tabs[sid]["first_variable"]=first
        ttk.Checkbutton(frame,text="첫 번째 표 제목이 없을 경우: 공식 페이지에서 첫 표가 변동형임을 직접 확인했습니다.",variable=first).pack(anchor="w",pady=3)
    def read_one(sid=sid):
        try:
            rows=one(sid)
            messagebox.showinfo("행 매핑 확인","\n".join(f"{r['row']}: 기준 {r['basis_rate']} / 가산 {r['spread_rate']} / 우대 {r['official_discount']} / 최저 {r['lowest_rate']} / 최고 {r['highest_rate']}" for r in rows))
        except Exception as e: messagebox.showerror("RATE GUARD",str(e))
    b=ttk.Button(frame,text="이 상품 매핑 확인",command=read_one);b.pack(anchor="w",pady=4);buttons.append(b)
def one(sid):
    x=tabs[sid]
    return h.parse_text(c,sid,x["text"].get("1.0","end-1c"),x["url"].get(),x["date"].get(),x["confirm"].get(),first_variable_confirmed=x["first_variable"].get() if sid=="mort" else False)
def do_job(fn,on_success):
    global busy
    if busy:return
    busy=True
    for b in buttons:b.state(["disabled"])
    result.set("처리 중... GitHub 연결에는 시간이 걸릴 수 있습니다.")
    def work():
        try:tasks.put((True,fn(),on_success))
        except Exception as e:tasks.put((False,str(e),on_success))
    threading.Thread(target=work,daemon=True).start()
    root.after(100,poll)
def poll():
    global busy
    try:ok,data,callback=tasks.get_nowait()
    except queue.Empty:
        root.after(100,poll);return
    busy=False
    for b in buttons:b.state(["!disabled"])
    if ok:
        result.set("완료")
        callback(data)
    else:
        result.set("중단 — 기존 자료/업로드 상태 확인")
        messagebox.showerror("RATE GUARD / GitHub",data)
def collect_csv():
    rows={}
    for sid in u.SOURCE_IDS:
        try:rows[sid]=one(sid)
        except Exception as e:
            book.select(list(u.SOURCE_IDS).index(sid));raise u.GuardError(f"{h.LABELS[sid]}: {e}")
    path=u.ROOT/"kb-rate"/"inputs"/"hybrid-preview.csv"
    h.make_csv(rows,path);return path
def detail(preview):
    return f"공시일 {preview['date']} / 수동자료 검증 29/29 / 공식 자동수집 0/29\n변경 {len(preview['changes'])}개 / 공식 우대 관측 {preview['official_discount_observations']}개\n\n"+("\n".join(f"{x['key']}: {x['before']} → {x['after']}" for x in preview["changes"]) or "금리 값 변경 없음")
def check(use_csv=False,upload=False):
    try:
        if use_csv:
            name=filedialog.askopenfilename(title="직접 확인한 v1.1 CSV 선택",filetypes=[("CSV","*.csv")])
            if not name:return
            path=Path(name)
        else:path=collect_csv()
        preview=h.preflight(path)
        if not upload:
            messagebox.showinfo("검증 결과",detail(preview));result.set(f"수동자료 29/29 검증 통과 — {path.name}");return
        def confirmed(plan):
            if not messagebox.askyesno("검증 결과 및 업로드 확인",detail(plan["preview"])+"\n\n위 확인값을 기존 kb 저장소 main에 커밋하고 GitHub에 Push하시겠습니까?"):
                result.set("업로드 취소 — 사이트 수정 없음");return
            do_job(lambda:p.publish(path,plan),done)
        do_job(lambda:p.prepare(path),confirmed)
    except Exception as e:messagebox.showerror("RATE GUARD",str(e))
def done(data):
    result.set(data["message"]);messagebox.showinfo("결과",data["message"]+("\n"+data.get("commit","") if data.get("commit") else ""))
bar=ttk.Frame(main);bar.pack(fill="x",pady=(8,4))
for label,fn in [("8개 검증 / CSV 저장",lambda:check()),("검증 후 자동 업로드",lambda:check(upload=True)),("기존 CSV로 업로드",lambda:check(True,True)),("미완료 Push 재시도",lambda:do_job(p.retry,done))]:
    b=ttk.Button(bar,text=label,command=fn);b.pack(side="left",padx=3);buttons.append(b)
ttk.Label(main,textvariable=result,wraplength=950).pack(anchor="w")
def close():
    if busy:messagebox.showwarning("처리 중","현재 작업이 종료될 때까지 기다려 주세요.")
    else:root.destroy()
root.protocol("WM_DELETE_WINDOW",close)
root.mainloop()
