"""KB SMART RATE 1.3: permitted, headed public-page collection and guarded Git push."""
import argparse
import contextlib
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs
import hybrid as h
import publish as p
import update as u

AGENT = "KB-Smart-Rate/1.3"
MODE = "pc_browser"
FOLDER = u.ROOT / "kb-rate" / "inputs"
REPORT = FOLDER / "full_auto_last_check.json"
PROFILE = FOLDER / "full_auto_profile.json"
LOCK = FOLDER / "full_auto.lock"
DATE_BODY = r"(\d{4})\s*[.년/\-]\s*(\d{1,2})\s*[.월/\-]\s*(\d{1,2})\s*(?:일|\.)?"
DATE_PATTERNS = (
    r"(?:금리\s*기준일|공시\s*기준일|기준일자|기준일|공시일)\s*[:：]?\s*" + DATE_BODY,
    DATE_BODY + r"\s*(?:현재|기준(?:일자)?)",
)
def sha(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()

def disclosure(text, stamp, limit):
    dates = set()
    for pattern in DATE_PATTERNS:
        for match in re.finditer(pattern, text):
            try: dates.add(datetime(*map(int, match.groups())).date())
            except ValueError: raise u.GuardError("공시일 형식 오류")
    u.require(len(dates)==1, "금리 영역의 명시적 공시일 누락/복수 날짜")
    date=dates.pop()
    u.require(0 <= (stamp.date()-date).days <= limit, "공시일 오래됨/미래 날짜")
    return date.isoformat()

def stable_context(text):
    # Only explicit date tokens are masked. Loan amounts, grade, term etc remain.
    for pattern in DATE_PATTERNS:
        text=re.sub(pattern," [DISCLOSURE_DATE] ",text)
    return re.sub(r"\s+"," ",text).strip()

def read_dom(c,sid,snapshot,stamp):
    """Accept only the visible, clicked rate area; never infer a row by its order."""
    src=c["sources"][sid]
    h.copied_url(sid,snapshot["url"])
    expected=u.official(src["url"]); actual=u.official(snapshot["url"])
    u.require(parse_qs(expected.query).get("page")==parse_qs(actual.query).get("page"),"페이지 코드 불일치")
    u.require(snapshot.get("tab_clicked") is True,"금리 및 이율 탭 클릭 미확인")
    u.require(u.norm(src["product"]) in u.norm(snapshot["product_text"]),"공식 상품명 미확인")
    u.require(not re.search(r"자동\s*접속\s*차단|접근이\s*제한|access denied|verify you are human",snapshot["product_text"],re.I),"접근 제한 화면")
    date=disclosure(snapshot["panel_text"],stamp,c["max_age_days"])
    result={}; shapes=[]
    aliases={key:{u.norm(v) for v in labels} for key,labels in src["rows"].items()}
    header_aliases={u.norm(a):k for k,vs in h.HEADER_ALIASES.items() for a in vs}
    for tbl in snapshot["tables"]:
        grid=u.flattened([[(str(x[0]),int(x[1]),int(x[2])) for x in row] for row in tbl["rows"]])
        candidates=[]
        for i,row in enumerate(grid):
            labels=[header_aliases.get(u.norm(v)) for v in row]
            if all(k in labels for k in u.HEADERS):
                cols={k:max(j for j,v in enumerate(labels) if v==k) for k in u.HEADERS}
                u.require(len(set(cols.values()))==5 and cols["기준금리"]>=1 and min(cols.values())==cols["기준금리"],"금리표 헤더 구조 오류")
                u.require(all(labels.count(k)==1 for k in u.HEADERS[1:]),"금리표 중복 헤더")
                candidates.append((i,cols))
        if not candidates: continue
        u.require(len(candidates)==1,"금리표 내부 헤더 중복")
        idx,cols=candidates[0]
        context=tbl["context"].strip()
        role=None
        if sid=="mort":
            # Only an explicit nearby mortgage type title; no first/second table assumption.
            roles={h.mortgage_title(line) for line in context.splitlines()}-{None}
            u.require(len(roles)<=1,"주택담보대출 표 제목 상충")
            role=next(iter(roles),None)
        shape={"context":stable_context(context),"head":list(grid[idx]),"labels":[]}
        for row in grid[idx+1:]:
            if not row or len(row)<=max(cols.values()): continue
            label=u.norm("".join(row[:cols["기준금리"]]))
            shape["labels"].append(label)
            matches=[k for k,values in aliases.items() if label in values]
            if sid=="mort" and label in {u.norm("금융채5년"),u.norm("금융채60개월")}:
                u.require(role is not None,"금융채5년 혼합/변동 표 제목 미확인")
                matches=[role]
            if not matches: continue
            u.require(len(matches)==1,"행 매핑 상충")
            key=matches[0]
            if sid=="mort" and role:
                u.require(key==role or (role=="m5v" and key in u.COFIX_KEYS),"표 제목과 행 유형 불일치")
            u.require(key not in result,f"{sid}.{key} 중복 행")
            b,a,d,lo,hi=[u.numeric(row[cols[k]]) for k in u.HEADERS]
            u.require(0<b<=15 and -5<=a<=15 and 0<=d<=10 and 0<lo<=hi<=25,f"{key} 금리 범위 이상")
            u.require(abs(b+a-d-lo)<=u.Decimal(".01") and abs(b+a-hi)<=u.Decimal(".01"),f"{key} 산술 검증 실패")
            result[key]={"base":b,"add":a,"official_discount":d,"low":lo,"high":hi}
        shapes.append(shape)
    u.require(set(result)==u.SOURCE_KEYS[sid],f"{sid} 필수 행 미확인: {sorted(u.SOURCE_KEYS[sid]-set(result))}")
    # Capture stable non-table text too: product / conditions / announcements.
    # Exact context changes must go through review again rather than silently applying.
    evidence={"product_code":src["product_code"],"product":src["product"],
              "panel_context":stable_context(snapshot["panel_context"]), "tables":shapes}
    return {"date":date,"rows":result,"url":src["url"],"product_code":src["product_code"],
            "condition_evidence":evidence,"signature":sha(evidence)}

# The browser reads only visible DOM and never executes site-internal APIs.
DOM = r"""(panel) => {
 const visible = e => e && e.getClientRects().length > 0 &&
    !['hidden','collapse'].includes(getComputedStyle(e).visibility);
 const clean = s => (s || '').trim();
 const context = e => {
   const parts=[];
   if(e.caption && visible(e.caption)) parts.push(e.caption.innerText);
   let el=e;
   for(let level=0; el && el!==panel && level<5; level++,el=el.parentElement) {
     const prev=[];
     for(let p=el.previousElementSibling;p && prev.length<6;p=p.previousElementSibling) {
       if(p.matches('table') || p.querySelector('table')) break;
       if(visible(p) && clean(p.innerText)) prev.unshift(clean(p.innerText));
     }
     if(prev.length) parts.unshift(...prev);
     if(parts.join('\n').length>4000) break;
   }
   return parts.join('\n').slice(-5000);
 };
 const tables=[...panel.querySelectorAll('table')].filter(visible).map(t=>({
    context:context(t),
    rows:[...t.rows].filter(visible).map(r=>[...r.cells].filter(visible)
       .map(c=>[clean(c.innerText),c.colSpan,c.rowSpan]))
 }));
 const walker=document.createTreeWalker(panel,NodeFilter.SHOW_TEXT);
 const other=[];let n;
 while(n=walker.nextNode()) {
   const el=n.parentElement;
   if(visible(el) && !el.closest('table,script,style,noscript,template') && clean(n.textContent)) other.push(clean(n.textContent));
 }
 return {panel_text:panel.innerText, panel_context:other.join('\n'), tables,
         product_text:document.body.innerText};
}"""

class Collector:
    def __init__(self, channel):
        self.channel=channel
        self.pw=self.browser=None
    def close(self):
        try:
            if self.browser: self.browser.close()
        finally:
            if self.pw: self.pw.stop()
    def start(self):
        try: from playwright.sync_api import sync_playwright
        except ImportError: raise u.GuardError("Playwright 미설치: BAT 메뉴 1번")
        self.pw=sync_playwright().start()
        for channel in ([self.channel] if self.channel!="auto" else ["msedge","chrome","chromium"]):
            try:
                self.browser=self.pw.chromium.launch(channel=channel,headless=False)
                print(f"브라우저 실행: {channel}",flush=True)
                return
            except Exception: pass
        raise u.GuardError("Edge/Chrome/Chromium 실행 실패 — 설치 및 PC 정책 확인")
    def page_snapshot(self,c,sid):
        from playwright.sync_api import TimeoutError as BrowserTimeout
        src=c["sources"][sid]
        if not self.browser: self.start()
        context=self.browser.new_context(locale="ko-KR",timezone_id="Asia/Seoul",
                                         accept_downloads=False,service_workers="block")
        try:
            # Restrict top-level document navigations to exact product and official HTTPS.
            def route(r):
                req=r.request
                if req.is_navigation_request():
                    try:
                        if req.frame.parent_frame is None:
                            h.copied_url(sid,req.url)
                            u.require(parse_qs(u.official(req.url).query).get("page")==parse_qs(u.official(src["url"]).query).get("page"),"페이지 코드 변경")
                            u.robots_check(req.url)
                        else:
                            # No login/foreign document navigation or arbitrary iframe scraping.
                            u.official(req.url)
                            u.robots_check(req.url)
                    except Exception:
                        r.abort();return
                r.continue_()
            context.route("**/*",route)
            page=context.new_page()
            response=page.goto(src["url"],wait_until="domcontentloaded",timeout=30000)
            u.require(response is not None and response.ok,"공식 페이지 HTTP 응답 오류")
            h.copied_url(sid,page.url)
            # Exact visible tab; do not click unrelated links, popups or overlays.
            tab=None
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                loc=page.get_by_text(re.compile(r"^\s*금리\s*및\s*이율\s*$"))
                visible=[loc.nth(i) for i in range(loc.count()) if loc.nth(i).is_visible()]
                if len(visible)==1: tab=visible[0];break
                u.require(len(visible)<=1,"금리 및 이율 탭이 여러 개")
                page.wait_for_timeout(300)
            u.require(tab is not None,"금리 및 이율 탭 미발견")
            controls=tab.evaluate(r"""(e)=>{
                const aria=e.closest('[aria-controls]')?.getAttribute('aria-controls');
                const href=e.closest('a')?.getAttribute('href');
                return aria || (href && /^#[A-Za-z0-9_\-:.]+$/.test(href) ? href.slice(1) : null);
            }""")
            tab.click(timeout=10000)
            h.copied_url(sid,page.url)
            selected=tab.evaluate("(e)=>e.closest('[aria-selected]')?.getAttribute('aria-selected') || null")
            u.require(selected!="false","금리 및 이율 탭 활성화 실패")
            panel=page.locator("body") if not controls else page.locator("[id="+json.dumps(controls)+"]")
            panel.wait_for(state="visible",timeout=15000)
            # Wait for a visible rate table, not a hidden duplicate.
            deadline=time.monotonic()+20
            previous=None
            while time.monotonic()<deadline:
                snap=panel.evaluate(DOM)
                snap.update(url=page.url,tab_clicked=True)
                u.require(len(u.dump(snap)) <= 1_000_000,"공시 영역 크기 초과")
                current=sha(snap)
                if current==previous:
                    # Read the stable, rendered area and validate all rows before returning.
                    try:
                        read_dom(c,sid,snap,u.now())
                        return snap
                    except u.GuardError as error:
                        last=error
                previous=current
                page.wait_for_timeout(700)
            raise u.GuardError(f"금리표 렌더링/매핑 미완료: {locals().get('last','표 안정화 실패')}")
        except BrowserTimeout:
            raise TimeoutError("브라우저 응답 시간 초과") from None
        finally:
            context.close()

def collect(c,stamp,channel="auto",fetch=None):
    collector=Collector(channel)
    fetch=fetch or collector.page_snapshot
    products={};errors={}; u.ROBOTS_CACHE.clear()
    old_agent=u.AGENT;u.AGENT=AGENT
    try:
        for i,sid in enumerate(u.SOURCE_IDS,1):
            print(f"[{i}/8] {sid}",flush=True)
            try:
                # Preserve existing robots guard, including when PC internet differs.
                u.robots_check(c["sources"][sid]["url"])
                for attempt in range(2):
                    try:
                        products[sid]=read_dom(c,sid,fetch(c,sid),stamp)
                        break
                    except TimeoutError:
                        if attempt: raise
                        time.sleep(2)
                print("  OK",flush=True)
            except Exception as e:
                errors[sid]=str(e) if isinstance(e,(u.GuardError,TimeoutError)) else type(e).__name__
                print("  BLOCKED:",errors[sid],flush=True)
    finally:
        u.AGENT=old_agent
        collector.close()
    return products,errors

def candidate(c,products,errors,stamp):
    report={"version":"1.3","source_mode":MODE,"checked_at":stamp.isoformat(timespec="seconds"),
      "state":"blocked","source_count":len(products),"expected_sources":8,
      "observed_add_fields":sum(len(x["rows"]) for x in products.values()),
      "collected_fields":0,"numeric_checks_passed":0,"validated_fields":0,"expected_fields":29,
      "products":products,"errors":errors,"config_signature":sha(c)}
    try:
        u.require(not errors and set(products)==set(u.SOURCE_IDS),"8개 상품 모두 수집해야 합니다")
        u.require(report["observed_add_fields"]==25,"가산금리 25개 미완료")
        rows=u.group_rows(c,{sid:x["rows"] for sid,x in products.items()})
        dates={sid:x["date"] for sid,x in products.items()}
        u.require(len(set(dates.values()))==1,"8개 상품 공시일 불일치")
        date=next(iter(dates.values()))
        prev=json.loads((u.SITE/"rate_status.json").read_text(encoding="utf-8"))
        u.require(not prev.get("disclosure_date") or date>=prev["disclosure_date"],"공시일 역행 차단")
        merged,changes=u.merge(u.read_script()[2],rows,u.Decimal(str(c["max_change_pp"])))
        report.update(state="candidate",disclosure_date=date,collected_fields=29,numeric_checks_passed=29,
                      changes=changes,profile={sid:x["signature"] for sid,x in products.items()})
        return report,merged
    except Exception as e:
        report["reason"]=str(e)
        return report,None

def approved(report):
    if not PROFILE.exists(): return False
    saved=json.loads(PROFILE.read_text(encoding="utf-8"))
    return saved=={"version":"1.3","config_signature":report["config_signature"],"profile":report.get("profile")}

def approve():
    report=json.loads(REPORT.read_text(encoding="utf-8"))
    u.require(report["state"] in ("candidate","verified") and report["numeric_checks_passed"]==29 and report["source_count"]==8,"먼저 진단 8/8 및 29/29 통과 필요")
    u.require(report["config_signature"]==sha(u.config()),"설정 변경 후 재진단 필요")
    u.require(report.get("profile") and set(report["profile"])==set(u.SOURCE_IDS),"조건 프로필 누락")
    checked=datetime.fromisoformat(report["checked_at"])
    u.require(0<=(u.now()-checked).total_seconds()<=86400,"24시간 이내 새 진단 필요")
    for sid,detail in report["products"].items():
        print("\n",sid, u.dump(detail["condition_evidence"]), flush=True)
    print("8개 공식 상품/보증기관/금리 유형/대출조건이 기존 사이트의 기준과 일치하는지 확인하세요.")
    u.require(input("일치 확인 시 APPROVE 입력: ").strip()=="APPROVE","승인 취소")
    u.atomic(PROFILE,u.dump({"version":"1.3","config_signature":report["config_signature"],"profile":report["profile"]}))
    print("로컬 조건 프로필 승인 완료. 다음 실행에서 공식 페이지를 다시 수집합니다.")

def apply(c,report,merged):
    """Only a fresh approved browser result changes the existing four publication files."""
    u.require(report["state"]=="verified" and report["validated_fields"]==29 and approved(report),"자동 수집 검증/조건 승인 미완료")
    script,match,old=u.read_script()
    prev=json.loads((u.SITE/"rate_status.json").read_text(encoding="utf-8"))
    date=report["disclosure_date"]
    u.require(not prev.get("disclosure_date") or date>=prev["disclosure_date"],"공시일 역행 차단")
    rev=hashlib.sha256(u.dump(merged).encode()).hexdigest()[:16]
    observations={sid:{key:str(row["official_discount"]) for key,row in detail["rows"].items()} for sid,detail in report["products"].items()}
    if not report["changes"] and prev.get("rate_revision")==rev and prev.get("disclosure_date")==date and prev.get("source_mode")==MODE and prev.get("official_discount_observations")==observations and prev.get("checked_at","")[:10]==report["checked_at"][:10]:
        return False
    patched=u.patch_script(script,match,merged)
    patched,n=re.subn(r"const RATE_REVISION = '[^']+';",f"const RATE_REVISION = '{rev}';",patched)
    u.require(n==1,"RATE_REVISION 마커 불일치")
    html=(u.SITE/"index.html").read_text(encoding="utf-8")
    html,n=re.subn(r'src="script\.js\?v=[^"]+"',f'src="script.js?v={rev}"',html)
    u.require(n==1,"캐시 마커 불일치")
    history=json.loads((u.SITE/"rate_history.json").read_text(encoding="utf-8"))
    u.require(isinstance(history,list),"이력 형식 오류")
    if report["changes"]:
        history.append({"at":report["checked_at"],"disclosure_date":date,"changes":report["changes"],
                        "source_mode":MODE,"previous":old,"current":merged})
    status={"state":"verified","source_mode":MODE,"checked_at":report["checked_at"],"disclosure_date":date,
      "rate_revision":rev,"collected_fields":29,"validated_fields":29,"manual_validated_fields":0,
      "expected_fields":29,"manual_fields":6,"official_discount_observations":observations,
      "verified_values":{"base":{k:merged["base"][k] for k in sorted(u.BASE_KEYS)},"add":merged["add"]},
      "sources":{sid:{"url":c["sources"][sid]["url"],"date":date} for sid in u.SOURCE_IDS}}
    files={"script.js":patched,"index.html":html,"rate_history.json":u.dump(history),"rate_status.json":u.dump(status)}
    originals={name:(u.SITE/name).read_text(encoding="utf-8") for name in files}
    try:
        for name,content in files.items(): u.atomic(u.SITE/name,content)
    except Exception:
        for name,content in originals.items(): u.atomic(u.SITE/name,content)
        raise
    return True

def publish(c,report,merged,head):
    p.identity();p.clean()
    u.require(not p.JOURNAL.exists(),"미완료 Push 재시도 필요")
    u.require(p.fetch()==p.git("rev-parse","HEAD")==head,"수집 중 원격 변경 — Pull 후 재실행")
    # Revalidate against current tracked code and guard settings just before disk writes.
    u.require(sha(u.config())==report["config_signature"],"설정 변경")
    fresh,expected=candidate(c,report["products"],{},datetime.fromisoformat(report["checked_at"]))
    u.require(fresh["state"]=="candidate" and expected==merged and fresh["changes"]==report["changes"],"검증 결과 변경")
    if not apply(c,report,merged): return {"state":"unchanged","message":"변경 없음"}
    changed=set(p.git("diff","--name-only").splitlines())-{""}
    u.require(changed<=set(p.FILES),"허용 외 변경")
    if not changed: return {"state":"unchanged","message":"변경 없음"}
    p.git("add","--",*p.FILES)
    u.require(set(p.git("diff","--cached","--name-only").splitlines())==changed,"스테이징 불일치")
    p.git("commit","-m","chore: update validated KB rates (PC full auto)")
    commit=p.git("rev-parse","HEAD")
    u.atomic(p.JOURNAL,u.dump({"commit":commit,"parent":head}))
    return p.retry()

@contextlib.contextmanager
def exclusive():
    FOLDER.mkdir(parents=True,exist_ok=True)
    try: LOCK.mkdir()
    except FileExistsError: raise u.GuardError("다른 FULL AUTO 실행 중 또는 이전 비정상 종료 — README 확인")
    try: yield
    finally: LOCK.rmdir()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("command",choices=["check","approve","update","retry","status"])
    ap.add_argument("--browser",choices=["auto","msedge","chrome","chromium"],default="auto")
    args=ap.parse_args()
    if args.command=="status":
        print(REPORT.read_text(encoding="utf-8"));return 0
    with exclusive():
        if args.command=="approve": approve();return 0
        if args.command=="retry": print(u.dump(p.retry()));return 0
        head=None
        if args.command=="update":
            p.identity();p.clean()
            u.require(not p.JOURNAL.exists(),"미완료 Push 재시도 필요")
            head=p.fetch()
            u.require(head==p.git("rev-parse","HEAD"),"GitHub Desktop에서 Fetch/Pull 먼저 실행")
        c=u.config(); stamp=u.now()
        products,errors=collect(c,stamp,args.browser)
        report,merged=candidate(c,products,errors,stamp)
        if report["state"]=="candidate" and approved(report):
            report.update(state="verified",validated_fields=29)
        u.atomic(REPORT,u.dump(report))
        print(u.dump({k:v for k,v in report.items() if k!="products"}))
        if report["state"]=="blocked": return 2
        if args.command=="check":
            print("진단 전용 — 사이트/Git 수정 없음. 상세:",REPORT)
            return 0
        if report["state"]!="verified":
            print("조건 프로필 최초 승인/재승인 필요 — check → approve → update")
            return 2
        try:
            result=publish(c,report,merged,head)
            report["publication"]=result
            u.atomic(REPORT,u.dump(report));print(u.dump(result))
            return 0
        except Exception as e:
            report["publication"]={"state":"blocked","reason":str(e)}
            u.atomic(REPORT,u.dump(report));raise

if __name__=="__main__":
    try: sys.exit(main())
    except Exception as e:
        print("RATE GUARD:",str(e),file=sys.stderr);sys.exit(2)
