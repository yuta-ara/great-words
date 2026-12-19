"""Open a JSON edition through the actual shelf, then check both generated downloads and A5 print."""
import functools
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
from pypdf import PdfReader
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from pages import catalogue
from press.build import check_epub


def run(site, bid=None):
    _, rows = catalogue(site)
    row = next((r for r in rows.values() if 'browser' in r and (bid is None or r['id']==bid)),None)
    if row is None:
        raise AssertionError('No browser edition to exercise')
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
    http=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{http.server_port}/?book='+row['id']
    try:
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            tmp=Path(tmp)
            exe=os.environ.get('ARAKI_CHROMIUM') or (None if Path(p.chromium.executable_path).is_file() else shutil.which('chromium'))
            browser=p.chromium.launch(executable_path=exe,args=['--no-sandbox'] if exe else [])
            page=browser.new_page(viewport={'width':390,'height':844})
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            # Suppress the native print dialog only for the test; Chromium generates the real PDF below.
            page.add_init_script("window.print = () => { window.__testPrinted = true; }")
            page.goto(url)
            frame=page.frame_locator('#book')
            frame.locator('main article svg').wait_for()
            assert frame.locator('body').evaluate('(el)=>el.scrollWidth<=el.ownerDocument.defaultView.innerWidth+1')
            for name in ('HTML','EPUB'):
                with page.expect_download() as download:
                    page.get_by_role('button',name=name,exact=True).click()
                path=tmp/('book.'+name.lower())
                download.value.save_as(path)
                assert path.stat().st_size>100
            with ZipFile(tmp/'book.epub') as z:
                first=z.infolist()[0]
                assert first.filename=='mimetype' and first.compress_type==ZIP_STORED and not z.testzip()
                assert z.read('mimetype')==b'application/epub+zip'
            check_epub(tmp, True)
            html=browser.new_page(viewport={'width':390,'height':844})
            html.goto((tmp/'book.html').as_uri())
            assert html.locator('main article svg').count()==1
            assert html.title()==row['title']
            assert page.evaluate("document.querySelector('#book').contentDocument.fonts.status") in ('loading','loaded')
            # Use the same printable DOM as the end-user control, without OS-specific UI.
            body=page.evaluate('''async row => {
                const envelope=await (await fetch(row.browser)).json();
                return ArakiEdition.printable(row,await ArakiEdition.unpack(envelope,row));
            }''',row)
            sheet=browser.new_page()
            sheet.set_content(body)
            sheet.evaluate('document.fonts.ready')
            assert sheet.locator('article svg').count()>=1
            n=sheet.locator('article').count()
            sheet.pdf(path=tmp/'book.pdf',prefer_css_page_size=True,print_background=True)
            pdf=PdfReader(tmp/'book.pdf')
            assert len(pdf.pages)==n, (len(pdf.pages),n)
            assert abs(float(pdf.pages[0].mediabox.width)/72*25.4-148)<1
            assert abs(float(pdf.pages[0].mediabox.height)/72*25.4-210)<1
            assert (pdf.pages[0].extract_text() or '').strip()
            assert not errors,errors
            print(row['id'], 'JSON -> reader, offline HTML, EPUBCheck, A5 PDF:',n,'pages')
            browser.close()
    finally:
        http.shutdown()


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),sys.argv[2] if len(sys.argv)>2 else None)
