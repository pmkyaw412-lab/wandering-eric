from playwright.sync_api import sync_playwright
from hx import *
T = {"link": "document.querySelector('.tabs a[data-nav=schools]').click()", "hash": "location.hash='#/study/eju/papers'", "back": "history.back()", "fwd": "history.forward()",
     "guide": "document.querySelector('.sub a').parentNode.querySelector('a[href=\"/schools/guide\"]').click()", "faq": "document.querySelector('.tabs a[data-nav=faq]').click()", "study": "document.querySelector('.tabs a[data-nav=study]').click()"}
V = {"full": "link guide back back fwd fwd link link hash back", "nohash": "link guide back back fwd fwd link link study back", "hash+back": "hash back", "hash": "hash", "link+back": "link back", "links": "link study faq link study faq", "study only": "study", "none": ""}
with sync_playwright() as p:
    b = launch(p)
    for k, seq in V.items():
        crash = []; ok = 0
        for i in range(6):
            ctx = new_ctx(p, b, D(p, "Pixel 7")); g = ctx.new_page(); g.on("crash", lambda *_: crash.append(i))
            try:
                g.goto(BASE); g.wait_for_function("() => window.__up === true"); g.wait_for_timeout(150)
                for s in seq.split(): g.evaluate(T[s]); g.wait_for_timeout(250)
                g.goto(BASE); g.wait_for_function("() => window.__up === true"); ok += 1
            except Exception as e: print("  ", k, i, str(e).splitlines()[0], flush=True)
            try: ctx.close()
            except Exception: pass
        print("DIAG", k, "ok", ok, "of 6", "crashes", crash, flush=True)
