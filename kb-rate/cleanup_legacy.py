"""Retire only the five unmodified v1.3 FULL AUTO installation files.
No force, no commit, no push. Git Desktop review remains the final step.
"""
import hashlib
from pathlib import Path
import publish as p
import update as u

LEGACY={
    "KB_FULL_AUTO_README.md":"8bcbcd001b21cd033aed099a4cb5351f19e3674704a2200ab0a32e0378d6ab61",
    "KB_FULL_AUTO_Run.bat":"e8e385dd5c1c3a55a228fb23c9e6579ba6e9b45ea1e6b28e52a0fb9ff5df59c6",
    "kb-rate/full_auto.py":"2be845154d949e4d6a38d5bd7711d777fb173205937e79be9eb701c4130ee7bc",
    "kb-rate/full_auto_requirements.txt":"cfa2186c0470feac813f1ac67c71e54a53021ec949026946255874958d245e82",
    "kb-rate/tests/test_full_auto.py":"6c6c3a58cd0194cdc2214e4ec8f65d2ba8875013d048cd4a8e15a8967a552ab9",
}
def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
def candidates():
    p.identity()
    u.require(not p.JOURNAL.exists(),"미완료 금리 Push부터 처리하세요")
    u.require((u.ROOT/"kb-rate/assist_gui.py").is_file() and (u.ROOT/"KB_SMART_ASSIST_Run.bat").is_file(),"SMART ASSIST 설치 확인 필요")
    tracked=set(p.git("ls-files","--",*LEGACY).splitlines())-{""}
    u.require(tracked<=set(LEGACY),"삭제 대상 경로 불일치")
    for name in tracked:
        path=u.ROOT/name
        u.require(path.is_file() and not path.is_symlink() and digest(path)==LEGACY[name],f"기존 파일 수정/누락 감지: {name} — 자동 삭제 중지")
    return sorted(tracked)
def remove(expected):
    paths=candidates()
    u.require(paths==expected,"정리 대상이 변경됐습니다. 다시 확인하세요.")
    if paths:p.git("rm","--",*paths)
    return paths
def main():
    try:
        paths=candidates()
        if not paths:print("정리 대상 없음 — 이미 제거됐거나 미설치");return 0
        print("v1.3 FULL AUTO 정리 대상:")
        for name in paths:print(" -",name)
        print("기존 사이트/금리/Actions 및 SMART ASSIST/HYBRID 유지. 삭제는 로컬 Git에 스테이징만 합니다.")
        if input("DELETE 입력 시 정리: ").strip()!="DELETE":print("취소");return 0
        remove(paths)
        print("정리 완료. GitHub Desktop Changes를 확인한 후 Commit 및 Push하세요.")
        return 0
    except Exception as e:
        print("정리 중단:",e);return 2
if __name__=="__main__":raise SystemExit(main())
