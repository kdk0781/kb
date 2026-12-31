"""KB SMART RATE v1.1: fail-closed collection of public, approved disclosures."""
import argparse
import copy
import csv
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
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "interest"
CONFIG = ROOT / "kb-rate" / "rate_sources.json"
REPORT = ROOT / "kb-rate" / "last_check.json"
KST = timezone(timedelta(hours=9))
AGENT = "KB-Smart-Rate/1.1"
GROUPS = ("mort", "hf", "hug", "sgi", "office")
SOURCE_IDS = ("mort", "hf_fixed", "hf_variable", "hug_fixed", "hug_variable", "sgi_fixed", "sgi_variable", "office")
COFIX_KEYS = {"n6", "n12", "s6", "s12"}
SOURCE_KEYS = {sid: ({"m5","m5v"} | COFIX_KEYS if sid=="mort" else {"m2"} if sid.endswith("_fixed") else COFIX_KEYS) for sid in SOURCE_IDS}
SOURCE_CODES = dict(zip(SOURCE_IDS, ("LN20001160","LN20001331","LN20000026","LN20001332","LN20000064","LN20001333","LN20000041","LN20001162")))
SOURCE_COUNT = len(SOURCE_IDS)
FIELD_COUNT = 29
ROW_COUNT = 25
BASE = {"m5": "mor5", "m5v": "mor5", "m2": "mor2", "n6": "ncofix", "n12": "ncofix", "s6": "scofix", "s12": "scofix"}
BASE_KEYS = {"mor5", "mor2", "ncofix", "scofix"}
MANUAL_BASE = {"primeOn", "primeOff", "primeOffice"}
MANUAL_STRESS = {"m5_cycle", "m5_mix", "v_6_12"}
KEYS = {g: ({"m5","m5v"} if g=="mort" else set() if g=="office" else {"m2"}) | COFIX_KEYS for g in GROUPS}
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
ROBOTS_CACHE = {}
def robots_check(url):
    p = official(url)
    origin=f"https://{p.netloc}"
    if origin not in ROBOTS_CACHE:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(get(origin+"/robots.txt").splitlines())
            ROBOTS_CACHE[origin]=rp
        except urllib.error.HTTPError as e:
            if e.code in (404,410):
                rp.parse(["User-agent: *","Disallow:"])
                ROBOTS_CACHE[origin]=rp
            else: ROBOTS_CACHE[origin]=f"robots.txt 확인 실패: {e.code}"
        except Exception as e:
            ROBOTS_CACHE[origin]=f"robots.txt 확인 실패: {e}"
    require(not isinstance(ROBOTS_CACHE[origin],str), str(ROBOTS_CACHE[origin]))
    require(ROBOTS_CACHE[origin].can_fetch(AGENT,url), "robots.txt 자동 수집 불허")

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
        # Only use the public interest tab after the approved robots check.
        for role in ("tab","button","link"):
            tab = page.get_by_role(role, name="금리 및 이율", exact=True)
            if tab.count()==1 and tab.is_visible():
                tab.click(timeout=10000)
                break
        page.get_by_text("가산금리", exact=True).first.wait_for(timeout=15000)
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
    require(bool(candidates), "금리 표 후보 없음: 헤더/table_index 확인")
    result, used_rows, used_tables = {}, set(), {}
    per_row = source.get("row_table_indexes", {})
    require(isinstance(per_row,dict) and set(per_row)<=SOURCE_KEYS[g], "행별 표 번호 설정 오류")
    require(set(source["rows"]) == SOURCE_KEYS[g], "상품별 매핑 키 불일치")
    for key, aliases in source["rows"].items():
        require(isinstance(aliases,list) and aliases and all(isinstance(a,str) and a.strip() for a in aliases), "행 라벨 설정 오류")
        exact = {norm(a) for a in aliases}
        matches=[]
        for idx,rows,cols in candidates:
            if key in per_row and idx!=per_row[key]: continue
            for pos,row in enumerate(rows):
                if len(row)>max(cols.values()) and norm("".join(row[:cols["기준금리"]])) in exact:
                    matches.append((idx,pos,row,cols))
        require(len(matches)==1, f"{g}.{key}: 정확한 행 {len(matches)}개 ({aliases})")
        idx,pos,row,cols=matches[0]
        require((idx,pos) not in used_rows,"동일 공시 행 중복 매핑")
        used_rows.add((idx,pos)); used_tables[key]=idx
        b,a,p,lo,hi = [numeric(row[cols[h]]) for h in HEADERS]
        require(Decimal("0") < b <= 15 and -5 <= a <= 15 and 0 <= p <= 10 and 0 < lo <= hi <= 25, f"{g}.{key}: 공시 범위 이상")
        require(abs(b+a-p-lo) <= Decimal("0.01") and abs(b+a-hi) <= Decimal("0.01"), f"{g}.{key}: 공시 계산식 불일치")
        result[key] = {"base": b, "add": a, "official_discount": p, "low": lo, "high": hi}
    table_ref=next(iter(used_tables.values())) if len(set(used_tables.values()))==1 else used_tables
    return result, date, table_ref

def read_script():
    path = SITE / "script.js"
    script = path.read_text(encoding="utf-8")
    match = re.search(r"const r = (\{.*?\n\});", script, flags=re.S)
    require(match is not None, "script.js 금리 블록 찾기 실패")
    data = json.loads(re.sub(r"\b([a-zA-Z_]\w*)\s*:", r'"\1":', match[1]))
    require(set(data)=={"base","stress","add"} and set(data["base"])==BASE_KEYS|MANUAL_BASE and set(data["stress"])==MANUAL_STRESS and set(data["add"])==set(GROUPS), "기존 스키마 불일치")
    for g in GROUPS: require(set(data["add"][g])==KEYS[g], "기존 가산금리 스키마 불일치")
    for v in [*data["base"].values(), *data["stress"].values()]:
        require(type(v) in (int,float) and math.isfinite(v), "기존 금리 형식 오류")
    for g,values in data["add"].items():
        for key,v in values.items():
            require((v is None and (g=="office" or (g=="mort" and key=="m5v"))) or (type(v) in (int,float) and math.isfinite(v)), "기존 가산금리 형식 오류")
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
        if before is not None:
            require(abs(Decimal(str(after))-Decimal(str(before))) <= threshold, f"급변동 차단 {key}: {before} → {after}")
    require(0 <= merged["base"]["primeOff"] <= merged["base"]["primeOn"] <= 10 and merged["base"]["primeOffice"] == 0.9, "수동 우대금리 범위/오피스텔 고정값 이상")
    for g, rows in collected.items():
        for key in rows:
            result = merged["base"][BASE[key]]+merged["add"][g][key]-merged["base"]["primeOffice" if g=="office" else "primeOn"]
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
                text, n = re.subn(r"(\b"+key+r"\s*:\s*)(?:null|-?\d+(?:\.\d+)?)", lambda x: x[1]+f"{val:.2f}", text)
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
    require(c["schema"]==2 and set(c["sources"])==set(SOURCE_IDS),"설정 스키마 불일치")
    require(0 < Decimal(str(c["max_change_pp"])) <= 2 and 0 <= c["max_age_days"] <= 14,"검증 한계 설정 오류")
    for sid,src in c["sources"].items():
        parsed=official(src["url"])
        require(parse_qs(parsed.query).get("prcode")==[SOURCE_CODES[sid]] and src["product_code"]==SOURCE_CODES[sid],"상품 코드 불일치")
        require(src["group"]==sid.split("_")[0] and set(src["rows"])==SOURCE_KEYS[sid],"소스 매핑 불일치")
    return c

def group_rows(c, raw):
    results={g:{} for g in GROUPS}
    for sid,rows in raw.items():
        g=c["sources"][sid]["group"]
        require(not (set(results[g]) & set(rows)), "소스 간 중복 매핑")
        results[g].update(rows)
    return results

def collect(c, timestamp, get_html=fetch):
    raw, dates, details, errors = {}, {}, {}, {}
    ROBOTS_CACHE.clear()
    for sid in SOURCE_IDS:
        src=c["sources"][sid]
        for attempt in range(1,4):
            try:
                html=get_html(src)
                rows,date,idx=parse_product(html,sid,src,c["max_age_days"],timestamp)
                raw[sid],dates[sid]=rows,date
                details[sid]={"date":date,"table_index":idx,"rows":rows,"url":src["url"],"product_code":src["product_code"],"approved":src.get("approved") is True}
                break
            except Exception as e:
                errors[sid]=str(e)
                transient = isinstance(e,(TimeoutError,urllib.error.URLError)) and not isinstance(e,urllib.error.HTTPError)
                if not transient or attempt==3: break
                time.sleep(2**attempt)
        if sid in raw: errors.pop(sid,None)
    return group_rows(c,raw),dates,details,errors

def verify_approval(c):
    for sid,src in c["sources"].items():
        require(src.get("approved") is True and isinstance(src.get("conditions"), list) and bool(src["conditions"]) and all(isinstance(x,str) and len(norm(x)) >= 3 for x in src["conditions"]), f"{sid}: 상품 및 공시 조건 검토/승인 전")

def local_html(c, timestamp, folder):
    # Human-saved public HTML only; no network access or browser automation.
    raw,dates,details,errors={},{},{},{}
    for sid,src in c["sources"].items():
        file=folder/(sid+".html")
        try:
            require(file.is_file() and file.stat().st_size<=5_000_000,f"{sid}.html 파일 누락/크기 오류")
            rows,date,idx=parse_product(file.read_text(encoding="utf-8-sig"),sid,src,c["max_age_days"],timestamp)
            raw[sid]=rows; dates[sid]=date
            details[sid]={"date":date,"table_index":idx,"rows":rows,"product_code":src["product_code"],"url":src["url"],"input_sha256":hashlib.sha256(file.read_bytes()).hexdigest()}
        except Exception as e: errors[sid]=str(e)
    return group_rows(c,raw),dates,details,errors

CSV_COLUMNS=("source","product_code","row","disclosure_date","basis_rate","spread_rate","official_discount","lowest_rate","highest_rate","conditions_confirmed")
def make_template(c,path):
    require(not path.exists(), "기존 CSV 덮어쓰기 방지")
    with path.open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(CSV_COLUMNS)
        for sid,src in c["sources"].items():
            for key in src["rows"]:
                w.writerow([sid,src["product_code"],key,"","","","","","",""])
def read_csv(c,timestamp,path):
    require(path.is_file() and path.stat().st_size<=1_000_000,"CSV 누락/크기 오류")
    raw,dates,details={sid:{} for sid in SOURCE_IDS},{},{}
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames==list(CSV_COLUMNS),"CSV 헤더 불일치")
        for line,row in enumerate(reader,2):
            sid=row["source"]
            require(sid in c["sources"] and row["product_code"]==SOURCE_CODES[sid],f"CSV {line}: 상품 코드 오류")
            key=row["row"]
            require(key in SOURCE_KEYS[sid] and key not in raw[sid],f"CSV {line}: 행 중복/오류")
            require(row["conditions_confirmed"].strip().upper()=="YES",f"CSV {line}: 공식 상품/조건 확인 필요")
            try: date=datetime.strptime(row["disclosure_date"],"%Y-%m-%d").date()
            except ValueError: raise GuardError(f"CSV {line}: 공시일 형식 오류")
            require(0 <= (timestamp.date()-date).days <= c["max_age_days"],f"CSV {line}: 공시일 오류")
            require(sid not in dates or dates[sid]==date.isoformat(),f"CSV {line}: 상품 공시일 불일치")
            dates[sid]=date.isoformat()
            b,a,p,lo,hi=[numeric(row[k]) for k in CSV_COLUMNS[4:9]]
            require(0 < b <= 15 and -5 <= a <= 15 and 0 <= p <= 10 and 0 < lo <= hi <= 25,f"CSV {line}: 공시 범위 이상")
            require(abs(b+a-p-lo)<=Decimal(".01") and abs(b+a-hi)<=Decimal(".01"),f"CSV {line}: 공시 계산식 오류")
            raw[sid][key]={"base":b,"add":a,"official_discount":p,"low":lo,"high":hi}
    for sid,rows in raw.items():
        require(set(rows)==SOURCE_KEYS[sid],f"{sid}: CSV 필수 행 누락")
        details[sid]={"date":dates[sid],"rows":rows,"product_code":SOURCE_CODES[sid],"url":c["sources"][sid]["url"]}
    return group_rows(c,raw),dates,details,{}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("command", choices=["check-api","update","repair","inspect","status","check-local","apply-local","check-csv","apply-csv","template"])
    ap.add_argument("--product", choices=SOURCE_IDS)
    ap.add_argument("--input", type=Path, help="local HTML folder or CSV")
    ap.add_argument("--confirm-manual",action="store_true",help="explicitly accept user-transcribed source")
    ap.add_argument("--refresh-verified-time",action="store_true",help="manual CSV publication: refresh status only, at most once per displayed KST minute")
    ap.add_argument("--html", type=Path, help="inspect only: local user-saved HTML, never published")
    args=ap.parse_args()
    require(not args.refresh_verified_time or (args.command=="apply-csv" and args.confirm_manual),"검증 시각 갱신은 확인된 CSV 적용에서만 허용")
    if args.command=="status":
        print((SITE/"rate_status.json").read_text(encoding="utf-8")); return 0
    c=config()
    if args.command=="template":
        make_template(c,args.input or Path("kb-rate-input.csv")); return 0
    if args.command=="inspect":
        require(args.product is not None,"--product 지정 필요")
        p=Tables(args.html.read_text(encoding="utf-8") if args.html else fetch(c["sources"][args.product]))
        print("공시일/조건 확인용 페이지 텍스트:", " ".join(p.text)[:18000])
        for i,t in enumerate(p.tables):
            print("TABLE",i, dump(flattened(t)))
        return 0
    stamp=now()
    report={"checked_at":stamp.isoformat(timespec="seconds"),"state":"blocked","source_count":0,"expected_sources":SOURCE_COUNT,"collected_fields":0,"validated_fields":0,"expected_fields":FIELD_COUNT}
    try:
        script,match,old=read_script()
        mode="online"
        if args.command.endswith("-local"):
            mode="manual_html"; require(args.input is not None and args.input.is_dir(),"--input HTML 폴더 지정")
            rows,dates,details,errors=local_html(c,stamp,args.input)
        elif args.command.endswith("-csv"):
            mode="manual_csv"; require(args.input is not None,"--input CSV 지정")
            rows,dates,details,errors=read_csv(c,stamp,args.input)
        else: rows,dates,details,errors=collect(c,stamp)
        report["source_mode"]=mode
        report.update(source_count=len(details),products=details,errors=errors,observed_add_fields=sum(len(v) for v in rows.values()))
        require(not errors,"일부 상품 수집 실패 — 기존 금리 전체 유지")
        require(len(details)==SOURCE_COUNT and sum(len(v) for v in rows.values())==ROW_COUNT,"소스/금리 행 수 불일치")
        report["collected_fields"]=FIELD_COUNT
        require(len(set(dates.values()))==1,"상품별 공시 기준일 불일치")
        merged,changes=merge(old,rows,Decimal(str(c["max_change_pp"])))
        report.update(numeric_checks_passed=FIELD_COUNT,changes=changes,state="candidate")
        if mode in ("online","manual_html"): verify_approval(c)
        if mode!="online" and args.command.startswith("apply"): require(args.confirm_manual,"수동 입력 확인 플래그 필요")
        report.update(state="verified" if mode=="online" else "manual_validated", validated_fields=FIELD_COUNT if mode=="online" else 0, manual_validated_fields=FIELD_COUNT if mode!="online" else 0)
        if args.command.startswith("check"):
            print(dump(report)); atomic(REPORT,dump(report)); return 0
        rev=hashlib.sha256(dump(merged).encode()).hexdigest()[:16]
        prev=json.loads((SITE/"rate_status.json").read_text(encoding="utf-8"))
        require(not prev.get("disclosure_date") or next(iter(dates.values())) >= prev["disclosure_date"],"이전 공시일로 역행 차단")
        observations={sid:{key:str(row["official_discount"]) for key,row in detail["rows"].items()} for sid,detail in details.items()}
        # Same effective date, values and observations: never rewrite rate data or history.
        if not changes and prev.get("rate_revision")==rev and prev.get("disclosure_date")==next(iter(dates.values())) and prev.get("source_mode")==mode and prev.get("official_discount_observations")==observations:
            report["state"]="unchanged"
            if args.refresh_verified_time:
                # Verify that the old published status is itself coherent before a timestamp-only write.
                expected={"base":{k:merged["base"][k] for k in sorted(BASE_KEYS)},"add":merged["add"]}
                require(prev.get("state")=="manual_validated" and prev.get("manual_validated_fields")==FIELD_COUNT
                        and prev.get("validated_fields")==0 and prev.get("verified_values")==expected,"기존 검증 상태 불일치 — 시각만 갱신할 수 없음")
                prior=datetime.fromisoformat(prev["checked_at"])
                require(prior.tzinfo is not None,"기존 검증 시각 시간대 오류")
                # Site displays KST minutes. No duplicate commit within the same visible minute;
                # never move the published verification time backwards.
                if stamp.astimezone(KST).replace(second=0,microsecond=0)>prior.astimezone(KST).replace(second=0,microsecond=0):
                    status=copy.deepcopy(prev)
                    status["checked_at"]=report["checked_at"]
                    atomic(SITE/"rate_status.json",dump(status))
                    report["state"]="verification_refreshed"
                report["published_checked_at"]=report["checked_at"] if report["state"]=="verification_refreshed" else prev["checked_at"]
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
            if changes: history.append({"at":report["checked_at"],"disclosure_date":next(iter(dates.values())),"changes":changes,"source_mode":mode,"previous":old,"current":merged})
            status={"state":"verified" if mode=="online" else "manual_validated","source_mode":mode,"checked_at":report["checked_at"],"disclosure_date":next(iter(dates.values())),"rate_revision":rev,"collected_fields":FIELD_COUNT,"validated_fields":FIELD_COUNT if mode=="online" else 0,"manual_validated_fields":FIELD_COUNT if mode!="online" else 0,"expected_fields":FIELD_COUNT,"manual_fields":6,"official_discount_observations":observations,"verified_values":{"base":{k:merged["base"][k] for k in sorted(BASE_KEYS)},"add":merged["add"]},"sources":{g:{"url":c["sources"][g]["url"],"date":dates[g]} for g in SOURCE_IDS}}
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
