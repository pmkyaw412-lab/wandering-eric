"""The first seconds of a visit (v28): Home is readable before app.js arrives, early taps count, a lost app.js is
fetched again or explained. Needs the server running (tests/run.py starts it)."""
import sys
from playwright.sync_api import sync_playwright
from hx import *

bad = 0
def check(name, ok):
    global bad
    print("PASS" if ok else "FAIL", name); bad += not ok

with sync_playwright() as p:
    b = launch(p)
    def visit(hash="", lose=0):
        """Opens the page with app.js held back; the returned go() lets it through (or loses it `lose` times first)."""
        ctx = new_ctx(p, b, D(p, "Pixel 7")); pg = ctx.new_page(); held = []; n = [0]; errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        def h(route):
            n[0] += 1
            if n[0] <= lose: route.abort()
            elif lose: route.continue_()
            else: held.append(route)
        pg.route("**/site.js*", h)
        pg.goto(BASE + hash, wait_until="commit"); pg.wait_for_selector(".tabs")
        def go():
            for _ in range(50):
                if held or lose: break
                pg.wait_for_timeout(50)
            for r in held: r.continue_()
            pg.wait_for_function("() => window.__up === true"); pg.wait_for_timeout(200)
            check("no script errors " + str(errs[:1]), not errs)
        return pg, go

    pg, go = visit()
    check("Home is readable before the script", pg.locator("#pre h1").is_visible() and not pg.locator("#main > .loading").is_visible())
    pg.locator("#pre .save").first.click(); pg.evaluate("window.scrollTo(0, 500)"); pg.wait_for_timeout(100); go()
    check("an early Save is kept", pg.locator(".ohome .save[aria-pressed=true]").count() == 1)
    check("the reader keeps their place", abs(pg.evaluate("scrollY") - 500) < 30)
    pg, go = visit()
    pg.locator(".tabs a[data-nav=schools]").click(); pg.wait_for_timeout(100)
    check("an early tap on Schools shows the loading line", pg.locator("#main > .loading").is_visible() and not pg.locator("#pre").is_visible()); go()
    check("then Schools opens", "schools" in pg.locator("#main h1").inner_text().lower())
    pg, go = visit("#/faq")
    check("another address does not show Home first", not pg.locator("#pre").is_visible()); go()
    pg, go = visit("schools")
    check("/schools shows Schools at once, at /schools", pg.locator("#pre h1").is_visible() and pg.url == BASE + "schools"); go()
    check("and keeps it", "schools" in pg.locator("#main h1").inner_text().lower())
    pg, go = visit("#/schools/list")
    check("an old address is changed at once", pg.url == BASE + "schools/list" and pg.locator("#main > .loading").is_visible()); go()
    check("and opens its page", pg.locator(".sub a[aria-current=page]").get_attribute("href") == "/schools/list")
    pg, go = visit()
    pg.locator(".tabs a[data-nav=schools]").click(); pg.wait_for_timeout(100); early = pg.url; pg.evaluate("history.back()"); pg.wait_for_timeout(200)
    check("Back before the script brings Home again", early == BASE + "schools" and pg.url == BASE and pg.locator("#pre h1").is_visible()); go()
    pg, go = visit(lose=1); go(); check("a lost script is fetched again", True)
    pg, go = visit(lose=9); pg.wait_for_timeout(2500)
    check("a script that never comes is explained", "could not finish loading" in pg.locator("#main > .loading").inner_text())
    b.close()
sys.exit(1 if bad else 0)
