"""v1.2.1 Human-provided public rate table import. No automated KB page access."""
import csv, re, io, json, hashlib, sys, argparse
from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit,parse_qs
import update as u

LABELS={"mort":"주택담보", "hf_fixed":"HF 고정형", "hf_variable":"HF 변동형",
        "hug_fixed":"HUG 고정형", "hug_variable":"HUG 변동형",
        "sgi_fixed":"SGI 고정형", "sgi_variable":"SGI 변동형","office":"오피스텔"}
HEADER_ALIASES={"기준금리":("기준금리",),"가산금리":("가산금리",),"우대금리":("우대금리","최대우대금리"),
                "최저금리":("최저금리","최저적용금리"),"최고금리":("최고금리","최고적용금리")}
NUM=r"[-+]?\d{1,2}(?:\.\d{1,2})?\s*[%％]?"
def fuzzy_space(s):
    return r"\s*".join(re.escape(c) for c in re.sub(r"\s+","",s))
def copied_url(sid,url):
    p=u.official(url.strip())
    q=parse_qs(p.query)
    u.require(p.hostname=="obank.kbstar.com" and p.path=="/quics" and q.get("prcode")==[u.SOURCE_CODES[sid]],"주소창 상품 코드가 선택 상품과 다릅니다.")
    return url.strip()
def normalize_date(value):
    value=value.strip()
    if re.fullmatch(r"\d{8}",value):
        value=f"{value[:4]}-{value[4:6]}-{value[6:]}"
    u.require(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",value)),"공시일은 YYYY-MM-DD 또는 YYYYMMDD 형식으로 입력하세요.")
    try: return datetime.strptime(value,"%Y-%m-%d").date()
    except ValueError: raise u.GuardError("유효하지 않은 공시일입니다.")

def mortgage_title(prefix):
    # Header must immediately follow a recognizable title, not merely a keyword elsewhere.
    lines=[line.strip() for line in prefix.splitlines() if line.strip()]
    # Official KB text can place a date and a "대출금리표" caption below its title.
    while lines and (u.norm(lines[-1]) in ("대출금리표","금리표","대출금리") or
        re.fullmatch(r"(?:금리\s*기준일(?:자)?|공시\s*기준일(?:자)?|기준일(?:자)?|공시일(?:자)?)\s*[:：]?\s*\d{4}\s*[.년/\-]\s*\d{1,2}\s*[.월/\-]\s*\d{1,2}\s*(?:일|\.)?\s*(?:\(\s*연이율\s*,\s*[%％]\s*\))?",lines[-1])):
        lines.pop()
    if len(lines)>1 and re.fullmatch(r"\([^()]{1,45}\)",lines[-1]):
        suffix=lines.pop();lines[-1]+=" "+suffix
    if not lines:return None
    m=re.fullmatch(r"KB\s*주택담보대출\s*[_\-]?\s*(혼합|변동|주기)(?:형)?(?:\s*\([^()\n]*\))?",lines[-1],re.I)
    if not m:return None
    return "m5" if m.group(1)=="혼합" else "m5v"

def parse_text(c,sid,text,url,date,confirmed,stamp=None,first_variable_confirmed=False):
    """Strict row labels + five explicitly ordered columns. Never infer missing values."""
    stamp=stamp or u.now()
    u.require(sid in u.SOURCE_IDS,"상품 ID 오류")
    copied_url(sid,url)
    u.require(confirmed is True,"공식 상품/조건/날짜 대조 확인 필요")
    u.require(isinstance(text,str) and 0<len(text)<=100000,"복사한 텍스트 누락/크기 오류")
    date=normalize_date(date)
    u.require(0<=(stamp.date()-date).days<=c["max_age_days"],"공시일 오래됨/미래 날짜")
    text=text.replace("\r\n","\n").replace("\r","\n").replace("\u200b","").replace("\u00a0"," ")
    # If a disclosure date is copied, it must agree with the individually confirmed date.
    dates=re.findall(r"(?:금리기준일|기준일자|기준일)\s*[:：]?\s*(\d{4})\s*[.년/\-]\s*(\d{1,2})\s*[.월/\-]\s*(\d{1,2})",text)
    u.require(all(datetime(int(y),int(m),int(d)).date()==date for y,m,d in dates),"복사된 공시일과 입력 공시일 불일치")
    # Exact header sequence. Supports horizontal/vertical cells and min/max swapped.
    patterns={h:"(?:"+"|".join(fuzzy_space(a) for a in sorted(aliases,key=len,reverse=True))+")" for h,aliases in HEADER_ALIASES.items()}
    orders=[u.HEADERS,(*u.HEADERS[:3],"최고금리","최저금리")]
    headers=[]
    sep=r"\s+"
    for order in orders:
        pattern=sep.join(patterns[h] for h in order)
        headers.extend((m.start(),m.end(),order) for m in re.finditer(pattern,text,re.I))
    headers.sort()
    u.require(bool(headers),"금리 표 헤더 5개를 포함해 다시 복사하세요.")
    source=c["sources"][sid]; result={}
    roles=[mortgage_title(text[headers[i-1][1] if i else 0:start]) if sid=="mort" else None for i,(start,_,_) in enumerate(headers)]
    # The user's pasted format omits the first heading. Explicit human confirmation
    # may classify only that first of exactly two blocks, with a recognized mixed second.
    if first_variable_confirmed:
        u.require(sid=="mort" and len(headers)==2 and roles[0] in (None,"m5v") and roles[1]=="m5",
                  "첫 표 변동형 확인은 변동형/제목 없는 첫 표와 명시적 혼합형 두 번째 표일 때만 사용하세요.")
        roles[0]="m5v"
    for i,(_,end,order) in enumerate(headers):
        block=text[end:headers[i+1][0] if i+1<len(headers) else len(text)]
        block_keys=set()
        role=roles[i]
        # Only full rows with a known label, 5 values, and a line boundary.
        if sid=="mort" and role is None and re.search(r"(?m)^[ \t]*금융채\s*5\s*년[ \t]+\d",block):
            raise u.GuardError("금융채5년 표 유형 미확인: 상품 제목까지 복사하거나 첫 표 변동형 직접 확인 항목을 선택하세요.")
        for key,aliases in source["rows"].items():
            aliases=list(aliases)
            if sid=="mort" and role==key:aliases += ["금융채5년","금융채60개월"]
            label="(?:"+"|".join(fuzzy_space(a) for a in sorted(aliases,key=len,reverse=True))+")"
            pattern=r"(?m)^[ \t]*"+label+sep+sep.join("("+NUM+")" for _ in range(5))+r"[ \t]*(?=\n|$)"
            for m in re.finditer(pattern,block,re.I):
                if sid=="mort" and role:
                    u.require(key==role or (role=="m5v" and key in u.COFIX_KEYS),"표 제목과 금리 행 유형 불일치")
                block_keys.add(key)
                u.require(key not in result,f"{sid}.{key}: 중복 행, 표 하나만 복사하세요.")
                values=dict(zip(order,[u.numeric(v.strip().removeprefix("+")) for v in m.groups()]))
                b,a,p,lo,hi=[values[h] for h in u.HEADERS]
                u.require(0<b<=15 and -5<=a<=15 and 0<=p<=10 and 0<lo<=hi<=25,f"{key}: 범위 오류")
                u.require(abs(b+a-p-lo)<=u.Decimal(".01") and abs(b+a-hi)<=u.Decimal(".01"),f"{key}: 최저/최고금리 계산 오류")
                result[key]={"source":sid,"product_code":u.SOURCE_CODES[sid],"row":key,"disclosure_date":date.isoformat(),
                             **dict(zip(u.CSV_COLUMNS[4:9],[str(v) for v in (b,a,p,lo,hi)])),"conditions_confirmed":"YES"}
        if sid=="mort" and role=="m5v" and first_variable_confirmed and i==0:
            u.require(block_keys==({"m5v"}|u.COFIX_KEYS),"첫 표는 금융채5년과 COFIX 4개 행을 모두 포함해야 합니다.")
    u.require(set(result)==u.SOURCE_KEYS[sid],f"{sid}: 미확인 행 {', '.join(sorted(u.SOURCE_KEYS[sid]-set(result)))}. 정확한 라벨/헤더로 복사하거나 기존 CSV 입력을 사용하세요.")
    return [result[k] for k in source["rows"]]
def make_csv(entries,path):
    u.require(set(entries)==set(u.SOURCE_IDS),"8개 상품 모두 확인해야 합니다.")
    out=io.StringIO(newline="")
    w=csv.DictWriter(out,fieldnames=u.CSV_COLUMNS);w.writeheader()
    for sid in u.SOURCE_IDS: w.writerows(entries[sid])
    u.atomic(path,"\ufeff"+out.getvalue())
def preflight(path):
    c=u.config(); old=u.read_script()[2]
    rows,dates,details,_=u.read_csv(c,u.now(),Path(path))
    u.require(len(set(dates.values()))==1,"상품별 공시일 불일치")
    date=next(iter(dates.values()))
    previous=json.loads((u.SITE/"rate_status.json").read_text(encoding="utf-8"))
    u.require(not previous.get("disclosure_date") or date>=previous["disclosure_date"],"공시일 역행 차단")
    merged,changes=u.merge(old,rows,u.Decimal(str(c["max_change_pp"])))
    return {"manual_validated_fields":29,"official_online_validated_fields":0,"date":date,"changes":changes,"official_discount_observations":sum(len(x["rows"]) for x in details.values())}
def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def snapshot(path):
    return {"csv":digest(path),"site":{n:digest(u.SITE/n) for n in ("script.js","index.html","rate_status.json","rate_history.json")}}
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("command",choices=["check"]);ap.add_argument("csv",type=Path);a=ap.parse_args()
    try: print(u.dump(preflight(a.csv)))
    except Exception as e: print("RATE GUARD:",e,file=sys.stderr);sys.exit(2)
