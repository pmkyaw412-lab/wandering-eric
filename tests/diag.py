import sys, os
from playwright.sync_api import sync_playwright
from hx import *
NEW = os.environ.get("OLDSITE") != "1"
G = "a[href=\"/schools/guide\"]" if NEW else "a[href=\"#/schools/guide\"]"
nav = lambda n: "document.querySelector('.tabs a[data-nav=%s]').click()" % n
T = {"link": nav("schools"), "faq": nav("faq"), "study": nav("study"), "steps": nav("scholarships"), "back": "history.back()", "fwd": "history.forward()", "guide": "document.querySelector('.sub %s').click()" % G}
V = ["link guide back back fwd fwd link link study back", "link guide back back fwd fwd", "link guide back back", "link guide back", "link guide", "link faq back back fwd fwd", "link faq back back", "link back fwd", "link link", "link link study back", "link guide link study back", "study link back", "link guide back back fwd fwd link"]
M = {"push": "history.pushState(null,'','/p'+(window.n=(window.n||0)+1))", "back": "history.back()", "fwd": "history.forward()", "rep": "history.replaceState({y:5},'')"}
MV = ["push push back back fwd fwd push rep push back", "push rep push rep back rep back rep fwd rep fwd rep", "push push back back"]
N = int(os.environ.get("N", "3"))
with sync_playwright() as p:
    b = launch(p)
    def run(tag, seqs, table, url, ready):
        for seq in seqs:
            ok = 0
            for i in range(N):
                ctx = new_ctx(p, b, D(p, "Pixel 7")); g = ctx.new_page()
                try:
                    g.goto(url); g.wait_for_function(ready); g.wait_for_timeout(150)
                    for s in seq.split(): g.evaluate(table[s]); g.wait_for_timeout(250)
                    g.goto(url); g.wait_for_function(ready); ok += 1
                except Exception as e: print("   ", str(e).splitlines()[0], flush=True)
                try: ctx.close()
                except Exception: pass
            print("DIAG", tag, "|", seq, "| ok", ok, "of", N, flush=True)
    run("new" if NEW else "old", V, T, BASE, "() => window.__up === true")
    if NEW: run("mini", MV, M, BASE + "mini.html", "() => document.title === 'mini'")
