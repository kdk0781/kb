"""Local, user-triggered OCR of the visible public table. Never reads browser network/DOM."""
import csv, io, os, re, shutil, subprocess, sys
from pathlib import Path
import assist as a
import hybrid as h
import update as u

MIN_CONF=55
MAX_PIXELS=24_000_000
PASSES=((6,1.5,False),(11,2.0,False),(6,2.0,True))
BROWSERS={"chrome.exe","msedge.exe","firefox.exe","brave.exe","opera.exe","whale.exe","vivaldi.exe"}
NUM=re.compile(r"[-+]?\d{1,2}\.\d{2}%?")
HEADERS=[tuple(u.HEADERS),(*u.HEADERS[:3],"최고금리","최저금리")]
def engine():
    paths=[os.environ.get("KB_TESSERACT"),shutil.which("tesseract")]
    for var in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
        if os.environ.get(var):paths.append(str(Path(os.environ[var])/"Tesseract-OCR"/"tesseract.exe"))
    for p in paths:
        if p and Path(p).is_file():return p
    raise u.GuardError("Tesseract OCR 미설치 — README의 Windows 설치 안내를 확인하세요.")
def run(args,timeout=35,data=None):
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    try:
        p=subprocess.run(args,input=data,capture_output=True,timeout=timeout,creationflags=flags)
    except (OSError,subprocess.TimeoutExpired):raise u.GuardError("OCR 실행 실패 또는 시간 초과") from None
    u.require(p.returncode==0,"OCR 실행 실패 — Tesseract와 kor/eng 언어 설치 확인")
    return p.stdout.decode("utf-8",errors="strict")
def check_engine():
    exe=engine()
    langs=set(run([exe,"--list-langs"],10).splitlines())
    u.require({"kor","eng"}<=langs,"Tesseract 한국어 kor 및 영어 eng 언어 데이터가 필요합니다.")
    try:import PIL
    except ImportError:raise u.GuardError("Pillow 미설치 — BAT vision-setup 실행") from None
    return exe

def capture_browser():
    """Capture the actual foreground browser window, not the whole desktop (Windows)."""
    u.require(sys.platform=="win32","자동 화면 촬영은 Windows PC용입니다.")
    import ctypes
    from ctypes import wintypes as w
    from PIL import ImageGrab
    user=ctypes.windll.user32;kernel=ctypes.windll.kernel32
    user.GetForegroundWindow.restype=w.HWND
    user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
    user.IsIconic.argtypes=[w.HWND]
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
    hwnd=user.GetForegroundWindow()
    u.require(bool(hwnd) and not user.IsIconic(hwnd),"브라우저가 화면 앞에 있어야 합니다.")
    pid=w.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    kernel.OpenProcess.restype=w.HANDLE
    handle=kernel.OpenProcess(0x1000,False,pid.value)
    u.require(bool(handle),"앞에 있는 창의 종류를 확인할 수 없습니다.")
    try:
        buf=ctypes.create_unicode_buffer(32768);size=w.DWORD(len(buf))
        kernel.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
        u.require(bool(kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size))),"브라우저 확인 실패")
        u.require(Path(buf.value).name.lower() in BROWSERS,"Chrome/Edge 등 브라우저 창을 앞으로 가져오세요.")
    finally:
        kernel.CloseHandle.argtypes=[w.HANDLE];kernel.CloseHandle(handle)
    rect=w.RECT()
    try:
        ok=ctypes.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd),9,ctypes.byref(rect),ctypes.sizeof(rect))==0
    except Exception:ok=False
    if not ok:
        user.GetWindowRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
        u.require(bool(user.GetWindowRect(hwnd,ctypes.byref(rect))),"브라우저 창 영역 확인 실패")
    box=(rect.left,rect.top,rect.right,rect.bottom)
    u.require(0<(box[2]-box[0])*(box[3]-box[1])<=MAX_PIXELS,"브라우저 영역 크기 오류")
    u.require(user.GetForegroundWindow()==hwnd,"촬영 중 활성 창이 변경됐습니다.")
    image=ImageGrab.grab(bbox=box,all_screens=True)
    u.require(user.GetForegroundWindow()==hwnd,"촬영 중 활성 창이 변경됐습니다.")
    return image

def words_to_lines(tsv):
    """Use y geometry so separate cells from sparse OCR are rejoined, left to right."""
    words=[]
    for r in csv.DictReader(io.StringIO(tsv),delimiter="\t"):
        if r.get("level")!="5" or not r.get("text","").strip():continue
        try:
            x,y,w,hh=[int(r[k]) for k in ("left","top","width","height")]
            conf=float(r["conf"])
        except (ValueError,KeyError):continue
        if hh>0 and w>0:words.append((x,y+hh/2,hh,r["text"].strip(),conf))
    groups=[]
    for word in sorted(words,key=lambda x:x[1]):
        x,y,hh,_,_=word
        eligible=[g for g in groups if abs(y-g[0])<=min(hh,g[1])*.55]
        if eligible:
            g=min(eligible,key=lambda k:abs(y-k[0]));g[2].append(word)
        else:groups.append([y,hh,[word]])
    return [(" ".join(w[3] for w in sorted(g[2],key=lambda w:w[0])),min(w[4] for w in g[2]))
            for g in sorted(groups,key=lambda g:g[0])]

def scan(image,exe,psm,scale,binary):
    from PIL import ImageOps,Image
    image=ImageOps.autocontrast(ImageOps.grayscale(image))
    target=(int(image.width*scale),int(image.height*scale))
    u.require(target[0]*target[1]<=MAX_PIXELS*4,"OCR 화면 크기 초과")
    image=image.resize(target,Image.Resampling.LANCZOS)
    if binary:image=image.point(lambda x:255 if x>=165 else 0)
    b=io.BytesIO();image.save(b,format="PNG")
    return words_to_lines(run([exe,"stdin","stdout","-l","kor+eng","--psm",str(psm),"tsv"],data=b.getvalue()))

def header_order(line):
    norm=u.norm(line)
    norm=re.sub(r"^(?:금리구분|금리종류|금리유형|구분)", "", norm)
    for order in HEADERS:
        pattern="".join("(?:"+"|".join(re.escape(u.norm(x)) for x in h.HEADER_ALIASES[k])+")" for k in order)
        if re.fullmatch(pattern,norm):return order
    return None

def parse_lines(c,sid,lines):
    """Return partial, explicit rows only. No digit repair, positional guessing or old-rate fill."""
    codes={code.upper() for line,_ in lines for code in re.findall(r"(?i)\bLN\d{8}\b",line)}
    u.require(not codes or codes=={u.SOURCE_CODES[sid]},"OCR 화면 상품 코드 불일치")
    aliases={u.norm(label):key for key,labels in c["sources"][sid]["rows"].items() for label in labels}
    order=None;role=None;rows={};dates=set();headers=0
    for line,conf in lines:
        line=line.strip()
        if not line:continue
        date=a.explicit_date(line)
        if date:
            u.require(conf>=MIN_CONF,"공시일 OCR 신뢰도 부족")
            dates.add(date)
        title=h.mortgage_title(line) if sid=="mort" else None
        if title:
            u.require(conf>=MIN_CONF,"주택담보 제목 OCR 신뢰도 부족")
            role=title;order=None;continue
        new=header_order(line)
        if new:
            u.require(conf>=MIN_CONF,"금리표 헤더 OCR 신뢰도 부족")
            order=new;headers+=1;continue
        if not order:continue
        # Strictly five two-decimal values at EOL, a known row label at BOL.
        fields=line.split()
        if len(fields)<6:continue
        label=u.norm("".join(fields[:-5]))
        key=aliases.get(label)
        if sid=="mort" and label in ("금융채5년","금융채60개월"):
            u.require(role is not None,"금융채5년 혼합/변동 제목 포함하여 다시 인식")
            key=role
        if key is None:continue
        u.require(conf>=MIN_CONF,f"{key}: OCR 신뢰도 부족")
        u.require(all(NUM.fullmatch(x) for x in fields[-5:]),f"{key}: 소수점 2자리/열 인식 오류")
        u.require(not role or key==role or (role=="m5v" and key in u.COFIX_KEYS),"주택담보 표 제목 불일치")
        data=dict(zip(order,[u.numeric(x.removeprefix("+")) for x in fields[-5:]]))
        b,s,d,lo,hi=[data[k] for k in u.HEADERS]
        u.require(0<b<=15 and -5<=s<=15 and 0<=d<=10 and 0<lo<=hi<=25,"금리 범위 오류")
        u.require(abs(b+s-d-lo)<=u.Decimal(".01") and abs(b+s-hi)<=u.Decimal(".01"),f"{key}: 금리 산식 불일치")
        vals=tuple(f"{data[k]:.2f}" for k in u.HEADERS)
        u.require(key not in rows,f"{key}: 중복 금리 행")
        rows[key]=vals
    u.require(len(dates)<=1,"서로 다른 공시일 인식")
    u.require(bool(headers and rows),"공개 금리표 헤더 및 금리 행 미인식")
    return {"date":next(iter(dates),None),"rows":rows}

def agreement(c,sid,attempts):
    """Two distinct OCR passes agree on every accepted row and any OCR date."""
    valid=[];errors=[]
    for lines in attempts:
        try:valid.append(parse_lines(c,sid,lines))
        except u.GuardError as e:errors.append(str(e))
    u.require(len(valid)>=2,"OCR 두 번 일치 실패: "+("; ".join(errors[:2]) or "표 확인 필요"))
    dates={x["date"] for x in valid if x["date"]}
    u.require(len(dates)<=1,"OCR 공시일 상충")
    # Partial results are accepted only when every recognized row agrees in >=2 passes.
    rows={}
    for key in set().union(*(x["rows"] for x in valid)):
        values=[x["rows"][key] for x in valid if key in x["rows"]]
        u.require(len(set(values))==1,f"{key}: OCR 숫자 상충 — 다시 인식")
        if len(values)>=2:rows[key]=values[0]
    u.require(bool(rows),"일치한 금리 행 없음")
    date=next(iter(dates),None)
    if date and sum(x["date"]==date for x in valid)<2:date=None
    return {"rows":rows,"date":date}

def recognize(c,sid,image,exe=None):
    exe=exe or check_engine()
    u.require(0<image.width*image.height<=MAX_PIXELS,"OCR 이미지 크기 초과")
    results=[]
    for spec in PASSES:
        try:results.append(scan(image,exe,*spec))
        except u.GuardError:continue
    return agreement(c,sid,results)

def combine(c,sid,prior,part):
    """Transactional merge, scoped to selected source. Conflict never overwrites."""
    old=prior or {"date":None,"rows":{}}
    u.require(not old["date"] or not part["date"] or old["date"]==part["date"],"캡처 간 공시일 불일치 — 새로 인식")
    merged=dict(old["rows"])
    for key,values in part["rows"].items():
        u.require(key in u.SOURCE_KEYS[sid],"잘못된 상품 매핑")
        u.require(key not in merged or merged[key]==values,f"{key}: 캡처 간 금리 불일치 — 새로 인식")
        merged[key]=values
    return {"date":old["date"] or part["date"],"rows":merged}

def canonical(c,sid,part):
    lines=[]
    if part["date"]:lines.append("공시일: "+part["date"])
    lines.append("\t".join(u.HEADERS))
    for key,labels in c["sources"][sid]["rows"].items():
        if key in part["rows"]:lines.append("\t".join([labels[0],*part["rows"][key]]))
    return "\n".join(lines)


if __name__=="__main__":
    try:
        print("OCR READY:",check_engine())
    except Exception as e:
        print("OCR NOT READY:",e,file=sys.stderr);sys.exit(2)
