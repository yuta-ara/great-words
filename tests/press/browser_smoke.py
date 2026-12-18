"""Smoke test real Chromium viewports on a generated local shelf or public bootstrap."""
from pathlib import Path
import json,sys,threading,functools,tempfile,os,shutil
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
def install_speech_stub(page):
    page.add_init_script("""
        window.testSpeech = {texts: [], current: null};
        window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
        Object.defineProperty(window, 'speechSynthesis', {value: {
            getVoices: () => [],
            speak(utterance) {
                testSpeech.current = utterance;
                testSpeech.texts.push(utterance.text);
                utterance.onstart();
            },
            cancel() { testSpeech.current = null; }
        }});
    """)

def check_speech(page, frame):
    if not frame.locator('main article svg').count():
        return
    start = page.get_by_role('button', name='読み上げ', exact=True)
    start.click()
    assert frame.locator('text.araki-speaking').count()
    page.get_by_role('button', name='一時停止').click()
    assert not frame.locator('text.araki-speaking').count()
    assert page.evaluate('testSpeech.current === null')
    page.get_by_role('button', name='読み上げ再開').click()
    assert page.evaluate('testSpeech.texts[0] === testSpeech.texts[1]')
    next_button = frame.get_by_role('button', name='次へ')
    if next_button.is_enabled():
        current = frame.locator('output').inner_text()
        for _ in range(100):
            page.evaluate('testSpeech.current.onend()')
            if frame.locator('output').inner_text() != current:
                break
        assert frame.locator('output').inner_text() != current
        assert frame.locator('text.araki-speaking').count()
    assert page.evaluate("testSpeech.current.lang === 'ja-JP'")

def run(site):
    current=json.loads((site/'current.json').read_bytes());manifest=json.loads((site/current['manifest']).read_bytes())
    count=manifest['total']
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    http=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{http.server_port}/'
    try:
        with sync_playwright() as p:
            executable=os.environ.get('ARAKI_CHROMIUM') or (None if Path(p.chromium.executable_path).is_file() else (shutil.which('chromium') or shutil.which('google-chrome')))
            browser=p.chromium.launch(executable_path=executable,args=['--no-sandbox'] if executable else [])
            for width in (320,390,768,1280):
                page=browser.new_page(viewport={'width':width,'height':800});errors=[]
                install_speech_stub(page)
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url);page.wait_for_function("document.querySelector('#status').textContent!=='読み込み中'")
                assert page.locator('#cards a').count()==min(4,count)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if count:
                    # Regression: close immediately after iframe navigation, without advancing.
                    card=page.locator('#cards a').first;card.click()
                    frame=page.frame_locator('iframe');frame.locator('#reader-controls').wait_for()
                    check_speech(page,frame)
                    page.locator('#back').click();page.wait_for_selector('#cards a')
                    assert page.evaluate('testSpeech.current === null')
                    assert page.url==url and page.locator('#reading').is_hidden()
                    page.locator('#all').click()
                    page.wait_for_function("document.querySelector('#shelf-title').textContent==='すべての本'")
                    assert page.locator('#cards a').count()==min(24,count)
                    if count>24:
                        page.locator('#more').click()
                        page.wait_for_function("document.querySelectorAll('#cards a').length>24")
                        assert page.locator('#cards a').count()==min(48,count)
                    page.locator('#themes button').first.click()
                    page.wait_for_function("document.querySelector('#shelf-title').textContent==='仕事・組織'")
                    page.locator('#query').fill('   ')
                    page.locator('#search button').first.click()
                    assert page.locator('#shelf-title').inner_text()=='仕事・組織'
                    page.locator('#reset').click()
                    page.wait_for_function("document.querySelector('#shelf-title').textContent==='新刊'")
                    assert page.locator('#cards a').count()==min(4,count)
                    card=page.locator('#cards a').first;card.click()
                    frame=page.frame_locator('iframe');frame.locator('#reader-controls').wait_for()
                    next_=frame.get_by_role('button',name='次へ')
                    if next_.is_enabled():next_.click()
                    frame.get_by_role('button',name='目次').click();assert frame.locator('#toc').count()==1
                    frame.get_by_role('button',name='閉じる').click()
                    continuous=frame.get_by_role('button',name='連続読み')
                    if continuous.is_visible():continuous.click()
                    assert frame.locator('article').count()>0
                    page.locator('#back').click();page.wait_for_selector('#cards a')
                else:
                    assert '現在公開中の書籍はありません' in page.locator('#status').inner_text()
                    assert page.locator('#more').is_hidden()
                    page.goto(url+'?book=dx-three-levels');page.wait_for_function("document.querySelector('#status').textContent==='書籍が見つかりません'")
                    assert page.locator('#reading').is_hidden()
                    page.goto(url);page.wait_for_function("document.querySelector('#status').textContent.includes('現在公開中')")
                page.locator('#query').fill('不存在-test-unique');page.locator('#search button').first.click()
                page.wait_for_function("document.querySelector('#status').textContent==='該当する本はありません。'")
                assert page.locator('#cards a').count()==0
                page.locator('#reset').click()
                page.wait_for_function("document.querySelector('#shelf-title').textContent==='新刊'")
                assert not errors,errors
                print(width,'px: shelf, reader if present, navigation, search PASS',flush=True);page.close()
            if count:
                page=browser.new_page(viewport={'width':390,'height':844})
                page.goto(url);page.wait_for_selector('#cards a')
                page.locator('#all').click()
                page.wait_for_function("document.querySelector('#shelf-title').textContent==='すべての本'")
                while page.locator('#more').is_visible():
                    previous=page.locator('#cards a').count()
                    page.locator('#more').click()
                    page.wait_for_function("n=>document.querySelectorAll('#cards a').length>n",arg=previous)
                links=page.locator('#cards a').evaluate_all('(els)=>els.map(e=>e.getAttribute("href"))')
                for link in links:
                    page.goto(url+link);frame=page.frame_locator('iframe');frame.locator('#reader-controls').wait_for();assert frame.locator('article').count()>0
                    assert frame.locator('body').evaluate('(el)=>el.scrollWidth <= el.ownerDocument.defaultView.innerWidth + 1')
                print(len(links),'books: opened; content present; no horizontal document overflow')
            browser.close()
    finally:http.shutdown()
if __name__=='__main__':
    if sys.argv[1]=='--fixtures':
        from press.build import build_one
        from press.preview import preview
        with tempfile.TemporaryDirectory(prefix='araki-browser-fixtures-') as d:
            base=Path(d)
            for p in sorted((ROOT/'tests/fixtures').glob('*.json')):build_one(p,base/'out',True)
            preview(base/'out',base/'site');run(base/'site')
    else:
        site=Path(sys.argv[1]).resolve()
        if '--public-empty' in sys.argv:
            from press.discover import sha
            c=json.loads((site/'current.json').read_bytes());raw=(site/c['manifest']).read_bytes()
            assert sha(raw)==c['sha256'] and json.loads(raw)['total']==0 and not (site/'objects').exists()
        run(site)
