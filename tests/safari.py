import time
from selenium import webdriver
B = "http://localhost:9012/"
d = webdriver.Safari(); print("SAFARI", d.capabilities.get("browserVersion"), flush=True); d.set_page_load_timeout(25); d.set_window_size(1280, 850)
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
from selenium.webdriver.common.by import By
def until(r, head="", t=5):
    e = time.time() + t
    while time.time() < e:
        if at(r) and head in (h1() or ""): return True
        time.sleep(.05)
    return False
def press(q): d.find_element(By.CSS_SELECTOR, q).click()  # a real press, as a finger or mouse makes; Safari's Back skips pages opened without one
for i in range(6):
    log = []
    def step(n, act, r, head):
        t = time.time(); act(); ok = until(r, head); log.append((n, ok, d.current_url.replace(B, "/"), round(time.time() - t, 2)))
    d.get(B); up()
    step("Schools", lambda: press("header a[data-nav=schools]"), "schools", "Universities")
    step("Guide", lambda: press('.sub a[href="/schools/guide"]'), "schools/guide", "")
    step("FAQ", lambda: press("header a[data-nav=faq]"), "faq", "Questions")
    step("Back", d.back, "schools/guide", ""); step("Back", d.back, "schools", "Universities"); step("Back", d.back, "", "Find your")
    step("Forward", d.forward, "schools", "Universities"); step("Forward", d.forward, "schools/guide", "")
    step("Back", d.back, "schools", "Universities")
    d.get(B + "faq") if i % 2 else d.refresh(); up(); ok = until("faq" if i % 2 else "schools"); log.append(("leave", ok))
    d.back(); time.sleep(.5); log.append(("still alive", bool(h1())))
    check(f"round {i+1}", all(x[1] for x in log), log)
for a, r in {"#/schools": "schools", "schools": "schools", "school": "schools", "schools/list": "schools/list", "#/study/eju/papers": "study/eju/papers", "eju": "study/eju", "blog?p=x": "blog?p=x", "?fbclid=1#/faq": "faq?fbclid=1"}.items():
    d.get("about:blank"); d.get(B + a); time.sleep(.6); up(); check("/" + a, at(r), d.current_url); d.refresh(); up(); check("/" + r + " after refresh", at(r), d.current_url)
js("location.hash='#/class'"); time.sleep(.5); check("old address pasted while open", at("class?fbclid=1"), d.current_url)
js("history.back()"); time.sleep(.5); js("location.reload()"); time.sleep(1.5); up(); check("Back, then the page reloads", at("faq?fbclid=1"), d.current_url)
d.quit(); raise SystemExit(1 if bad else 0)
