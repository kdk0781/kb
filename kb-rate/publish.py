"""Checked, non-force Git publication; only validated KB site files are committed."""
import subprocess, json, sys, tempfile, hashlib
from pathlib import Path
import update as u
import hybrid as h

ORIGIN_URLS={"https://github.com/kdk0781/kb","https://github.com/kdk0781/kb.git","git@github.com:kdk0781/kb","git@github.com:kdk0781/kb.git","ssh://git@github.com/kdk0781/kb.git"}
FILES=["interest/"+n for n in ("script.js","index.html","rate_status.json","rate_history.json")]
JOURNAL=u.ROOT/"kb-rate"/"inputs"/"publish_pending.json"
def git(*args):
    p=subprocess.run(["git",*args],cwd=u.ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8",errors="replace",timeout=90)
    if p.returncode:
        # Do not print remote URLs or credential-bearing messages.
        raise u.GuardError(f"Git {args[0]} 실패 (코드 {p.returncode}). GitHub Desktop 인증/연결 및 브랜치 상태 확인.")
    return p.stdout.strip()
def identity():
    u.require(Path(git("rev-parse","--show-toplevel")).resolve()==u.ROOT.resolve(),"kb 저장소 최상단에서 실행하세요.")
    u.require(git("branch","--show-current")=="main","main 브랜치만 허용")
    for flag in ((),("--push",)):
        urls=git("remote","get-url",*flag,"--all","origin").splitlines()
        u.require(len(urls)==1 and urls[0] in ORIGIN_URLS,"origin이 kdk0781/kb와 정확히 일치하지 않습니다.")
def clean():
    u.require(not git("status","--porcelain","--untracked-files=all"),"커밋되지 않은 변경 파일이 있습니다. GitHub Desktop에서 먼저 정리하세요.")
def fetch():
    git("fetch","--no-tags","origin","refs/heads/main:refs/remotes/origin/main")
    return git("rev-parse","refs/remotes/origin/main")
def prepare(path,refresh_status=False):
    identity();clean()
    u.require(not JOURNAL.exists(),"미완료 업로드가 있습니다. 재시도 버튼을 사용하세요.")
    remote=fetch()
    u.require(git("rev-parse","HEAD")==remote,"로컬/원격 버전 불일치. GitHub Desktop에서 Pull/Push 후 재검증하세요.")
    preview=h.preflight(path)
    return {"head":remote,"snapshot":h.snapshot(path),"preview":preview,"refresh_status":bool(refresh_status)}
def run_apply(path,refresh_status=False):
    args=[sys.executable,str(u.ROOT/"kb-rate"/"update.py"),"apply-csv","--input",str(path),"--confirm-manual"]
    if refresh_status:args.append("--refresh-verified-time")
    p=subprocess.run(args,cwd=u.ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8",errors="replace",timeout=90)
    u.require(p.returncode==0,"RATE GUARD 적용 실패. kb-rate/last_check.json 확인.")
def publish(path,plan):
    identity();clean()
    u.require(not JOURNAL.exists(),"미완료 업로드 재시도 필요")
    remote=fetch()
    u.require(git("rev-parse","HEAD")==remote==plan["head"] and h.snapshot(path)==plan["snapshot"],"확인 후 원격/입력 변경: 다시 검증하세요.")
    u.require(h.preflight(path)==plan["preview"],"검증 결과 변경: 다시 확인하세요.")
    # Preserve exact preview, apply in original repository only after explicit user confirmation.
    JOURNAL.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=JOURNAL.parent) as folder:
        stable=Path(folder)/"confirmed.csv"
        stable.write_bytes(Path(path).read_bytes())
        u.require(h.digest(stable)==plan["snapshot"]["csv"],"확인 후 CSV 변경")
        u.require(h.preflight(stable)==plan["preview"],"확인 데이터 불일치")
        run_apply(stable,plan.get("refresh_status") is True)
    changed=set(git("diff","--name-only").splitlines())-{""}
    u.require(changed<=set(FILES),"허용 외 파일 변경: 업로드 중단")
    if not changed: return {"state":"unchanged","message":"새 변경 없음 — 동일 분 검증 또는 기존 금리·상태 유지"}
    git("add","--",*FILES)
    staged=set(git("diff","--cached","--name-only").splitlines())-{""}
    u.require(staged==changed,"스테이징 불일치")
    git("commit","-m","chore: refresh KB rate verification time" if changed=={"interest/rate_status.json"} else "chore: apply validated KB rate table (hybrid)")
    commit=git("rev-parse","HEAD")
    u.atomic(JOURNAL,u.dump({"commit":commit,"parent":remote}))
    return retry()
def retry():
    identity();clean()
    u.require(JOURNAL.is_file(),"재시도할 업로드가 없습니다.")
    pending=json.loads(JOURNAL.read_text(encoding="utf-8"))
    head=git("rev-parse","HEAD")
    u.require(head==pending["commit"] and git("rev-parse","HEAD^")==pending["parent"],"미완료 커밋과 현재 상태 불일치")
    changed=set(git("diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines())-{""}
    u.require(bool(changed) and changed<=set(FILES),"커밋 대상 오류")
    remote=fetch()
    if remote!=head:
        u.require(remote==pending["parent"],"원격에 다른 변경 발생: 자동 병합/강제 푸시 금지. 수동 확인 필요.")
        git("push","origin","HEAD:refs/heads/main")
        u.require(fetch()==head,"원격 커밋 일치 확인 실패")
    JOURNAL.unlink()
    return {"state":"pushed","commit":head,"status_only":changed=={"interest/rate_status.json"},"message":("검증 시각/상태만 GitHub 갱신 완료. 금리 데이터 및 이력 유지." if changed=={"interest/rate_status.json"} else "GitHub main 업로드 확인.")+" 기존 GitHub Pages 배포 결과는 별도 확인해야 합니다."}
