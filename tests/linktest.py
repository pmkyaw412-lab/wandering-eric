"""Clean addresses (v33): /schools instead of /#/schools. Old addresses with a # keep working, and Back, Forward, refresh,
sharing and links inside posts lead where they should. Needs the server running (tests/run.py starts it)."""
import sys
from playwright.sync_api import sync_playwright
from hx import *

bad = 0
def check(name, ok, more=""):
    global bad
    print("PASS" if ok else "FAIL", name, "" if ok else more); bad += not ok

PAGES = ["", "steps", "study", "study/eju", "study/eju/dates", "study/eju/answers", "study/eju/papers", "study/terms", "study/apply",
         "study/apply/statement", "study/apply/interview", "study/apply/essay", "schools", "schools/pre", "schools/list", "schools/match",
         "schools/guide", "scholarships", "scholarships/saved", "scholarships/check", "scholarships/guide", "class", "blog", "blog/about", "faq", "privacy", "write"]
OLD = {"#/schools": "schools", "#/study/eju/papers": "study/eju/papers", "#/exam/dates": "study/eju/dates", "#/apply/money": "scholarships",
       "#/home/steps": "steps", "#/": "", "#/blog/a-post": "blog?p=a-post", "schools#/faq": "faq", "#/nonsense": "", "#/constructor": "",
       "?fbclid=abc#/schools": "schools?fbclid=abc", "schools.html": "schools", "schools?fbclid=abc": "schools?fbclid=abc",
       "school": "schools", "School": "schools", "schools/": "schools", "university": "schools", "eju": "study/eju", "scholarship": "scholarships",
       "blog/a-post": "blog?p=a-post", "blog?p=a-post&fbclid=abc": "blog?p=a-post&fbclid=abc", "no/such/page": "", "study/nothing": "study?p=nothing"}
POST = "[one](#/schools) [two](/faq) [three](/blog/a-post) [four](https://example.com/) ![pic](/media/x.png)"

server("/__fake/reset", {})
server("/__fake/put", {"p": "posts/a-post", "data": {"status": "published", "title": "A post", "lang": "en", "date": "2026-10-14T09:00", "summary": "", "body": POST, "tags": []}})

with sync_playwright() as p:
    b = launch(p)
    def page(dev="Pixel 7", **kw):
        ctx = new_ctx(p, b, D(p, dev) if dev else None, **kw); g = ctx.new_page(); g.errs = []
        g.on("pageerror", lambda e: g.errs.append(str(e))); return g
    def up(g): g.wait_for_function("() => window.__up === true"); g.wait_for_timeout(120)
    def at(g, r): return g.url == BASE + r
    head = lambda g: g.locator("#main h1").first.inner_text()

    g = page(); wrong = []; heads = {}
    for r in PAGES:
        g.goto(BASE + r); up(g); heads[r] = (head(g), g.title())
        if not at(g, r): wrong.append((r, g.url))
        n = g.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).filter(h => h.includes('#/') || !/^(\\/|#|https?:|mailto:)/.test(h))")
        if n: wrong.append((r, "links", n[:3]))
        g.reload(); up(g)
        if (head(g), g.title()) != heads[r] or not at(g, r): wrong.append((r, "refresh", g.url))
    check("every page has its clean address, keeps it on refresh, and links without #", not wrong, wrong)
    built = []
    for r in PAGES[1:]:
        t = urllib.request.urlopen(BASE + r + ".html").read().decode()
        if '<link rel="canonical" href="https://wanderingeric.org/%s">' % r not in t: built.append(r)
    check("every page is a real file with its own canonical address", not built, built)

    wrong = []
    for a, r in OLD.items():
        g.goto("about:blank"); g.goto(BASE + a); g.wait_for_url(BASE + r, timeout=8000) if not at(g, r) else None; up(g)
        if not at(g, r): wrong.append((a, g.url))
        elif r in heads and head(g) != heads[r][0]: wrong.append((a, head(g)))
    check("old, short and mistyped addresses reach their page", not wrong, wrong)

    # moving around never loads the site again
    g = page(); g.goto(BASE); up(g); g.evaluate("window.__same = 1")
    g.locator(".tabs a[data-nav=schools]").click(); g.wait_for_timeout(200)
    check("a tap on Schools opens /schools", at(g, "schools") and head(g) == heads["schools"][0], g.url)
    g.evaluate("window.scrollTo(0, 900)"); g.wait_for_timeout(400); y = g.evaluate("scrollY")
    g.evaluate("document.querySelector('.sub a[href=\"/schools/guide\"]').click()"); g.wait_for_timeout(200)
    check("a tab inside Schools opens /schools/guide", at(g, "schools/guide"), g.url)
    g.go_back(); g.wait_for_timeout(300)
    check("Back returns to the same place on the page", at(g, "schools") and abs(g.evaluate("scrollY") - y) < 40, (g.url, y, g.evaluate("scrollY")))
    g.go_back(); g.wait_for_timeout(200); home = at(g, "") and head(g) == heads[""][0]
    g.go_forward(); g.wait_for_timeout(200); g.go_forward(); g.wait_for_timeout(200)
    check("Back to Home, Forward twice to the guide", home and at(g, "schools/guide") and head(g) == heads["schools/guide"][0], g.url)
    n = g.evaluate("history.length"); g.locator(".tabs a[data-nav=schools]").click(); g.wait_for_timeout(150)
    g.evaluate("window.scrollTo(0, 700)"); g.wait_for_timeout(350); g.evaluate("document.querySelector('.tabs a[data-nav=schools]').click()"); g.wait_for_timeout(200)
    check("the link of the open page goes back up, and adds nothing to Back", g.evaluate("scrollY") < 300 and g.evaluate("history.length") <= n + 1, g.evaluate("scrollY"))
    g.evaluate("location.hash = '#/study/eju/papers'"); g.wait_for_timeout(300)
    check("an old address pasted while the site is open", at(g, "study/eju/papers") and head(g) == heads["study/eju/papers"][0], g.url)
    g.go_back(); g.wait_for_timeout(300)
    check("and Back from it", at(g, "schools") and head(g) == heads["schools"][0], g.url)
    check("the site was loaded only once", g.evaluate("window.__same") == 1 and not g.errs, g.errs)

    # links with a job of their own, search, sub-links inside a page
    g.goto(BASE); up(g); g.locator('a[data-act=squick][data-v=tu]').first.click(); g.wait_for_timeout(250)
    check("a link that also sets a filter", at(g, "scholarships"), g.url)
    g.locator("button[data-act=search]:visible").first.click(); g.fill("#sq", "past papers"); g.wait_for_timeout(200); to = g.locator("#sres .hit").first.get_attribute("href"); g.locator("#sres .hit").first.click(); g.wait_for_timeout(250)
    check("a search result opens its page", to.startswith("/study/") and at(g, to[1:]) and g.locator("#sq").count() == 0, g.url)
    g.goto(BASE + "schools/guide"); up(g); g.locator('a[data-v=g-qs]').click(); g.wait_for_timeout(200)
    check("a jump inside a page stays on it", at(g, "schools/guide") and g.evaluate("scrollY") > 100, g.url)

    # the blog: posts, links in posts, sharing
    g.goto(BASE + "blog"); up(g); g.wait_for_selector(".post h3 a"); g.locator(".post h3 a").first.click(); g.wait_for_selector(".prose a")
    check("a post has its own address", at(g, "blog?p=a-post"), g.url)
    hr = g.evaluate("[...document.querySelectorAll('.prose a')].map(a => a.getAttribute('href'))")
    check("links in a post are clean", hr == ["/schools", "/faq", "/blog?p=a-post", "https://example.com/"], hr)
    check("pictures in a post are found", g.locator(".prose img").first.get_attribute("src") == "/media/x.png")
    g.reload(); up(g); g.wait_for_selector(".prose a"); check("a post survives a refresh", at(g, "blog?p=a-post") and head(g) == "A post")
    g.evaluate("navigator.clipboard ? (navigator.clipboard.writeText = t => { window.__copied = t; return Promise.resolve() }) : 0")
    g.locator("[data-act=copylink]").click(); g.wait_for_timeout(100)
    check("Copy link gives the clean address", g.evaluate("window.__copied") == BASE + "blog?p=a-post", g.evaluate("window.__copied"))
    g.locator(".prose a").first.click(); g.wait_for_timeout(250); check("a link in a post opens its page", at(g, "schools"), g.url)

    # a link opened in a new tab is a real page
    g = page(None, viewport={"width": 1280, "height": 800}); g.goto(BASE); up(g)
    if BROWSER != "webkit":
        with g.context.expect_page() as n: g.locator("header a[data-nav=faq]").first.click(modifiers=["ControlOrMeta"])
        t = n.value; t.bring_to_front(); t.wait_for_load_state(); t.reload(); up(t)  # reload: a new tab's first request goes past the stand-in for GitHub Pages in hx.py
        check("a link opened in a new tab", at(t, "faq") and at(g, "") and head(t) == heads["faq"][0], t.url)
        t.close(); g.bring_to_front()
    g.click("#lang"); g.wait_for_function("() => document.documentElement.lang === 'ja'")
    g.locator("header a[data-nav=schools]").first.click(); g.wait_for_timeout(300); a = (at(g, "schools"), head(g))
    g.reload(); up(g); check("the language stays when the address changes", a[0] and at(g, "schools") and head(g) == a[1] != heads["schools"][0], a)
    g.goto(BASE + "study/apply/essay"); up(g); check("and on a deep address", g.evaluate("document.documentElement.lang") == "ja")
    check("no script errors", not g.errs, g.errs)
    b.close()
sys.exit(1 if bad else 0)
