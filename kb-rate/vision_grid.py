"""Visible mortgage grid OCR. Screen pixels only; no DOM, clipboard, or network."""
from dataclasses import dataclass
import csv, io, re
from statistics import median
import update as u
import hybrid as h

class GridUnavailable(Exception):
    """Layout/read incomplete; caller may try the original exact-label OCR."""

@dataclass(frozen=True)
class Grid:
    left:int
    right:int
    ys:tuple
    xs:tuple=()

def runs(flags,step=1,gap=2):
    start=last=None
    for i,value in enumerate(flags):
        if not value:continue
        x=i*step
        if last is None or x-last>gap*step:
            if last is not None:yield start,last+step
            start=x
        last=x
    if last is not None:yield start,last+step

def locate(image):
    """Find horizontal table rules by contrast to pixels above AND below.
    Same-width rules are grouped; unrelated menus and text lines are excluded.
    """
    from PIL import ImageOps
    gray=ImageOps.grayscale(image);w,h=gray.size
    if w<450 or h<260:return []
    pix=gray.load();groups=[]
    minwidth=max(280,int(w*.18));step=2
    for y in range(max(4,int(h*.10)),h-3):
        # Ignore browser chrome; actual table rules are mid/light gray with brighter neighbors.
        flags=[pix[x,y]<248 and min(pix[x,y-2],pix[x,y+2])-pix[x,y]>=8
               for x in range(0,w,step)]
        for left,right in runs(flags,step,4):
            right=min(right,w)
            if right-left<minwidth:continue
            g=next((g for g in groups if abs(g[0]-left)<=12 and abs(g[1]-right)<=12),None)
            if g is None:groups.append([left,right,[y]])
            elif y-g[2][-1]>=5:g[2].append(y)
    result=[]
    for left,right,ys in groups:
        if len(ys)<3:continue
        gaps=[b-a for a,b in zip(ys,ys[1:]) if 13<=b-a<=85]
        if not gaps:continue
        typical=median(gaps);maxgap=min(90,typical*1.42)
        chunks=[];chunk=[ys[0]]
        for yy in ys[1:]:
            if 13<=yy-chunk[-1]<=maxgap:chunk.append(yy)
            else:chunks.append(chunk);chunk=[yy]
        chunks.append(chunk)
        for chunk in chunks:
            if not 3<=len(chunk)<=12:continue
            top,bottom=chunk[0],chunk[-1]
            # Internal vertical boundaries, when visible. Ignore dark glyph strokes.
            xs=[]
            for x in range(left+12,right-12):
                n=hit=0
                for yy in range(top+3,bottom-2,2):
                    n+=1
                    if pix[x,yy]<248 and min(pix[x-2,yy],pix[x+2,yy])-pix[x,yy]>=8:hit+=1
                if n and hit/n>=.60 and (not xs or x-xs[-1]>5):xs.append(x)
            boundaries=(left,*xs,right) if len(xs)==5 and min(b-a for a,b in zip((left,*xs),(*xs,right)))>=30 else ()
            result.append(Grid(left,right,tuple(chunk),tuple(boundaries)))
    # Deduplicate overlapping detections, keeping longest groups.
    selected=[]
    for g in sorted(result,key=lambda g:(-len(g.ys),g.ys[0])):
        if any(abs(g.left-k.left)<15 and abs(g.right-k.right)<15 and max(g.ys[0],k.ys[0])<min(g.ys[-1],k.ys[-1]) for k in selected):continue
        selected.append(g)
    return sorted(selected,key=lambda g:g.ys[0])[:8]

def boundaries(g):
    if g.xs:yield g.xs
    # Borderless column candidates are NOT trusted until all five actual headers read in order.
    for weight in (1,1.5,2,2.5):
        unit=(g.right-g.left)/(5+weight)
        xs=(g.left,*[round(g.left+unit*(weight+i)) for i in range(5)],g.right)
        if xs!=g.xs:yield xs

def cell(image,x0,y0,x1,y1):
    return image.crop((x0+3,y0+3,x1-3,y1-3))

def prepare_tile(image,scale,binary):
    from PIL import Image,ImageOps
    im=ImageOps.grayscale(image)
    im=ImageOps.autocontrast(im)
    if binary:im=im.point(lambda p:0 if p<170 else 255)
    # Trim margins based on dark text; white padding prevents border artifacts.
    mask=im.point(lambda p:255 if p<120 else 0)
    bbox=mask.getbbox()
    if not bbox:return Image.new("L",(1,1),255)
    im=im.crop(bbox)
    return im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),Image.Resampling.LANCZOS)

def montage(cells,scale,binary):
    """One independent cell per row. Keep original position through OCR TSV."""
    from PIL import Image
    tiles=[prepare_tile(im,scale,binary) for im in cells]
    rowheight=max(64,max(t.height for t in tiles)+30)
    width=max(220,max(t.width for t in tiles)+32)
    if width*rowheight*len(tiles)>15_000_000:raise GridUnavailable("셀 이미지 크기 초과")
    canvas=Image.new("L",(width,rowheight*len(tiles)),255)
    for i,t in enumerate(tiles):canvas.paste(t,(16,i*rowheight+(rowheight-t.height)//2))
    return canvas,rowheight

def extract_cells(tsv,height,count):
    groups=[[] for _ in range(count)]
    for r in csv.DictReader(io.StringIO(tsv),delimiter="\t"):
        if r.get("level")!="5" or not r.get("text","").strip():continue
        try:
            x,y,hh=int(r["left"]),int(r["top"]),int(r["height"])
            i=int((y+hh/2)//height);conf=float(r["conf"])
        except (KeyError,ValueError):continue
        if 0<=i<count and y>=i*height and y+hh<=(i+1)*height:
            groups[i].append((x,r["text"].strip(),conf))
    return [(" ".join(v[1] for v in sorted(g)),min((v[2] for v in g),default=-1)) for g in groups]

def read_cells(cells,exe,run,*,numeric=False,variant=0):
    if not cells:return []
    img,step=montage(cells,(4.0,5.0,3.0)[variant],variant==1)
    data=io.BytesIO();img.save(data,format="PNG")
    # kor first for headers/labels; English-only with numeric whitelist for values.
    cmd=[exe,"stdin","stdout","-l","eng" if numeric else "kor+eng","--psm",("6","11","6")[variant]]
    if numeric:cmd+=["-c","tessedit_char_whitelist=0123456789.+-%"]
    cmd+=["tsv"]
    return extract_cells(run(cmd,timeout=45,data=data.getvalue()),step,len(cells))

def aliases(c):
    out={u.norm(label):key for key,names in c["sources"]["mort"]["rows"].items() for label in names}
    out.update({"금융채5년":"bond5","금융채60개월":"bond5",
                "금융채6개월":"ignore6","금융채12개월":"ignore12",
                "금융채1년":"ignore12"})
    return out

def order_of(headers):
    if len(headers)!=5:return None
    resolved=[]
    for val,conf in headers:
        if conf<35:return None
        norm=re.sub(r"\((?:%|%p)\)","",u.norm(val))
        keys=[k for k,names in h.HEADER_ALIASES.items() if norm in {u.norm(a) for a in names}]
        if len(keys)!=1:return None
        resolved.append(keys[0])
    result=tuple(resolved)
    return result if result in (tuple(u.HEADERS),(*u.HEADERS[:3],"최고금리","최저금리")) else None

def validate_table(c,headers,labels,values):
    """Every physical row and all five cells must be readable, no skipped unknown rows."""
    order=order_of(headers)
    if not order:raise GridUnavailable("셀 헤더 5개 미인식")
    if len(labels)*5!=len(values):raise GridUnavailable("셀 수 불일치")
    keys=aliases(c);rows={}
    for i,(text,conf) in enumerate(labels):
        key=keys.get(u.norm(text))
        if not key or conf<35:raise GridUnavailable("행 라벨 미인식")
        if key in rows:raise GridUnavailable("표 내부 중복 행")
        nums=[]
        for val,score in values[i*5:i*5+5]:
            value=re.sub(r"\s+","",val).replace("％","%")
            if score<45 or not re.fullmatch(r"[-+]?\d{1,2}\.\d{2}%?",value):
                raise GridUnavailable("숫자 셀 소수점/신뢰도 오류")
            nums.append(u.numeric(value.removeprefix("+")))
        d=dict(zip(order,nums));b,s,p,lo,hi=[d[k] for k in u.HEADERS]
        if not (0<b<=15 and -5<=s<=15 and 0<=p<=10 and 0<lo<=hi<=25 and abs(b+s-p-lo)<=u.Decimal(".01") and abs(b+s-hi)<=u.Decimal(".01")):
            raise GridUnavailable("숫자 셀 범위/산식 불일치")
        rows[key]=tuple(f"{d[k]:.2f}" for k in u.HEADERS)
    return rows

def assign_pair(tables):
    """Only the complete, known public layout: variable COFIX table followed by single mixed 5y.
    Do not infer from equal prices, missing rows, or positional order alone.
    """
    if len(tables)!=2:raise GridUnavailable("완전한 두 표가 필요합니다")
    first,second=tables;cofix=set(u.COFIX_KEYS)
    fk=set(first);sk=set(second)
    if not cofix<=fk or fk-cofix not in ({"bond5"},{"m5v"},{"bond5","ignore6","ignore12"},{"m5v","ignore6","ignore12"}):
        raise GridUnavailable("변동형 표 전체 구성 불일치")
    if sk not in ({"bond5"},{"m5"}):raise GridUnavailable("혼합형 단일 금융채5년 표 불일치")
    prefix=("ignore6","ignore12") if "ignore6" in fk else ()
    bond="m5v" if "m5v" in first else "bond5"
    if tuple(first)!=(*prefix,bond,"n6","n12","s6","s12"):
        raise GridUnavailable("변동형 표 행 순서 불일치")
    result={k:first[k] for k in cofix}
    result["m5v"]=first.get("m5v",first.get("bond5"))
    result["m5"]=second.get("m5",second.get("bond5"))
    return result

def scan_table(c,image,g,exe,run,variant,notes):
    # Prefer physically detected vertical rules. Try candidate widths only with exact header proof.
    for xs in boundaries(g):
        y=g.ys
        # KB merges label and basis-number header into one cell (colspan=2).
        heads=[cell(image,xs[0],y[0],xs[2],y[1])]+[cell(image,xs[j],y[0],xs[j+1],y[1]) for j in range(2,6)]
        header=read_cells(heads,exe,run,variant=variant)
        if not order_of(header):
            # Older separate header shape remains supported.
            heads=[cell(image,xs[j],y[0],xs[j+1],y[1]) for j in range(1,6)]
            header=read_cells(heads,exe,run,variant=variant)
        if not order_of(header):continue
        labs=[cell(image,xs[0],y[i],xs[1],y[i+1]) for i in range(1,len(y)-1)]
        nums=[cell(image,xs[j],y[i],xs[j+1],y[i+1]) for i in range(1,len(y)-1) for j in range(1,6)]
        label=read_cells(labs,exe,run,variant=variant)
        values=read_cells(nums,exe,run,numeric=True,variant=variant)
        notes.append("표 헤더: "+" | ".join(x for x,_ in header))
        notes.append("표 행: "+" | ".join(x for x,_ in label))
        try:return validate_table(c,header,label,values)
        except GridUnavailable as e:
            notes.append(str(e));raise
    raise GridUnavailable("표 헤더/셀 인식 불완전")

def recognize_pair(c,image,exe,run,notes,scan_context=None):
    grids=locate(image)
    notes.append(f"격자 후보 {len(grids)}개")
    # The known tables have 5 or 7 data rows, then 1 data row (plus header).
    candidates=[g for g in grids if len(g.ys) in (3,7,9)]
    pairs=[(x,y) for x in candidates for y in candidates if len(x.ys) in (7,9) and len(y.ys)==3 and
           x.ys[-1]<y.ys[0] and abs(x.left-y.left)<20 and abs(x.right-y.right)<20]
    if len(pairs)!=1:raise GridUnavailable("주택담보 두 표 경계가 명확하지 않음")
    pair=pairs[0]
    # The mixed table has only one data row; its first vertical line is absent
    # from the merged header. Reuse proven same-width variable boundaries.
    if pair[0].xs and not pair[1].xs:
        x,y=pair
        if abs(x.left-y.left)<=4 and abs(x.right-y.right)<=4:
            pair=(x,Grid(y.left,y.right,y.ys,(y.left,*x.xs[1:-1],y.right)))
    attempts=[]; dates=[]
    for variant in (0,1,2):
        # third pass uses separate binarization/segmentation variant; first two must agree.
        try:
            part=assign_pair([scan_table(c,image,g,exe,run,variant,notes) for g in pair])
        except GridUnavailable as e:notes.append(f"격자 인식 {variant+1}: {e}");continue
        date=scan_context(pair,variant) if scan_context else None
        if date:dates.append(date)
        if len(set(dates))>1:raise u.GuardError("격자 OCR 공시일 상충")
        if attempts and attempts[0]!=part:raise u.GuardError("격자 OCR 숫자 상충 — 기존 데이터 유지")
        attempts.append(part);notes.append(f"격자 인식 {variant+1}: 6행 확인")
        if len(attempts)==2:return {"rows":part,"date":dates[0] if len(dates)>=2 else None}
    raise GridUnavailable("격자 OCR 2회 전체 일치 실패")
