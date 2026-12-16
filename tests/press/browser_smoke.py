"""Smoke test real Chromium viewports using an isolated generated preview."""
from pathlib import Path
import json,sys,threading,functools
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
site=Path(sys.argv[1]).resolve()
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
http=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)))
threading.Thread(target=http.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{http.server_port}/'
try:
    with sync_playwright() as p:
        import shutil,os
        executable=os.environ.get('ARAKI_CHROMIUM') or (None if Path(p.chromium.executable_path).is_file() else (shutil.which('chromium') or shutil.which('google-chrome')))
        browser=p.chromium.launch(executable_path=executable,args=['--no-sandbox'] if executable else [])
        for width in (320,390,768,1280):
            page=browser.new_page(viewport={'width':width,'height':800});errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url);page.wait_for_selector('#cards a')
            assert page.locator('#cards a').count()>=26
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#cards a[href="?book=dx-three-levels"]').click()
            frame=page.frame_locator('iframe')
            frame.locator('#reader-controls').wait_for()
            frame.get_by_role('button',name='次へ').click()
            frame.get_by_role('button',name='目次').click()
            assert frame.locator('#toc').count()==1
            frame.get_by_role('button',name='閉じる').click()
            frame.get_by_role('button',name='連続読み').click()
            assert frame.locator('article').count()==100
            page.locator('#back').click();page.wait_for_selector('#cards a')
            page.locator('#query').fill('DX');page.locator('#search button').first.click();page.wait_for_function("document.querySelectorAll('#cards a').length===1")
            assert not errors,errors
            print(width,'px: shelf, reader, next, TOC, continuous, back, search PASS')
            page.close()
        page=browser.new_page(viewport={'width':390,'height':844})
        page.goto(url);page.wait_for_selector('#cards a')
        links=page.locator('#cards a').evaluate_all('(els)=>els.map(e=>e.getAttribute("href"))')
        for link in links:
            page.goto(url+link);frame=page.frame_locator('iframe');frame.locator('#reader-controls').wait_for();assert frame.locator('article').count()>0
            assert frame.locator('body').evaluate('(el)=>el.scrollWidth <= el.ownerDocument.defaultView.innerWidth + 1')
        print(len(links),'existing books: opened; body content present; no horizontal document overflow')
        browser.close()
finally:http.shutdown()
