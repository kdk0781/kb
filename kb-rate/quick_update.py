"""Quick review workflow and process-lifetime lock. No changes to site data."""
import copy, os
from pathlib import Path
import assist as a
import update as u

LOCK_FILE=a.FOLDER/"assist-v15.lock"
PREVIOUS=a.FOLDER/"assist_previous.json"

class SessionLock:
    """The OS releases an exclusive lock on crashes; never unlink a live lock file."""
    def __init__(self,path=None):
        self.path=Path(path or LOCK_FILE);self.file=None
    def acquire(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        f=self.path.open("a+b")
        try:
            if os.name=="nt":
                import msvcrt
                # Ensure byte 0 exists; concurrent initial writes do not change lock range.
                f.seek(0,2)
                if f.tell()==0:f.write(b"\0");f.flush()
                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            f.close();raise u.GuardError("다른 SMART QUICK UPDATE가 실행 중입니다. 종료 후 다시 실행하세요.") from None
        self.file=f
        return self
    def close(self):
        if self.file is not None:self.file.close();self.file=None
    def __enter__(self):return self.acquire()
    def __exit__(self,*args):self.close()

def begin_review(draft,previous_path=None):
    """Backup existing registered rows first, then start an independent batch."""
    previous=a.Draft(draft.c,previous_path or PREVIOUS)
    if draft.records:
        # Do not overwrite a full backup with a partially completed later session.
        if set(draft.records)==set(u.SOURCE_IDS) or not previous.path.exists():
            previous.save_records(copy.deepcopy(draft.records))
    draft.reset()
    return previous

def previous_record(c,sid,path=None):
    # Old data is for comparison/reuse only while it passes normal guards.
    d=a.Draft(c,path or PREVIOUS);d.load()
    return d.records.get(sid)

def confirm_unchanged(c,sid,record,confirmed,stamp=None):
    """User has compared every field, including date and product conditions, live."""
    u.require(confirmed is True,"공식 페이지의 모든 금리와 공시일을 확인해야 합니다.")
    stamp=stamp or u.now()
    rec=copy.deepcopy(record)
    a.validate_record(c,sid,rec,stamp)
    rec["confirmed_at"]=stamp.isoformat(timespec="seconds")
    a.validate_record(c,sid,rec,stamp)
    return rec

def row_changes(c,sid,record,old=None):
    """Compare 4 shared bases and mapped spreads independently of other draft rows."""
    old=u.read_script()[2] if old is None else old
    group=c["sources"][sid]["group"];result=[]
    for row in record["rows"]:
        key=row["row"]
        for kind,prior,new in (("기준",old["base"][u.BASE[key]],row["basis_rate"]),("가산",old["add"][group][key],row["spread_rate"])):
            after=u.numeric(new)
            if prior is None:
                result.append(f"{a.KEY_LABELS[key]} {kind}: 신규 {after:.2f}")
                continue
            before=u.Decimal(str(prior))
            if before!=after:result.append(f"{a.KEY_LABELS[key]} {kind}: {before:.2f} → {after:.2f} ({after-before:+.2f}%p)")
    return result

class LegacyBridge:
    """Keep the v1.4 directory mutex while v1.5 runs. Only own marks auto-recover."""
    MARK="v15-owner"
    def __init__(self,path=None):
        self.path=Path(path or a.LOCK);self.owned=False;self.recovered=False
    def acquire(self,allow_empty=False):
        try:self.path.mkdir()
        except FileExistsError:
            u.require(self.path.is_dir() and not self.path.is_symlink(),"이전 잠금 경로 이상")
            children={p.name for p in self.path.iterdir()}
            u.require(children=={self.MARK} or (not children and allow_empty),
                      "이전 버전 잠금 확인 필요 — 이전 SMART ASSIST를 종료하세요.")
            self.recovered=True
        (self.path/self.MARK).touch()
        self.owned=True
    def close(self):
        if self.owned:
            (self.path/self.MARK).unlink(missing_ok=True)
            try:self.path.rmdir()
            except OSError:pass
            self.owned=False
