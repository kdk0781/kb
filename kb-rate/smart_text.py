"""Extract only complete public rate tables from text explicitly copied by the user.
No browser input simulation, scraping, network access, or clipboard modification.
"""
import re
import assist as a
import hybrid as h
import update as u

NUM=r"[-+]?\d{1,2}\.\d{2}\s*[%％]?"
CAPTION=re.compile(r"^(?:대출금리표|금리표|대출금리)$")
def headers(text):
    patterns={k:"(?:"+"|".join(h.fuzzy_space(x) for x in sorted(v,key=len,reverse=True))+")" for k,v in h.HEADER_ALIASES.items()}
    found=[]
    for order in (tuple(u.HEADERS),(*u.HEADERS[:3],"최고금리","최저금리")):
        p=r"\s+".join(patterns[k] for k in order)
        found.extend((m.start(),m.end(),order) for m in re.finditer(p,text,re.I))
    return sorted(found)

def title_context(prefix):
    """Bounded local metadata only. No inference from a distant page title."""
    lines=[x.strip() for x in prefix.splitlines() if x.strip()][-7:]
    meta=[]
    while lines:
        line=lines[-1]
        if CAPTION.fullmatch(u.norm(line)) or (
                a.explicit_date(line) and re.fullmatch(r"(?:금리\s*기준일(?:자)?|공시\s*기준일(?:자)?|기준일(?:자)?|공시일(?:자)?)\s*[:：]?.{1,48}",line)):
            meta.insert(0,lines.pop())
        else:break
    if lines and re.fullmatch(r"\([^()]{1,45}\)",lines[-1]) and len(lines)>1:
        suffix=lines.pop();lines[-1]+=" "+suffix
    title=lines[-1] if lines else ""
    # only dates from adjacent metadata; no page footer/other dates
    dates={a.explicit_date(x) for x in meta if a.explicit_date(x)}
    u.require(len(dates)<=1,"표 주변 공시일 상충")
    return h.mortgage_title(title),next(iter(dates),None)

def extract(c,sid,text):
    """Returns clean canonical table and date, or raises. Never changes site or draft."""
    text=a.clean_text(text)
    codes={x.upper() for x in re.findall(r"(?i)\bLN\d{8}\b",text)}
    u.require(not codes or codes=={u.SOURCE_CODES[sid]},"복사한 상품 코드 불일치")
    wanted=u.norm(c["sources"][sid]["product"])
    other={u.norm(s["product"]) for s in c["sources"].values()}-{wanted}
    headings={u.norm(line) for line in text.splitlines() if len(line.strip())<=80}
    u.require(not headings.intersection(other),"복사한 상품 제목 불일치")
    found=headers(text)
    u.require(len(found)==(2 if sid=="mort" else 1),"금리표 헤더 수 불일치 — 해당 상품 표만 복사하세요")
    labels={u.norm(x):k for k,ls in c["sources"][sid]["rows"].items() for x in ls}
    if sid=="mort":labels.update({"금융채5년":"bond5","금융채60개월":"bond5","금융채6개월":"ignore6","금융채12개월":"ignore12","금융채1년":"ignore12"})
    # KB still displays discontinued balance COFIX rows in some variable products.
    # These are NOT new-balance COFIX, and have no website mapping. Read and
    # validate them so they do not interrupt the four required rows.
    optional=set()
    if sid!="mort" and u.SOURCE_KEYS[sid]==u.COFIX_KEYS:
        for months in (6,12):
            key=f"legacy_balance_{months}"
            optional.add(key)
            for name in (f"잔액COFIX{months}개월",f"잔액코픽스{months}개월"):
                labels[u.norm(name)]=key
    pattern=r"[ \t\n]*(?P<label>"+"|".join(h.fuzzy_space(x) for x in sorted(labels,key=len,reverse=True))+r")[ \t\n]+"+r"[ \t\n]+".join("("+NUM+")" for _ in range(5))+r"[ \t]*(?=\n|$)"
    # NUM must not eat newline after final cell.
    pattern=pattern.replace(r"\s*[%％]?",r"[ \t]*[%％]?")
    rx=re.compile(pattern,re.I)
    rows={};dates=set();roles=[]
    for i,(start,end,order) in enumerate(found):
        before=text[found[i-1][1] if i else 0:start]
        role,date=title_context(before)
        if date:dates.add(date)
        roles.append(role)
        if sid=="mort":u.require(role in ("m5","m5v"),"혼합형·변동형 표 제목 확인 필요")
        limit=found[i+1][0] if i+1<len(found) else len(text)
        block=text[end:limit];pos=0;table={}
        while (m:=rx.match(block,pos)):
            key=labels[u.norm(m.group("label"))]
            if key=="bond5":key=role
            u.require(key not in table,"표 내부 중복 금리 행")
            values=dict(zip(order,[u.numeric(x.strip().removeprefix("+")) for x in m.groups()[1:]]))
            b,s,d,lo,hi=(values[k] for k in u.HEADERS)
            u.require(0<b<=15 and -5<=s<=15 and 0<=d<=10 and 0<lo<=hi<=25,"금리 범위 오류")
            u.require(abs(b+s-d-lo)<=u.Decimal(".01") and abs(b+s-hi)<=u.Decimal(".01"),"금리 최저/최고 산식 불일치")
            table[key]=tuple(f"{values[k]:.2f}" for k in u.HEADERS)
            pos=m.end()
        if sid=="mort":
            expected={"m5"} if role=="m5" else {"m5v"}|u.COFIX_KEYS
            ignored=set(table)-expected
            u.require(set(table)>=expected and (not ignored or role=="m5v" and ignored=={"ignore6","ignore12"}),"주택담보 표 구성/누락 행 확인 필요")
            table={k:vals for k,vals in table.items() if k in expected}
        else:
            expected=u.SOURCE_KEYS[sid]
            missing=expected-set(table)
            u.require(not missing and set(table)-expected<=optional,
                      "상품 표 누락/미확인 행: "+", ".join(sorted(missing)))
            table={k:vals for k,vals in table.items() if k in expected}
        u.require(not set(rows)&set(table),"금리표 간 중복 행")
        rows.update(table)
    if sid=="mort":u.require(set(roles)=={"m5","m5v"},"혼합형 및 변동형 두 표 필요")
    u.require(set(rows)==u.SOURCE_KEYS[sid],"필수 금리 행 누락")
    u.require(len(dates)<=1,"두 표 공시일 불일치")
    date=next(iter(dates),None)
    # Do not infer a date from one table if the other mortgage table lacks it.
    if sid=="mort" and date:
        adjacent=[title_context(text[found[i-1][1] if i else 0:start])[1] for i,(start,_,_) in enumerate(found)]
        u.require(all(x==date for x in adjacent),"두 표 공시일을 모두 포함하세요")
    lines=(["공시일: "+date] if date else [])+["\t".join(u.HEADERS)]
    lines+=["\t".join([labels[0],*rows[k]]) for k,labels in c["sources"][sid]["rows"].items()]
    return "\n".join(lines),date

def selected_snippet(text):
    """Legacy manual range only, not an entire unrelated page."""
    if len(text)>6000:return False
    first=next((x.strip() for x in text.splitlines() if x.strip()),"")
    n=u.norm(first)
    return bool(h.mortgage_title(first) or a.explicit_date(first) or any(n.startswith(u.norm(x)) for x in ("기준금리","구분","대출금리표","금리표","KB주택","KB전세","KB플러스","KB일반")))
