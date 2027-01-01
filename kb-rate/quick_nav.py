"""Optional, headed, permission-checked navigation; no rate extraction or submission."""
import re
import assist as a
import update as u

TAB = re.compile(r"^\s*금리\s*및\s*이율\s*$")
BLOCK = re.compile(r"접근이\s*제한|자동\s*접속\s*차단|access denied|verify you are human|captcha",re.I)

def check_navigation(c,sid,url):
    a.check_url(c,sid,url)
    u.robots_check(url)

def click_tab(page):
    u.require(not BLOCK.search(page.locator("body").inner_text(timeout=5000)), "접근 제한 화면")
    # Match the actual clickable element, not a heading or an unrelated link.
    loc=page.get_by_text(TAB)
    loc.first.wait_for(state="visible",timeout=10000)
    visible=[loc.nth(i) for i in range(loc.count()) if loc.nth(i).is_visible()]
    u.require(len(visible)==1,"금리 및 이율 탭 미확인/중복")
    tab=visible[0]
    u.require(tab.evaluate("(e)=>!!e.closest('a,button,[role=tab]')"),"클릭 가능한 금리 탭 미확인")
    tab.click(timeout=8000)
    u.require(not BLOCK.search(page.locator("body").inner_text(timeout=5000)), "접근 제한 화면")
    selected=tab.evaluate("(e)=>e.closest('[aria-selected]')?.getAttribute('aria-selected') || null")
    u.require(selected!="false","금리 탭 활성화 미확인")
    # Verify only visible public column labels, never extract the actual values.
    rate=page.locator("table:visible").filter(has_text=re.compile(r"기준\s*금리")).filter(has_text=re.compile(r"가산\s*금리"))
    rate.first.wait_for(state="visible",timeout=12000)
    # The actual rate table and conditions are ALWAYS verified by the human.
    return page.url

def navigate(c,sid,stop,notify):
    """Run in a single, dedicated thread. notify(success, message, url) once."""
    browser=None;reported=False
    try:
        from playwright.sync_api import sync_playwright
        url=c["sources"][sid]["url"]
        # Do not alter collector approvals or reuse a failed robots result to bypass.
        # Use existing configured automation identity, also used by the browser.
        check_navigation(c,sid,url)
        if stop.is_set():return
        with sync_playwright() as pw:
            for channel in ("msedge","chrome","chromium"):
                try:
                    browser=pw.chromium.launch(channel=channel,headless=False,timeout=10000)
                    break
                except Exception:pass
                if stop.is_set():return
            u.require(browser is not None,"Edge/Chrome/Chromium 실행 실패")
            try:
                context=browser.new_context(user_agent=u.AGENT,locale="ko-KR",timezone_id="Asia/Seoul",accept_downloads=False,service_workers="block")
                def route(r):
                    req=r.request
                    if req.is_navigation_request():
                        try:
                            # No foreign frames, sign-in, or cross-product redirects.
                            if req.frame.parent_frame is None:check_navigation(c,sid,req.url)
                            else:u.official(req.url);u.robots_check(req.url)
                        except Exception:r.abort();return
                    r.continue_()
                context.route("**/*",route)
                page=context.new_page()
                response=page.goto(url,wait_until="domcontentloaded",timeout=25000)
                u.require(response is not None and response.ok,"공식 페이지 HTTP 오류")
                check_navigation(c,sid,page.url)
                if stop.is_set():return
                actual=click_tab(page)
                check_navigation(c,sid,actual)
                if stop.is_set():return
                notify(True,"금리 및 이율 탭 클릭 완료 — 표/공시일/조건을 직접 확인하세요.",actual)
                reported=True
                while not stop.wait(.25):
                    if page.is_closed():break
                    # Process Playwright events while the visible browser is open.
                    page.wait_for_timeout(100)
            finally:
                browser.close()
    except ImportError:
        if not stop.is_set() and not reported:notify(False,"선택 기능 Playwright 미설치 — 일반 브라우저를 이용하세요.",None)
    except Exception as e:
        if not stop.is_set() and not reported:notify(False,str(e) if isinstance(e,u.GuardError) else "자동 탭 이동 실패/시간 초과 — 일반 브라우저를 이용하세요.",None)
