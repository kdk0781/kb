"""KB SMART RATE v1.0: fail-closed collection of public, approved disclosures."""
import argparse
import copy
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.request
import urllib.error
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "interest"
CONFIG = ROOT / "kb-rate" / "rate_sources.json"
REPORT = ROOT / "kb-rate" / "last_check.json"
KST = timezone(timedelta(hours=9))
AGENT = "KB-Smart-Rate/1.0"
GROUPS = ("mort", "hf", "hug", "sgi")
BASE = {"m5": "mor5", "m2": "mor2", "n6": "ncofix", "n12": "ncofix", "s6": "scofix", "s12": "scofix"}
BASE_KEYS = {"mor5", "mor2", "ncofix", "scofix"}
MANUAL_BASE = {"primeOn", "primeOff"}
MANUAL_STRESS = {"m5_cycle", "m5_mix", "v_6_12"}
KEYS = {g: ({"m5"} if g == "mort" else {"m2"}) | {"n6", "n12", "s6", "s12"} for g in GROUPS}
HEADERS = ("기준금리", "가산금리", "우대금리", "최저금리", "최고금리")
class GuardError(Exception): pass

def now(): return datetime.now(KST)
def norm(s): return re.sub(r"\s+", "", str(s)).replace("％", "%").casefold()
def require(ok, message):
    if not ok: raise GuardError(message)
def numeric(s):
    s = norm(s).removesuffix("%")
    require(bool(re.fullmatch(r"-?\d{1,2}(?:\.\d{1,2})?", s)), f"금리 숫자 형식 오류: {s!r}")
    return Decimal(s)
def official(url):
    p = urlsplit(url)
    require(p.scheme == "https" and p.hostname in {"obank.kbstar.com", "www.kbstar.com", "kbstar.com", "m.kbstar.com", "banking.kbstar.com"} and not p.username and not p.password and p.port in (None, 443), "KB 공식 HTTPS 주소만 허용")
    return p
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        official(newurl)
        # Different paths must be explicitly configured and robots-checked.
        raise GuardError(f"리다이렉트({code}): 최종 공식 주소를 설정 파일에 직접 지정하세요")
OPENER = urllib.request.build_opener(SafeRedirect())
def get(url):
    official(url)
    with OPENER.open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html, text/plain"}), timeout=25) as r:
        official(r.geturl())
        raw = r.read(5_000_001)
        require(len(raw) <= 5_000_000, "응답 크기 초과")
        encoding = r.headers.get_content_charset()
        for enc in (encoding, "utf-8", "cp949", "euc-kr"):
            if enc:
                try: return raw.decode(enc)
                except (LookupError, UnicodeDecodeError): pass
        raise GuardError("문자 인코딩 식별 실패")
def robots_check(url):
    p = official(url)
    rp = urllib.robotparser.RobotFileParser()
    try: rp.parse(get(f"https://{p.netloc}/robots.txt").splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404, 410): raise GuardError(f"robots.txt 확인 실패: {e.code}") from e
        return
    require(rp.can_fetch(AGENT, url), "robots.txt 자동 수집 불허")
def fetch(source):
    url = source["url"]
    require(bool(url), "공식 상품 URL 미설정")
    robots_check(url)
    if not source.get("render_js"):
        return get(url)
    # Optional JS rendering only after robots check; no sign-in or bot bypass.
    try: from playwright.sync_api import sync_playwright
    except ImportError: raise GuardError("JS 렌더링 필요: pip install playwright; python -m playwright install chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(user_agent=AGENT)
        response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
        require(response and response.ok and page.url == url, "공식 상품 페이지 응답/주소 오류")
        page.locator("table").first.wait_for(timeout=15000)
        output = page.content()
        browser.close()
        return output

class Tables(HTMLParser):
    """Collect visible text and simple table rows; no HTML execution."""
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.tables, self.text, self.stack = [], [], []
        self.hidden = 0
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","template","noscript"): self.hidden += 1
        if self.hidden: return
        if tag == "table":
            self.stack.append({"rows": [], "row": None, "cell": None})
        if not self.stack: return
        t = self.stack[-1]
        if tag == "tr": t["row"] = []
        if tag in ("td","th") and t["row"] is not None:
            attr = dict(attrs)
            t["cell"] = [[], int(attr.get("colspan","1")), int(attr.get("rowspan","1"))]
    def handle_data(self, data):
        if self.hidden: return
        self.text.append(data)
        if self.stack and self.stack[-1]["cell"] is not None: self.stack[-1]["cell"][0].append(data)
    def handle_endtag(self, tag):
        if tag in ("script","style","template","noscript"):
            self.hidden = max(0, self.hidden-1)
            return
        if self.hidden or not self.stack: return
        t = self.stack[-1]
        if tag in ("td","th") and t["cell"] is not None:
            data, col, row = t["cell"]
            t["row"].append((" ".join(data).strip(), col, row))
            t["cell"] = None
        if tag == "tr" and t["row"] is not None:
            t["rows"].append(t["row"]); t["row"] = None
        if tag == "table": self.tables.append(self.stack.pop()["rows"])

def flattened(rows):
    """Expand colspan and rowspan so labels and numeric cells remain aligned."""
    out, pending = [], {}
    for row in rows:
        current = {}
        for i, (v, remaining) in list(pending.items()):
            current[i] = v
            if remaining == 1: del pending[i]
            else: pending[i] = (v, remaining-1)
        i = 0
        for v, col, span in row:
            require(1 <= col <= 20 and 1 <= span <= 100, "표 병합 구조 이상")
            while i in current: i += 1
            for j in range(i, i+col):
                require(j not in current, "표 병합 충돌")
                current[j] = v
                if span > 1: pending[j] = (v, span-1)
            i += col
        out.append([current.get(j,"") for j in range(max(current, default=-1)+1)])
    return out

def published_date(page, limit, timestamp):
    # Explicit disclosure date only; arbitrary footer dates never count.
    dates = set()
    for y,m,d in re.findall(r"(?:기준일자|기준일|금리기준일)\s*[:：]?\s*(\d{4})\s*[.년/\-]\s*(\d{1,2})\s*[.월/\-]\s*(\d{1,2})", page):
        try: dates.add(datetime(int(y),int(m),int(d)).date())
        except ValueError: raise GuardError("공시일 형식 오류")
    require(len(dates) == 1, "공시 기준일 누락 또는 복수 날짜")
    d = dates.pop()
    require(0 <= (timestamp.date()-d).days <= limit, f"공시일 오래됨/미래 날짜: {d}")
    return d.isoformat()

def parse_product(html, g, source, limit, timestamp):
    parsed = Tables(html)
    page = " ".join(parsed.text)
    require(norm(source["product"]) in norm(page), "상품명 불일치")
    for term in source.get("conditions", []):
        require(norm(term) in norm(page), f"승인 조건 미발견: {term}")
    date = published_date(page, limit, timestamp)
    tables = [flattened(t) for t in parsed.tables]
    candidates = []
    for index, rows in enumerate(tables):
        if source.get("table_index") is not None and index != source["table_index"]: continue
        for i, row in enumerate(rows):
            cells = [norm(v) for v in row]
            # KB tables typically label the row and basis under a colspan=2 header.
            if all(norm(h) in cells for h in HEADERS):
                cols = {h: max(j for j,v in enumerate(cells) if v == norm(h)) for h in HEADERS}
                require(len(set(cols.values())) == 5 and list(cols.values()) == sorted(cols.values()) and cols["기준금리"] >= 1, "금리 표 헤더 불일치")
                candidates.append((index, rows[i+1:], cols))
                break
    require(len(candidates) == 1, f"금리 표 후보 {len(candidates)}개: table_index 확인")
    idx, rows, cols = candidates[0]
    result = {}
    require(set(source["rows"]) == KEYS[g], "상품별 매핑 키 불일치")
    for key, aliases in source["rows"].items():
        require(isinstance(aliases,list) and aliases and all(isinstance(a,str) and a.strip() for a in aliases), "행 라벨 설정 오류")
        exact = {norm(a) for a in aliases}
        matches = [row for row in rows if len(row) > max(cols.values()) and norm("".join(row[:cols["기준금리"]])) in exact]
        require(len(matches)==1, f"{g}.{key}: 정확한 행 {len(matches)}개 ({aliases})")
        b,a,p,lo,hi = [numeric(matches[0][cols[h]]) for h in HEADERS]
        require(Decimal("0") < b <= 15 and -5 <= a <= 15 and 0 <= p <= 10 and 0 < lo <= hi <= 25, f"{g}.{key}: 공시 범위 이상")
        require(abs(b+a-p-lo) <= Decimal("0.01") and abs(b+a-hi) <= Decimal("0.01"), f"{g}.{key}: 공시 계산식 불일치")
        result[key] = {"base": b, "add": a, "official_discount": p, "low": lo, "high": hi}
    return result, date, idx

def read_script():
    path = SITE / "script.js"
    script = path.read_text(encoding="utf-8")
    match = re.search(r"const r = (\{.*?\n\});", script, flags=re.S)
    require(match is not None, "script.js 금리 블록 찾기 실패")
    data = json.loads(re.sub(r"\b([a-zA-Z_]\w*)\s*:", r'"\1":', match[1]))
    require(set(data)=={"base","stress","add"} and set(data["base"])==BASE_KEYS|MANUAL_BASE and set(data["stress"])==MANUAL_STRESS and set(data["add"])==set(GROUPS), "기존 스키마 불일치")
    for g in GROUPS: require(set(data["add"][g])==KEYS[g], "기존 가산금리 스키마 불일치")
    for v in [*data["base"].values(), *data["stress"].values(), *(v for group in data["add"].values() for v in group.values())]:
        require(type(v) in (int,float) and math.isfinite(v), "기존 금리 형식 오류")
    return script, match, data

def merge(old, collected, threshold):
    require(set(collected)==set(GROUPS), "수집 미완료")
    merged = copy.deepcopy(old)
    seen = {}
    for g, rows in collected.items():
        require(set(rows)==KEYS[g], "수집 행 누락")
        for key, row in rows.items():
            base = BASE[key]
            b,a = row["base"],row["add"]
            require(base not in seen or seen[base]==b, f"공통 기준금리 불일치: {base}")
            seen[base]=b
            merged["base"][base] = float(b)
            merged["add"][g][key] = float(a)
    require(set(seen)==BASE_KEYS, "기준금리 누락")
    changes=[]
    for key in sorted(BASE_KEYS):
        changes.append((f"base.{key}",old["base"][key],merged["base"][key]))
    for g in GROUPS:
        for key in sorted(KEYS[g]):
            changes.append((f"add.{g}.{key}",old["add"][g][key],merged["add"][g][key]))
    for key, before, after in changes:
        require(abs(Decimal(str(after))-Decimal(str(before))) <= threshold, f"급변동 차단 {key}: {before} → {after}")
    require(0 <= merged["base"]["primeOff"] <= merged["base"]["primeOn"] <= 10, "수동 우대금리 범위 이상")
    for g, rows in collected.items():
        for key in rows:
            result = merged["base"][BASE[key]]+merged["add"][g][key]-merged["base"]["primeOn"]
            require(0 < result <= 25, "기존 계산식 결과 이상")
    return merged, [{"key":k,"before":a,"after":b} for k,a,b in changes if a!=b]

def patch_script(script, match, merged):
    # Only replace numbers within the known groups; keep manual fields and surrounding formatting.
    block = match[1]
    for g, keys in [("base", BASE_KEYS)] + [(g, KEYS[g]) for g in GROUPS]:
        pattern = re.compile(r"(\b"+g+r"\s*:\s*\{)([^{}]*)(\})")
        def update(m):
            text = m[2]
            for key in keys:
                val = merged["base"][key] if g=="base" else merged["add"][g][key]
                text, n = re.subn(r"(\b"+key+r"\s*:\s*)-?\d+(?:\.\d+)?", lambda x: x[1]+f"{val:.2f}", text)
                require(n==1, f"스크립트 키 중복/누락: {g}.{key}")
            return m[1]+text+m[3]
        block, n = pattern.subn(update, block)
        require(n==1, f"스크립트 그룹 중복/누락: {g}")
    return script[:match.start(1)]+block+script[match.end(1):]

def atomic(path, content):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd, name=tempfile.mkstemp(dir=path.parent, prefix=".kb-rate-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as f: f.write(content)
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)
def dump(obj): return json.dumps(obj, ensure_ascii=False, indent=2, default=str)+"\n"
def config():
    c=json.loads(CONFIG.read_text(encoding="utf-8"))
    require(c["schema"]==1 and set(c["sources"])==set(GROUPS),"설정 스키마 불일치")
    require(0 < Decimal(str(c["max_change_pp"])) <= 2 and 0 <= c["max_age_days"] <= 14,"검증 한계 설정 오류")
    return c
def collect(c, timestamp, get_html=fetch):
    results, dates, details, errors = {}, {}, {}, {}
    for g in GROUPS:
        s=c["sources"][g]
        for attempt in range(1,4):
            try:
                html=get_html(s)
                rows,date,idx=parse_product(html,g,s,c["max_age_days"],timestamp)
                results[g],dates[g]=rows,date
                details[g]={"date":date,"table_index":idx,"rows":rows,"url":s["url"],"approved":s.get("approved") is True}
                break
            except Exception as e:
                errors[g]=str(e)
                # Retry transient network errors only, not mapping/robots/HTTP denials.
                transient = isinstance(e,(TimeoutError,urllib.error.URLError)) and not isinstance(e,urllib.error.HTTPError)
                if not transient or attempt==3: break
                time.sleep(2**attempt)
        if g in results: errors.pop(g,None)
    return results,dates,details,errors

def verify_approval(c):
    for g,s in c["sources"].items():
        require(s.get("approved") is True and isinstance(s.get("conditions"), list) and bool(s["conditions"]) and all(isinstance(x,str) and len(norm(x)) >= 3 for x in s["conditions"]), f"{g}: 상품 및 공시 조건 검토/승인 전")
        official(s["url"])
    require(c["sources"]["mort"].get("same_m5_confirmed") is True,"담보 혼합형/5년 주기형 동일 가산금리 확인 전")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("command", choices=["check-api","update","repair","inspect","status"])
    ap.add_argument("--product", choices=GROUPS)
    ap.add_argument("--html", type=Path, help="inspect only: local user-saved HTML, never published")
    args=ap.parse_args()
    if args.command=="status":
        print((SITE/"rate_status.json").read_text(encoding="utf-8")); return 0
    c=config()
    if args.command=="inspect":
        require(args.product is not None,"--product 지정 필요")
        p=Tables(args.html.read_text(encoding="utf-8") if args.html else fetch(c["sources"][args.product]))
        print("공시일/조건 확인용 페이지 텍스트:", " ".join(p.text)[:18000])
        for i,t in enumerate(p.tables):
            print("TABLE",i, dump(flattened(t)))
        return 0
    stamp=now()
    report={"checked_at":stamp.isoformat(timespec="seconds"),"state":"blocked","source_count":0,"expected_sources":4,"collected_fields":0,"validated_fields":0,"expected_fields":24}
    try:
        script,match,old=read_script()
        rows,dates,details,errors=collect(c,stamp)
        report.update(source_count=len(rows),products=details,errors=errors,observed_add_fields=sum(len(v) for v in rows.values()))
        require(not errors,"일부 상품 수집 실패 — 기존 금리 전체 유지")
        report["collected_fields"]=24
        require(len(set(dates.values()))==1,"상품별 공시 기준일 불일치")
        merged,changes=merge(old,rows,Decimal(str(c["max_change_pp"])))
        report.update(numeric_checks_passed=24,changes=changes,state="candidate")
        verify_approval(c)
        report.update(state="verified", validated_fields=24)
        if args.command=="check-api":
            print(dump(report)); atomic(REPORT,dump(report)); return 0
        rev=hashlib.sha256(dump(merged).encode()).hexdigest()[:16]
        prev=json.loads((SITE/"rate_status.json").read_text(encoding="utf-8"))
        require(not prev.get("disclosure_date") or next(iter(dates.values())) >= prev["disclosure_date"],"이전 공시일로 역행 차단")
        # Repeated success for same effective date and values is a no-op.
        if not changes and prev.get("rate_revision")==rev and prev.get("disclosure_date")==next(iter(dates.values())):
            report["state"]="unchanged"
        else:
            patched=patch_script(script,match,merged)
            patched,n=re.subn(r"const RATE_REVISION = '[^']+';",f"const RATE_REVISION = '{rev}';",patched)
            require(n==1,"RATE_REVISION 마커 불일치")
            # Content-versioned script URL forces clients off stale JS.
            html=(SITE/"index.html").read_text(encoding="utf-8")
            html,n=re.subn(r'src="script\.js\?v=[^"]+"',f'src="script.js?v={rev}"',html)
            require(n==1,"index.html script URL 불일치")
            history=json.loads((SITE/"rate_history.json").read_text(encoding="utf-8"))
            require(isinstance(history,list),"이력 형식 오류")
            if changes: history.append({"at":report["checked_at"],"disclosure_date":next(iter(dates.values())),"changes":changes,"previous":old,"current":merged})
            status={"state":"verified","checked_at":report["checked_at"],"disclosure_date":next(iter(dates.values())),"rate_revision":rev,"collected_fields":24,"validated_fields":24,"manual_fields":5,"verified_values":{"base":{k:merged["base"][k] for k in sorted(BASE_KEYS)},"add":merged["add"]},"sources":{g:{"url":c["sources"][g]["url"],"date":dates[g]} for g in GROUPS}}
            files={SITE/"script.js":patched,SITE/"index.html":html,SITE/"rate_history.json":dump(history),SITE/"rate_status.json":dump(status)}
            originals={p:p.read_text(encoding="utf-8") for p in files}
            try:
                for p,content in files.items(): atomic(p,content)
            except Exception:
                for p,content in originals.items(): atomic(p,content)
                raise
            report["state"]="updated"
        print(dump(report)); atomic(REPORT,dump(report)); return 0
    except Exception as e:
        report["state"]="blocked"; report["reason"]=str(e)
        atomic(REPORT,dump(report)); print(dump(report),file=sys.stderr); return 2
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as e:
        print(f"RATE GUARD: {e}",file=sys.stderr); sys.exit(2)
