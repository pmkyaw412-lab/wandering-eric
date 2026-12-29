import os, sys
from playwright.sync_api import sync_playwright
from hx import *
nav = lambda n: "document.querySelector('.tabs a[data-nav=%s]').click()" % n
END = {"goto same": lambda g, u: g.goto(u), "goto other": lambda g, u: g.goto(u + ("faq" if u == BASE else "?2")), "typed reload": lambda g, u: g.reload(),
       "page reloads itself": lambda g, u: (g.evaluate("window.__up=0;document.title='';setTimeout(()=>location.reload(),0)"), g.wait_for_timeout(600)),
       "page leaves by link": lambda g, u: (g.evaluate("window.__up=0;document.title='';setTimeout(()=>{const a=document.createElement('a');a.href='/mini.html?x';a.target='_self';document.body.append(a);a.click()},0)"), g.wait_for_timeout(600), g.go_back(), g.wait_for_timeout(300)),
       "new tab then close": lambda g, u: (g.context.new_page().goto(u), g.wait_for_timeout(200))}
S = {"site": (BASE, "() => window.__up === true", [nav("schools"), nav("faq"), "history.back()"]),
     "mini": (BASE + "mini.html", "() => document.title === 'mini'", ["history.pushState(null,'','/p1')", "history.pushState(null,'','/p2')", "history.back()"])}
with sync_playwright() as p:
    b = launch(p); print("DIAG version", b.version)
    for k, (url, ready, seq) in S.items():
        for e, f in END.items():
            ok = 0
            for i in range(3):
                ctx = new_ctx(p, b, D(p, "Pixel 7")); g = ctx.new_page(); g.set_default_timeout(6000)
                try:
                    g.goto(url); g.wait_for_function(ready); g.wait_for_timeout(150)
                    for s in seq: g.evaluate(s); g.wait_for_timeout(250)
                    f(g, url); g.wait_for_timeout(200); g.evaluate("document.title"); ok += 1
                except Exception as x: print("   ", str(x).splitlines()[0], flush=True)
                try: ctx.close()
                except Exception: pass
            print("DIAG", k, "|", e, "| ok", ok, "of 3", flush=True)
