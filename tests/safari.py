import time
from selenium import webdriver
B = "http://localhost:9012/"
d = webdriver.Safari(); print("SAFARI", d.capabilities.get("browserVersion"), flush=True); d.set_page_load_timeout(25)
def up():
    for _ in range(80):
        if d.execute_script("return window.__up===true"): return
        time.sleep(.1)
    raise Exception("not started")
js = d.execute_script
tap = lambda s: (js("document.querySelector(arguments[0]).click()", s), time.sleep(.3))
bad = 0
def check(n, ok, more=""):
    global bad; bad += not ok; print("SAFARI", "PASS" if ok else "FAIL", n, "" if ok else more, flush=True)
at = lambda r: d.current_url == B + r
h1 = lambda: js("return document.querySelector('#main h1').textContent")
for i in range(5):
    d.get(B); up(); tap(".tabs a[data-nav=schools]"); a = at("schools"); tap('.sub a[href="/schools/guide"]'); g = at("schools/guide")
    d.back(); time.sleep(.4); b1 = at("schools"); js("history.back()"); time.sleep(.4); b2 = at("") and "Find your" in h1()
    d.forward(); time.sleep(.4); f = at("schools") and "Universities" in h1(); js("history.back()"); time.sleep(.3)
    if i % 2: d.get(B + "faq")
    else: d.refresh()
    up(); check(f"round {i+1}: links, Back twice, Forward, Back, then " + ("another address" if i % 2 else "refresh"), a and g and b1 and b2 and f and at("faq" if i % 2 else ""), (a, g, b1, b2, f, d.current_url))
for a, r in {"#/schools": "schools", "schools": "schools", "school": "schools", "schools/list": "schools/list", "#/study/eju/papers": "study/eju/papers", "eju": "study/eju", "blog?p=x": "blog?p=x", "?fbclid=1#/faq": "faq?fbclid=1"}.items():
    d.get("about:blank"); d.get(B + a); time.sleep(.6); up(); check("/" + a, at(r), d.current_url); d.refresh(); up(); check("/" + r + " after refresh", at(r), d.current_url)
js("location.hash='#/class'"); time.sleep(.5); check("old address pasted while open", at("class"), d.current_url)
js("history.back()"); time.sleep(.5); js("location.reload()"); time.sleep(1.5); up(); check("Back, then the page reloads", at("faq?fbclid=1"), d.current_url)
d.quit(); raise SystemExit(1 if bad else 0)
