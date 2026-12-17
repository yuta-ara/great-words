"""Run against a generated v4 book, including offline file navigation."""

from pathlib import Path
import os, sys
from playwright.sync_api import sync_playwright


def run(path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("ARAKI_CHROMIUM"))
        for w in [320, 390, 768, 1280]:
            page = browser.new_page(viewport=dict(width=w, height=800), has_touch=True)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(path.resolve().as_uri())
            page.evaluate("document.fonts.ready")
            assert page.evaluate(
                "document.querySelector('main').classList.contains('phone')"
            ) == (w < 600)
            page.locator("#menu").tap()
            page.locator(".sub").first.tap()
            before = page.locator("output").inner_text()
            page.keyboard.press("ArrowRight")
            assert before != page.locator("output").inner_text()
            page.locator("#prev").tap()
            assert page.locator("output").inner_text() == before
            if w == 390:
                session = page.context.new_cdp_session(page)
                for kind, x in [
                    ("touchStart", 300),
                    ("touchMove", 180),
                    ("touchMove", 40),
                    ("touchEnd", 0),
                ]:
                    session.send(
                        "Input.dispatchTouchEvent",
                        dict(type=kind, touchPoints=[dict(x=x, y=340)] if x else []),
                    )
                page.wait_for_function(
                    "v=>document.querySelector('output').textContent!==v",
                    arg=before,
                    timeout=3000,
                )
            page.locator("#mode").tap()
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            assert page.evaluate(
                "Array.from(document.fonts).every(f=>f.status!=='error')"
            )
            assert not errors, errors
            print(w, "px OK")
            page.close()
        browser.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
