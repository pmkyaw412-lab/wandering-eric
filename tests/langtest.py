"""The language button (v32): switching there and back, starting in Japanese, a lost dictionary, and no page wider
than the screen in Japanese. Needs the server running (tests/run.py starts it)."""
import re, sys
from playwright.sync_api import sync_playwright
from hx import *

ROUTES = ["", "steps", "study", "study/terms", "study/eju", "study/apply", "study/apply/interview", "study/apply/essay", "schools", "schools/list",
          "schools/match", "schools/guide", "scholarships", "scholarships/check", "faq", "class", "privacy", "blog/about"]
SNAP = "()=>{const c=document.body.cloneNode(true);c.querySelectorAll('script,#toast,#lang').forEach(x=>x.remove());return c.innerHTML}"
norm = lambda h: re.sub(r' (tabindex="-?\d"|style="[^"]*"|class="")', "", h)
bad = 0
def check(name, ok):
    global bad
    print("PASS" if ok else "FAIL", name, flush=True); bad += not ok

with sync_playwright() as p:
    b = launch(p)
    def page(w=1280, h=900):
        c = new_ctx(p, b, None, viewport={"width": w, "height": h}); g = c.new_page(); g.errs = []
        g.on("pageerror", lambda e: g.errs.append(str(e))); return g
    lang = lambda g: g.evaluate("document.documentElement.lang")
    head = lambda g: g.locator("#main h1").first.inner_text()
    isja = lambda t: bool(re.search("[ぁ-んァ-ヿ一-鿿]", t))
    def up(g): g.wait_for_function("() => window.__up === true"); g.wait_for_timeout(250)

    g = page(); diff = []
    for r in ROUTES:
        g.goto(BASE + "#/" + r); up(g); g.wait_for_timeout(200); a, t = g.evaluate(SNAP), g.title()
        g.click("#lang"); g.wait_for_function("() => document.documentElement.lang === 'ja'"); g.wait_for_timeout(200)
        if not isja(head(g)): diff.append(r + " heading not Japanese")
        g.click("#lang"); g.wait_for_function("() => document.documentElement.lang === 'en'"); g.wait_for_timeout(200)
        if norm(g.evaluate(SNAP)) != norm(a) or g.title() != t: diff.append(r + " not the same English afterwards")
    check("every page switches to Japanese and back " + str(diff), not diff)
    check("no script errors " + str(g.errs[:2]), not g.errs)

    for w in (320, 360, 390, 768, 1024, 1280):
        g = page(w); g.goto(BASE); up(g); g.click("#lang"); g.wait_for_function("() => document.documentElement.lang === 'ja'"); wide = []
        for r in ROUTES:
            g.goto(BASE + "#/" + r); g.wait_for_timeout(250)
            if g.evaluate("document.documentElement.scrollWidth > innerWidth + 1"): wide.append(r or "home")
        check(f"Japanese fits at {w} px {wide} {g.errs[:1]}", not wide and not g.errs)

    g = page(390); g.goto(BASE); up(g); g.click("#lang"); g.wait_for_timeout(500)
    g.add_init_script("window.__eng=0;new MutationObserver(function(){var h=document.querySelector('#main h1');if(h&&h.offsetParent&&!/[ぁ-ん一-鿿]/.test(h.textContent))window.__eng=1}).observe(document,{childList:true,subtree:true})")
    g.goto(BASE + "schools.html"); up(g)
    check("the next visit starts in Japanese, without English first", lang(g) == "ja" and isja(head(g)) and not g.evaluate("window.__eng"))
    g.route("**/i18n-ja.js", lambda r: r.abort()); g.reload(); up(g)
    check("without the dictionary the guide still opens, in English", head(g) != "" and not isja(head(g)) and lang(g) == "en")
    g.click("#lang"); g.wait_for_timeout(400)
    check("and the button says why", "Japanese version" in g.locator("#toast").inner_text())

    g = page(390); held = []; g.route("**/app.js*", lambda r: held.append(r)); g.goto(BASE, wait_until="commit"); g.wait_for_selector("#lang"); g.click("#lang")
    for _ in range(50):
        if held: break
        g.wait_for_timeout(50)
    for r in held: r.continue_()
    up(g); g.wait_for_timeout(500); check("an early tap on the button counts", lang(g) == "ja")
    b.close()
sys.exit(1 if bad else 0)
