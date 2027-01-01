"""v1.6.2 SMART VISION GRID: user-confirmed public disclosures."""
import copy
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs
import hybrid as h
import update as u

FOLDER=u.ROOT/"kb-rate"/"inputs"
DRAFT=FOLDER/"assist_draft.json"
CSV=FOLDER/"assist-preview.csv"
REPORT=FOLDER/"assist_last_check.json"
LOCK=FOLDER/"assist.lock"
VERSION=1
# Explicit date labels or explicit suffix only. No guessing from today's date or unrelated footer.
DATE=r"(\d{4})\s*[.년/\-]\s*(\d{1,2})\s*[.월/\-]\s*(\d{1,2})\s*(?:일|\.)?"
COMPACT=r"(\d{4})(\d{2})(\d{2})"
MARKER=r"(?:금리\s*기준일(?:자)?|공시\s*기준일(?:자)?|기준일(?:자)?|공시일(?:자)?)"
PATTERNS=[MARKER+r"\s*[:：]?\s*"+date+r"(?!\d)" for date in (DATE,COMPACT)]
PATTERNS += [date+r"\s*(?:현재|기준(?:일자)?)(?![가-힣])" for date in (DATE,COMPACT)]
KEY_LABELS={"mor5":"금융채 5년","mor2":"금융채 2년","ncofix":"신규 COFIX","scofix":"신잔액 COFIX",
            "m5":"금융채 5년 혼합형","m5v":"금융채 5년 변동형","m2":"금융채 2년 고정형",
            "n6":"신규 COFIX 6개월","n12":"신규 COFIX 12개월","s6":"신잔액 COFIX 6개월","s12":"신잔액 COFIX 12개월"}
GROUP_LABELS={"mort":"주택담보","hf":"전세 HF","hug":"전세 HUG","sgi":"전세 SGI","office":"오피스텔"}
def sig(c):
    return hashlib.sha256(json.dumps(c,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def clean_text(text):
    u.require(isinstance(text,str) and len(text)<=100000,"복사 텍스트 크기 초과")
    return text.replace("\r\n","\n").replace("\r","\n").replace("\u200b","").replace("\u00a0"," ").strip()
def explicit_date(text):
    dates=set()
    for pat in PATTERNS:
        for m in re.finditer(pat,text):
            try: dates.add(datetime(*map(int,m.groups())).date().isoformat())
            except ValueError: raise u.GuardError("복사된 공시일 형식 오류")
    u.require(len(dates)<=1,"서로 다른 공시일이 포함되어 있습니다")
    return next(iter(dates),None)
def check_date(value,c,stamp):
    d=h.normalize_date(value)
    u.require(0<=(stamp.date()-d).days<=c["max_age_days"],"공시일 오래됨/미래 날짜")
    return d.isoformat()
def check_url(c,sid,url):
    url=h.copied_url(sid,url)
    expected=parse_qs(u.official(c["sources"][sid]["url"]).query)
    actual=parse_qs(u.official(url).query)
    u.require(actual.get("page")==expected.get("page"),"공식 페이지 코드 불일치")
    # Store only canonical public source URL, not any extra copied query/session arguments.
    return c["sources"][sid]["url"]
def table_candidate(text):
    norms=u.norm(text)
    return all(any(u.norm(a) in norms for a in aliases) for aliases in h.HEADER_ALIASES.values())
def classify(text):
    """Only recognize expected public URL, labeled date or full five-column rate table."""
    if not isinstance(text,str) or len(text)>100000:return "ignore",None
    text=clean_text(text)
    if not text:return "ignore",None
    if re.fullmatch(r"https://obank\.kbstar\.com/quics\?[^\s]+",text,re.I):
        return "url",text
    if table_candidate(text):
        return "table",text
    if len(text)<=100 and any(re.fullmatch(pat,text.strip("()[] ")) for pat in PATTERNS):
        return "date",explicit_date(text)
    return "ignore",None

def parse_record(c,sid,text,url,manual_date,confirmed,first_variable=False,stamp=None):
    stamp=stamp or u.now()
    u.require(sid in u.SOURCE_IDS,"상품 ID 오류")
    u.require(confirmed is True,"공식 페이지 상품/조건/공시일을 직접 확인하세요")
    source_url=check_url(c,sid,url)
    text=clean_text(text)
    u.require(table_candidate(text),"금리표 헤더 5개 필요")
    # Explicit foreign product codes and clear foreign product heading cannot be treated as selected source.
    codes=set(re.findall(r"(?i)\bLN\d{8}\b",text))
    u.require(not codes or codes=={u.SOURCE_CODES[sid]},"복사한 상품 코드 불일치")
    wanted=u.norm(c["sources"][sid]["product"])
    other={u.norm(s["product"]) for s in c["sources"].values()}-{wanted}
    headings={u.norm(line) for line in text.splitlines() if len(line.strip())<=80}
    u.require(not headings.intersection(other),"복사한 상품 제목 불일치")
    auto=explicit_date(text)
    supplied=check_date(manual_date,c,stamp) if manual_date.strip() else None
    u.require(not auto or not supplied or auto==supplied,"복사된 공시일과 입력 날짜 불일치")
    date=auto or supplied
    u.require(date is not None,"공시일 누락 — 표와 함께 복사하거나 직접 입력하세요")
    date=check_date(date,c,stamp)
    # A date-only line may sit between a mortgage heading and its table.
    # It has already been checked above; remove only explicit standalone date markers.
    parse_text="\n".join(line for line in text.splitlines()
                          if not any(re.fullmatch(pat,line.strip(" ()[]")) for pat in PATTERNS))
    rows=h.parse_text(c,sid,parse_text,source_url,date,True,stamp,first_variable_confirmed=first_variable)
    rec={"url":source_url,"date":date,"date_source":"copied_table" if auto else "user_confirmed",
         "confirmed_at":stamp.isoformat(timespec="seconds"),"rows":rows}
    validate_record(c,sid,rec,stamp)
    return rec

def validate_record(c,sid,rec,stamp=None):
    stamp=stamp or u.now()
    u.require(sid in u.SOURCE_IDS and isinstance(rec,dict),"저장된 상품 오류")
    check_url(c,sid,rec["url"])
    u.require(rec["url"]==c["sources"][sid]["url"],"저장 URL 불일치")
    date=check_date(rec["date"],c,stamp)
    u.require(rec["date_source"] in ("copied_table","user_confirmed"),"날짜 출처 오류")
    confirmed=datetime.fromisoformat(rec["confirmed_at"])
    u.require(confirmed.tzinfo is not None and 0<=(stamp-confirmed).total_seconds()+1,"저장 확인 시각 오류")
    u.require(rec.get("capture_method","legacy_manual") in ("legacy_manual","vision_user_confirmed","manual_text","previous_reconfirmed"),"수집 방식 오류")
    rows=rec["rows"]
    u.require(isinstance(rows,list) and len(rows)==len(u.SOURCE_KEYS[sid]),"상품 금리 행 수 오류")
    keys=set()
    for row in rows:
        u.require(set(row)==set(u.CSV_COLUMNS) and row["source"]==sid and row["product_code"]==u.SOURCE_CODES[sid] and
                  row["disclosure_date"]==date and row["conditions_confirmed"]=="YES","저장된 상품/공시일 오류")
        key=row["row"]
        u.require(key in u.SOURCE_KEYS[sid] and key not in keys,"중복/미확인 행")
        keys.add(key)
        b,a,d,lo,hi=[u.numeric(row[k]) for k in u.CSV_COLUMNS[4:9]]
        u.require(0<b<=15 and -5<=a<=15 and 0<=d<=10 and 0<lo<=hi<=25,"금리 범위 오류")
        u.require(abs(b+a-d-lo)<=u.Decimal(".01") and abs(b+a-hi)<=u.Decimal(".01"),"금리 산식 오류")
    return rec

def check_set(c,records,stamp=None):
    stamp=stamp or u.now()
    bases={}; dates=set()
    for sid,rec in records.items():
        validate_record(c,sid,rec,stamp)
        dates.add(rec["date"])
        for row in rec["rows"]:
            key=u.BASE[row["row"]];value=u.numeric(row["basis_rate"])
            u.require(key not in bases or bases[key]==value,f"공통 기준금리 불일치: {KEY_LABELS[key]}")
            bases[key]=value
    u.require(len(dates)<=1,"상품별 공시일 불일치 — 새로운 공시일이면 새 작업을 시작하세요")
    prev=json.loads((u.SITE/"rate_status.json").read_text(encoding="utf-8"))
    u.require(not dates or not prev.get("disclosure_date") or next(iter(dates))>=prev["disclosure_date"],"기존 사이트 공시일보다 오래된 자료")
    return bases,next(iter(dates),None)

class Draft:
    def __init__(self,c,path=None):
        self.c=c;self.path=Path(path or DRAFT);self.records={}
    def load(self):
        if not self.path.exists():return
        u.require(self.path.stat().st_size<=500000,"저장 작업 크기 오류")
        data=json.loads(self.path.read_text(encoding="utf-8"))
        u.require(data["version"]==VERSION and data["config_signature"]==sig(self.c),"설정 변경 — 저장 작업 다시 확인 필요")
        records=data["records"]
        u.require(isinstance(records,dict),"저장 작업 형식 오류")
        check_set(self.c,records);self.records=records
    def save_records(self,records):
        u.atomic(self.path,u.dump({"version":VERSION,"config_signature":sig(self.c),"records":records}))
        self.records=records
    def add(self,sid,rec):
        proposed=copy.deepcopy(self.records);proposed[sid]=copy.deepcopy(rec)
        check_set(self.c,proposed);self.save_records(proposed)
    def remove(self,sid):
        proposed=copy.deepcopy(self.records);proposed.pop(sid,None)
        check_set(self.c,proposed);self.save_records(proposed)
    def reset(self):
        self.save_records({})
    def progress(self):
        return len(self.records),sum(len(x["rows"]) for x in self.records.values())
    def next(self):
        return next((sid for sid in u.SOURCE_IDS if sid not in self.records),None)
    def csv(self,path=None):
        path=Path(path or CSV)
        check_set(self.c,self.records)
        u.require(set(self.records)==set(u.SOURCE_IDS),"8개 상품 모두 등록해야 합니다")
        h.make_csv({k:v["rows"] for k,v in self.records.items()},path)
        return path

def comparison(c,records,old=None):
    bases,date=check_set(c,records)
    old=u.read_script()[2] if old is None else old
    collected={c["sources"][sid]["group"]+"."+r["row"]:u.numeric(r["spread_rate"])
               for sid,rec in records.items() for r in rec["rows"]}
    result=[]
    def append(key,label,before,after):
        before=u.Decimal(str(before)) if before is not None else None
        change=after-before if None not in (before,after) else None
        state="대기" if after is None else "신규" if before is None else "급변동" if abs(change)>u.Decimal(str(c["max_change_pp"])) else "변경" if change else "동일"
        result.append({"key":key,"label":label,"before":before,"after":after,"delta":change,"state":state})
    for k in ("mor5","mor2","ncofix","scofix"):append("base."+k,"기준 · "+KEY_LABELS[k],old["base"][k],bases.get(k))
    for g in u.GROUPS:
        for k in ("m5","m5v","m2","n6","n12","s6","s12"):
            if k in u.KEYS[g]:append("add."+g+"."+k,GROUP_LABELS[g]+" · "+KEY_LABELS[k],old["add"][g][k],collected.get(g+"."+k))
    return result

def preview(draft,path=None,report_path=None):
    report_path=Path(report_path or REPORT)
    count,rows=draft.progress()
    report={"version":"1.6.2","source_mode":"manual_csv","state":"blocked",
            "source_count":count,"expected_sources":8,"observed_add_fields":rows,
            "checked_at":u.now().isoformat(timespec="seconds"),"expected_fields":29,
            "manual_validated_fields":0,"official_online_validated_fields":0,
            "source_confirmed_at":{sid:record["confirmed_at"] for sid,record in draft.records.items()},
            "source_capture_methods":{sid:record.get("capture_method","legacy_manual") for sid,record in draft.records.items()}}
    try:
        path=draft.csv(path)
        result=h.preflight(path)
        report.update(result,state="manual_validated",comparison=comparison(draft.c,draft.records))
        u.atomic(report_path,u.dump(report))
        return path,report
    except Exception as e:
        report.update(state="blocked",manual_validated_fields=0,reason=str(e))
        u.atomic(report_path,u.dump(report))
        raise
