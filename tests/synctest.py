"""Sign-in, saving and sync tests with two simulated devices (separate browser contexts) on one fake account.
Usage: python3 synctest.py [only-test-name ...]"""
import sys, json, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from hx import *

KEY = "wandering-eric:v6"
RESULTS = []
ONLY = set(sys.argv[1:])


def real_errors(errs):
    """Page errors from the site. WebKit on macOS reports the test stand-in's own cancelled polling requests
    (to /__fake/) as page errors; those are not the site's and are left out."""
    return [e for e in errs if not ("__fake/" in e and "access control checks" in e)]


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)[:400]), flush=True)
    if not ok and os.environ.get("GITHUB_ACTIONS"):
        print(f"::error title=Sync test ({BROWSER})::{name}: {str(detail)[:300]}", flush=True)


def local(pg):
    return json.loads(pg.evaluate(f"localStorage.getItem('{KEY}')") or "{}")


def cloud(uid="student-1"):
    return server("/__fake/dump")["db"].get("users/" + uid)


def device(p, b, dev="iPhone 14", user=None, errs=None, latency=None, extra_init=""):
    init = ""
    if user:
        init += "window.__FAKE_SIGNIN_USER=" + json.dumps(user) + ";"
    if latency is not None:
        init += f"window.__FAKE_LATENCY={latency};"
    init += extra_init
    ctx = new_ctx(p, b, D(p, dev) if dev else {}, init=init or None)
    pg = ctx.new_page()
    if errs is not None:
        pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg


def sign_in(pg):
    pg.click("#acct button")
    pg.wait_for_selector("#dlgbtn")
    pg.wait_for_timeout(300)
    pg.click("#dlgbtn")
    pg.wait_for_function("() => document.querySelector('#acct button.in')", timeout=5000)
    pg.wait_for_timeout(900)


def school_keys(pg, n):
    pg.goto(BASE + "#/schools")
    pg.wait_for_timeout(400)
    return pg.eval_on_selector_all('[data-act="save"]', "els=>els.map(e=>e.getAttribute('data-k'))")[:n]


def toggle_school(pg, k):
    pg.click(f'[data-act="save"][data-k="{k}"]')


def tick_doc(pg, i):
    """Tick or untick document i on #/study/apply, the way a student does: by tapping its oval."""
    pg.click(f'label.ditem:has(input[data-doc="{i}"]) .ov')


def docs_on(d):
    """The document ticks in a stored or synced record, as a set of index strings."""
    return {k for k, v in (d or {}).items() if v}


def saved_ui(pg):
    pg.goto(BASE + "#/schools/list")
    pg.wait_for_timeout(300)
    return sorted(set(pg.eval_on_selector_all('[data-k]', "els=>els.map(e=>e.getAttribute('data-k'))")))


def want(name):
    return not ONLY or name in ONLY


with sync_playwright() as p:
    b = launch(p)

    # ---------- signed out ----------
    if want("signedout"):
        server("/__fake/reset", {})
        errs = []
        ctx, pg = device(p, b, errs=errs)
        pg.goto(BASE); pg.wait_for_timeout(300)
        ks = school_keys(pg, 3)
        for k in ks[:2]:
            toggle_school(pg, k); pg.wait_for_timeout(100)
        pg.wait_for_timeout(400)
        pg.reload(); pg.wait_for_timeout(400)
        check("signed out: saved schools survive a reload", set(ks[:2]) <= set(local(pg).get("saved", {}).keys()), local(pg).get("saved"))
        # tap Save and leave the page straight away (phones: switching apps right after a tap)
        pg.goto(BASE + "#/schools"); pg.wait_for_timeout(400)
        toggle_school(pg, ks[2])
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")  # nothing hidden yet; the next line is the real exit
        pg.goto("about:blank")
        pg2 = ctx.new_page(); pg2.goto(BASE); pg2.wait_for_timeout(300)
        check("signed out: a save made just before leaving the page is kept", ks[2] in local(pg2).get("saved", {}), list(local(pg2).get("saved", {}).keys()))
        check("signed out: no script errors", not real_errors(errs), real_errors(errs))
        ctx.close()

    # ---------- sign in, second device, removal while the other device is open ----------
    if want("twodevices"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300)
        ks = school_keys(pa, 4)
        toggle_school(pa, ks[0]); toggle_school(pa, ks[1]); pa.wait_for_timeout(500)
        sign_in(pa)
        c = cloud() or {}
        check("sign in: items saved before signing in reach the account", set(ks[:2]) <= set((c.get("saved") or {}).keys()), c)
        dump = server("/__fake/dump")
        check("sign in: no write refused by the security rules", not [x for x in dump["log"] if x["op"] == "denied"], [x for x in dump["log"] if x["op"] == "denied"])
        Bc, pb = device(p, b, None, errs=errs)
        pb.set_viewport_size({"width": 1280, "height": 800})
        pb.goto(BASE); pb.wait_for_timeout(300)
        sign_in(pb); pb.wait_for_timeout(600)
        check("second device: sees the list after signing in", set(ks[:2]) <= set(local(pb).get("saved", {}).keys()), local(pb).get("saved"))
        # laptop removes one, phone is open on another page
        pa.goto(BASE + "#/study"); pa.wait_for_timeout(200)
        pb.goto(BASE + "#/schools"); pb.wait_for_timeout(300)
        toggle_school(pb, ks[0]); pb.wait_for_timeout(2600)
        check("live sync: a removal on the laptop reaches the open phone", ks[0] not in local(pa).get("saved", {}), list(local(pa).get("saved", {}).keys()))
        check("two devices: no script errors", not real_errors(errs), real_errors(errs))
        A.close(); Bc.close()

    # ---------- removal made while the other device was closed comes back? ----------
    if want("resurrect"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300)
        ks = school_keys(pa, 3)
        for k in ks: toggle_school(pa, k); pa.wait_for_timeout(80)
        pa.wait_for_timeout(400)
        sign_in(pa); pa.wait_for_timeout(1500)
        state_a = A.storage_state()
        A.close()  # phone closed
        Bc, pb = device(p, b, None, errs=errs)
        pb.goto(BASE); pb.wait_for_timeout(300); sign_in(pb); pb.wait_for_timeout(600)
        pb.goto(BASE + "#/schools"); pb.wait_for_timeout(300)
        toggle_school(pb, ks[1]); pb.wait_for_timeout(2600)  # laptop removes it
        check("setup: the removal reached the cloud", ks[1] not in (cloud() or {}).get("saved", {}), (cloud() or {}).get("saved"))
        Bc.close()
        # phone opens the site again later
        A2 = b.new_context(**D(p, "iPhone 14"), storage_state=state_a); install_routes(A2)
        pa2 = A2.new_page(); pa2.on("pageerror", lambda e: errs.append(str(e)))
        pa2.goto(BASE); pa2.wait_for_timeout(3000)
        check("reopened phone: a school removed on the laptop stays removed", ks[1] not in local(pa2).get("saved", {}), list(local(pa2).get("saved", {}).keys()))
        check("reopened phone: the cloud still has it removed", ks[1] not in (cloud() or {}).get("saved", {}), list((cloud() or {}).get("saved", {}).keys()))
        check("resurrect: no script errors", not real_errors(errs), real_errors(errs))
        A2.close()

    # ---------- quick taps while a write is on its way ----------
    if want("race"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs, latency=600)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1500)
        ks = school_keys(pa, 6)
        lost = []
        for k in ks:
            toggle_school(pa, k)
            pa.wait_for_timeout(1550)  # a student tapping Save on a school every second and a half
        pa.wait_for_timeout(3500)
        l = set(local(pa).get("saved", {}).keys()); c = set(((cloud() or {}).get("saved") or {}).keys())
        check("quick taps: every school stays saved on the phone", set(ks) <= l, sorted(set(ks) - l))
        check("quick taps: every school reaches the account", set(ks) <= c, sorted(set(ks) - c))
        check("race: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- typing in a search box while a change arrives from another device ----------
    # (Since v17 no text box on the site syncs; a search box is where a redraw could still interrupt typing.)
    if want("typing"):
        server("/__fake/reset", {})
        errs = []
        X, ta = device(p, b, None, errs=errs); ta.set_viewport_size({"width": 1280, "height": 800})
        ta.goto(BASE); ta.wait_for_timeout(300); sign_in(ta); ta.wait_for_timeout(1200)
        Y, py = device(p, b, "iPhone 14", errs=errs); py.goto(BASE); py.wait_for_timeout(300); sign_in(py); py.wait_for_timeout(1200)
        ks = school_keys(py, 2)
        ta.goto(BASE + "#/study/terms"); ta.wait_for_timeout(400)
        ta.locator("#tq").click()
        ta.evaluate("()=>{document.getElementById('tq').__same=1}")  # a redraw would replace the box with a new one
        typed = ""
        for i, chunk in enumerate(["kan", "sei"]):
            ta.keyboard.type(chunk, delay=60); typed += chunk
            toggle_school(py, ks[i]); ta.wait_for_timeout(2600)  # the phone's save arrives while the laptop types
        foc = ta.evaluate("()=>!!document.activeElement&&document.activeElement.id==='tq'")
        same = ta.evaluate("()=>document.getElementById('tq').__same===1")
        val = ta.locator("#tq").input_value()
        check("typing in a search box: it keeps focus while the account syncs", foc, foc)
        check("typing in a search box: the text is intact", val == typed, repr(val))
        check("typing in a search box: the box isn't redrawn mid-word (Japanese and Burmese input stay intact)", same, same)
        check("typing: no script errors", not real_errors(errs), real_errors(errs))
        X.close(); Y.close()

    # ---------- a change made before Firebase has arrived (slow connection, returning user) ----------
    if want("slowboot"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1500)
        pa.goto(BASE + "#/study/apply"); pa.wait_for_timeout(300)
        tick_doc(pa, 0); pa.wait_for_timeout(2600)
        state = A.storage_state(); A.close()
        A3 = b.new_context(**D(p, "iPhone 14"), storage_state=state)
        install_routes(A3)
        A3.add_init_script("window.__FAKE_SLOWLOAD=4000;")
        pa3 = A3.new_page(); pa3.on("pageerror", lambda e: errs.append(str(e)))
        pa3.goto(BASE + "#/study/apply"); pa3.wait_for_timeout(300)
        tick_doc(pa3, 1)
        pa3.wait_for_timeout(7000)
        dl = docs_on(local(pa3).get("docs")); dc = docs_on((cloud() or {}).get("docs"))
        check("slow connection: a tick made before sign-in finished is kept", {"0", "1"} <= dl, sorted(dl))
        check("slow connection: the tick still shows after sign-in finished", pa3.locator('input[data-doc="1"]').is_checked(), sorted(dl))
        check("slow connection: today's tick reaches the account", {"0", "1"} <= dc, sorted(dc))
        check("slowboot: no script errors", not real_errors(errs), real_errors(errs))
        A3.close()

    # ---------- sign out right after a change ----------
    if want("signout"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1500)
        ks = school_keys(pa, 1)
        toggle_school(pa, ks[0]); pa.wait_for_timeout(300)
        pa.click("#acct button"); pa.wait_for_selector('[data-act="signout"]'); pa.click('[data-act="signout"]')
        pa.wait_for_timeout(2500)
        check("sign out straight after saving: the save reaches the account", ks[0] in ((cloud() or {}).get("saved") or {}), (cloud() or {}).get("saved"))
        check("sign out: what you saved stays on this device", ks[0] in local(pa).get("saved", {}))
        A.close()
        # the same, but the save has already left the phone and the account hasn't answered yet
        server("/__fake/reset", {})
        A, pa = device(p, b, "iPhone 14", errs=errs, latency=1200)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(2500)
        ks = school_keys(pa, 1)
        toggle_school(pa, ks[0]); pa.wait_for_timeout(1700)
        pa.click("#acct button"); pa.wait_for_selector('[data-act="signout"]'); pa.click('[data-act="signout"]')
        pa.wait_for_timeout(4000)
        check("sign out while a save is on its way: the save reaches the account", ks[0] in ((cloud() or {}).get("saved") or {}), (cloud() or {}).get("saved"))
        check("sign out while a save is on its way: signed out", pa.locator("#acct button.in").count() == 0)
        check("signout: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- delete account data ----------
    if want("delete"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300)
        ks = school_keys(pa, 1); toggle_school(pa, ks[0]); pa.wait_for_timeout(400)
        sign_in(pa); pa.wait_for_timeout(1500)
        pa.click("#acct button"); pa.wait_for_selector('[data-act="delcloud"]'); pa.click('[data-act="delcloud"]')
        pa.wait_for_timeout(300)
        btns = pa.eval_on_selector_all("#dlg button", "b=>b.map(x=>x.textContent)")
        pa.click("#dlg .btn:not(.ghost)") if pa.locator("#dlg .btn:not(.ghost)").count() else None
        pa.wait_for_timeout(1500)
        check("delete account data: the cloud record is gone", cloud() is None, cloud())
        check("delete account data: signed out", pa.locator("#acct button.in").count() == 0)
        check("delete account data: the device keeps its list", ks[0] in local(pa).get("saved", {}))
        check("delete: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- storage blocked (some private modes, some in-app browsers) ----------
    if want("nostorage"):
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs, extra_init="Object.defineProperty(window,'localStorage',{get(){throw new DOMException('denied','SecurityError')}});")
        pa.goto(BASE + "#/schools/list"); pa.wait_for_timeout(500)
        warn = pa.locator(".warn").count()
        check("blocked storage: the page warns that nothing is kept", warn > 0)
        ks = school_keys(pa, 1); toggle_school(pa, ks[0]); pa.wait_for_timeout(300)
        check("blocked storage: saving still works for this visit", pa.locator(f'[data-act="save"][data-k="{ks[0]}"][aria-pressed="true"]').count() == 1)
        check("nostorage: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- in-app browsers ----------
    if want("inapp"):
        for label, ua in [("Facebook iOS", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/520.0.0.40.104;FBBV/700000000;FBDV/iPhone15,2;FBMD/iPhone;FBSN/iOS;FBSV/18.5;FBSS/3;FBID/phone;FBLC/en_US;FBOP/5]"),
                          ("Messenger Android", "Mozilla/5.0 (Linux; Android 14; SM-A546E Build/UP1A.231005.007; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/140.0.0.0 Mobile Safari/537.36 [FB_IAB/Orca-Android;FBAV/480.0.0.40.110;]"),
                          ("Viber iOS", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Viber/25.6.0"),
                          ("TikTok iOS", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 musical_ly_40.1.0 JsSdk/2.0 NetType/WIFI Channel/App Store ByteLocale/en Region/MM BytedanceWebview/d8a21c6"),
                          ("Telegram iOS", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"),
                          ]:
            ctx = b.new_context(**{**D(p, "iPhone 14"), "user_agent": ua}); install_routes(ctx)
            pg = ctx.new_page(); pg.goto(BASE); pg.wait_for_timeout(300)
            pg.click("#acct button"); pg.wait_for_timeout(400)
            inapp = pg.locator(".dlg.inapp").count() > 0
            expect = label != "Telegram iOS"
            check(f"in-app browser ({label}): {'shows Open in your browser' if expect else 'normal sign-in'}", inapp == expect, f"inapp dialog shown={inapp}")
            ctx.close()

    # ---------- a new device with its own items meets an account that has items ----------
    if want("union"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300)
        ks = school_keys(pa, 4)
        toggle_school(pa, ks[0]); pa.wait_for_timeout(400); sign_in(pa); pa.wait_for_timeout(1500); A.close()
        Bc, pb = device(p, b, None, errs=errs); pb.set_viewport_size({"width": 1366, "height": 768})
        pb.goto(BASE); pb.wait_for_timeout(300)
        toggle_school(pb, ks[1]) if pb.url.endswith("/schools") else None
        pb.goto(BASE + "#/schools"); pb.wait_for_timeout(300); toggle_school(pb, ks[1]); pb.wait_for_timeout(400)
        sign_in(pb); pb.wait_for_timeout(1800)
        l = set(local(pb).get("saved", {}).keys()); c = set(((cloud() or {}).get("saved") or {}).keys())
        check("new device: its own items and the account's items are combined", {ks[0], ks[1]} <= l and {ks[0], ks[1]} <= c, (sorted(l), sorted(c)))
        check("union: no script errors", not real_errors(errs), real_errors(errs))
        Bc.close()

    # ---------- both devices open, both save at about the same time ----------
    if want("concurrent"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs, latency=300)
        Bc, pb = device(p, b, None, errs=errs, latency=300); pb.set_viewport_size({"width": 1280, "height": 800})
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1200)
        pb.goto(BASE); pb.wait_for_timeout(300); sign_in(pb); pb.wait_for_timeout(1200)
        ks = school_keys(pa, 4); school_keys(pb, 1)
        toggle_school(pa, ks[0]); toggle_school(pb, ks[1]); pa.wait_for_timeout(5000)
        la = set(local(pa).get("saved", {}).keys()); lb = set(local(pb).get("saved", {}).keys()); c = set(((cloud() or {}).get("saved") or {}).keys())
        ok = {ks[0], ks[1]} <= la and {ks[0], ks[1]} <= lb and {ks[0], ks[1]} <= c
        check("both devices save at once: both schools end up everywhere", ok, (sorted(la), sorted(lb), sorted(c)))
        # document ticks: the phone ticks one document while the laptop ticks another
        pa.goto(BASE + "#/study/apply"); pb.goto(BASE + "#/study/apply"); pa.wait_for_timeout(400)
        tick_doc(pa, 0); tick_doc(pb, 1)
        pa.wait_for_timeout(5000)
        dc = docs_on((cloud() or {}).get("docs"))
        check("document ticks made on two devices are both kept", {"0", "1"} <= dc, sorted(dc))
        check("the phone shows the laptop's tick", pa.locator('input[data-doc="1"]').is_checked(), sorted(docs_on(local(pa).get("docs"))))
        n0 = len([x for x in server("/__fake/dump")["log"] if x["op"] == "set"]); pa.wait_for_timeout(5000)
        n1 = len([x for x in server("/__fake/dump")["log"] if x["op"] == "set"])
        check("no endless writing back and forth when nothing changes", n1 == n0, f"{n1 - n0} writes in 5 idle seconds")
        check("concurrent: no script errors", not real_errors(errs), real_errors(errs))
        A.close(); Bc.close()

    # ---------- formula practice: quick taps on flashcards ----------
    if want("flashcards"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs, latency=500)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1200)
        pa.goto(BASE + "#/study"); pa.wait_for_timeout(400)
        pa.click('[data-act="ffilt"]'); pa.click('[data-act="fmode"][data-v="cards"]'); pa.wait_for_timeout(300)
        n = 0
        for i in range(12):
            if pa.locator('[data-act="fshow"]').count(): pa.click('[data-act="fshow"]')
            pa.wait_for_timeout(150)
            if pa.locator('[data-act="fknow"]').count(): pa.click('[data-act="fknow"]'); n += 1
            pa.wait_for_timeout(500)
        pa.wait_for_timeout(4000)
        lf = local(pa).get("frec", {}); cf = (cloud() or {}).get("frec") or {}
        tl = sum(v.get("k", 0) for v in lf.values()); tc = sum(v.get("k", 0) for v in cf.values())
        check("flashcards: every 'I know it' is counted on the phone", tl == n, f"{tl} of {n}")
        check("flashcards: every 'I know it' reaches the account", tc == n, f"{tc} of {n}")
        check("flashcards: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- offline when the site opens, then back online ----------
    if want("offline"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1200)
        state = A.storage_state(); A.close()
        A2 = b.new_context(**D(p, "iPhone 14"), storage_state=state); install_routes(A2)
        A2.add_init_script("window.__FAKE_OFFLINE=true;")
        pa2 = A2.new_page(); pa2.on("pageerror", lambda e: errs.append(str(e)))
        pa2.goto(BASE); pa2.wait_for_timeout(1500)
        ks = school_keys(pa2, 1); toggle_school(pa2, ks[0]); pa2.wait_for_timeout(2000)
        pa2.evaluate("window.__FAKE_OFFLINE=false; window.dispatchEvent(new Event('online'))"); pa2.wait_for_timeout(3000)
        check("offline start: a save made offline reaches the account once back online", ks[0] in ((cloud() or {}).get("saved") or {}), (cloud() or {}).get("saved"))
        check("offline: no script errors", not real_errors(errs), real_errors(errs))
        A2.close()

    # ---------- a second person signs in on the same phone ----------
    if want("otheruser"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1000)
        ks = school_keys(pa, 2); toggle_school(pa, ks[0]); pa.wait_for_timeout(2500)
        pa.click("#acct button"); pa.click('[data-act="signout"]'); pa.wait_for_timeout(1000)
        pa.evaluate("""window.__FAKE_SIGNIN_USER={uid:'student-2',email:'s2@example.com',displayName:'Su Su',photoURL:''}""")
        sign_in(pa); pa.wait_for_timeout(1500)
        c2 = cloud("student-2") or {}; c1 = cloud("student-1") or {}
        check("second account on the same phone: it does not get the first account's list (v20)", ks[0] not in (c2.get("saved") or {}), c2.get("saved"))
        check("second account: the first account is untouched", list((c1.get("saved") or {}).keys()) == [ks[0]], c1.get("saved"))
        check("otheruser: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- review 2: deleted account data must not come back from another open device ----------
    if want("delete2"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        Bc, pb = device(p, b, None, errs=errs); pb.set_viewport_size({"width": 1280, "height": 800})
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1000)
        ks = school_keys(pa, 2); toggle_school(pa, ks[0]); pa.wait_for_timeout(2500)
        pb.goto(BASE); pb.wait_for_timeout(300); sign_in(pb); pb.wait_for_timeout(1500)
        pa.click("#acct button"); pa.click('[data-act="delcloud"]'); pa.wait_for_timeout(300); pa.click("#dlg .btn:not(.ghost)"); pa.wait_for_timeout(1500)
        pb.goto(BASE + "#/schools"); pb.wait_for_timeout(300); toggle_school(pb, ks[1]); pb.wait_for_timeout(3000)
        check("after deleting on the phone, the laptop doesn't bring the record back", cloud() is None, cloud())
        check("the laptop is signed out after the deletion", pb.locator("#acct button.in").count() == 0)
        # the laptop was closed and opens later
        check("delete2: no script errors", not real_errors(errs), real_errors(errs))
        A.close(); Bc.close()

    # ---------- review 3: a refused write is not retried in a loop ----------
    if want("denyloop"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1500)
        ks = school_keys(pa, 1)
        pa.evaluate("window.__FAKE_DENY=true"); toggle_school(pa, ks[0]); pa.wait_for_timeout(9000)
        n = pa.evaluate("globalThis.__FFB.denied||0")
        check("a refused write is tried once, not again and again", n <= 2, f"{n} attempts in 9 s")
        pa.evaluate("window.__FAKE_DENY=false")
        check("denyloop: no script errors", not real_errors(errs), real_errors(errs))
        A.close()

    # ---------- review 5: sync starts again after a failed start without an 'online' event ----------
    if want("retry"):
        server("/__fake/reset", {})
        errs = []
        A, pa = device(p, b, "iPhone 14", errs=errs)
        pa.goto(BASE); pa.wait_for_timeout(300); sign_in(pa); pa.wait_for_timeout(1200)
        state = A.storage_state(); A.close()
        A2 = b.new_context(**D(p, "iPhone 14"), storage_state=state); install_routes(A2)
        A2.add_init_script("window.__FAKE_OFFLINE=true;")
        pa2 = A2.new_page(); pa2.on("pageerror", lambda e: errs.append(str(e)))
        pa2.goto(BASE); pa2.wait_for_timeout(1500)
        ks = school_keys(pa2, 1); toggle_school(pa2, ks[0]); pa2.wait_for_timeout(500)
        pa2.evaluate("window.__FAKE_OFFLINE=false"); pa2.wait_for_timeout(9000)
        check("weak signal: sync recovers by itself and the save reaches the account", ks[0] in ((cloud() or {}).get("saved") or {}), (cloud() or {}).get("saved"))
        check("retry: no script errors", not real_errors(errs), real_errors(errs))
        A2.close()

    # ---------- review 2.1: two tabs on one laptop, ticking in one while the other merges a change ----------
    if want("twotabs"):
        server("/__fake/reset", {})
        errs = []
        X, ta = device(p, b, None, errs=errs); ta.set_viewport_size({"width": 1280, "height": 800})
        ta.goto(BASE); ta.wait_for_timeout(300); sign_in(ta); ta.wait_for_timeout(1200)
        tb = X.new_page(); tb.set_viewport_size({"width": 1280, "height": 800}); tb.on("pageerror", lambda e: errs.append(str(e)))
        tb.goto(BASE + "#/study/apply"); tb.wait_for_timeout(2000)
        Y, py = device(p, b, "iPhone 14", errs=errs); py.goto(BASE); py.wait_for_timeout(300); sign_in(py); py.wait_for_timeout(1200)
        ks = school_keys(py, 2)
        ta.evaluate("location.hash = '#/schools'"); ta.wait_for_timeout(300)  # inside the open page, as a student's tap; goto would load the site again
        tb.bring_to_front()
        toggle_school(py, ks[0])
        ta.wait_for_timeout(300)
        ta.click('[data-act="dmore"]'); ta.wait_for_timeout(200)  # v19: the list opens with ten schools
        aks = ta.eval_on_selector_all('[data-act="save"]', "els=>els.map(e=>e.getAttribute('data-k'))")[2:11]
        # the student ticks documents in tab B while tab A keeps saving schools (each save rewrites the stored copy)
        for i in range(9):
            tick_doc(tb, i); tb.wait_for_timeout(120)
            ta.click(f'[data-act="save"][data-k="{aks[i]}"]')
        tb.wait_for_timeout(3500)
        want_docs = {str(i) for i in range(9)}
        dl = docs_on(local(tb).get("docs")); dc = docs_on((cloud() or {}).get("docs"))
        check("two tabs: no tick made in one tab is lost when the other tab syncs", want_docs <= dl, sorted(want_docs - dl))
        check("two tabs: the ticks reach the account", want_docs <= dc, sorted(want_docs - dc))
        check("two tabs: the phone's save shows in both tabs", ks[0] in local(tb).get("saved", {}), list(local(tb).get("saved", {}).keys()))
        lb = set(local(tb).get("saved", {}).keys()); cs = set(((cloud() or {}).get("saved") or {}).keys())
        check("two tabs: every school saved in tab A is kept, on the device and in the account", set(aks) <= lb and set(aks) <= cs, (sorted(set(aks) - lb), sorted(set(aks) - cs)))
        check("twotabs: no script errors", not real_errors(errs), real_errors(errs))
        X.close(); Y.close()

    # ---------- review 2.4: the first click after typing works while a sync is waiting ----------
    if want("clickafter"):
        server("/__fake/reset", {})
        errs = []
        X, ta = device(p, b, None, errs=errs); ta.set_viewport_size({"width": 1280, "height": 800})
        ta.goto(BASE); ta.wait_for_timeout(300); sign_in(ta); ta.wait_for_timeout(1200)
        Y, py = device(p, b, "iPhone 14", errs=errs); py.goto(BASE); py.wait_for_timeout(300); sign_in(py); py.wait_for_timeout(1200)
        ks = school_keys(py, 1)
        ta.goto(BASE + "#/study/terms"); ta.wait_for_timeout(400)
        ta.locator("#tq").click(); ta.keyboard.type("kansei", delay=20)
        toggle_school(py, ks[0]); ta.wait_for_timeout(2800)  # the phone's save arrives while the laptop is in the search box
        link = ta.locator('#main a[href="/study/apply"]').first
        link.evaluate("e=>e.scrollIntoView({block:'center'})"); ta.wait_for_timeout(100)
        box = link.bounding_box()
        ta.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); ta.mouse.down(); ta.wait_for_timeout(120); ta.mouse.up()
        ta.wait_for_timeout(500)
        check("first click after typing still works when a sync was waiting", ta.evaluate("location.pathname") == "/study/apply", ta.evaluate("location.pathname"))
        check("clickafter: no script errors", not real_errors(errs), real_errors(errs))
        X.close(); Y.close()

    # ---------- two fresh tabs, nothing stored yet: the first saves of one must not blank the other ----------
    if want("freshtabs"):
        errs = []
        X, ta = device(p, b, None, errs=errs); ta.set_viewport_size({"width": 1280, "height": 800})
        tb = X.new_page(); tb.on("pageerror", lambda e: errs.append(str(e)))
        ta.goto(BASE + "#/schools"); tb.goto(BASE + "#/study/apply"); ta.wait_for_timeout(500); tb.wait_for_timeout(500)
        tick_doc(tb, 0); tb.wait_for_timeout(600)
        k = ta.eval_on_selector_all('[data-act="save"]', "els=>els.map(e=>e.getAttribute('data-k'))")[0]
        ta.click(f'[data-act="save"][data-k="{k}"]'); ta.wait_for_timeout(800)
        tick_doc(tb, 1); tb.wait_for_timeout(800)
        st = local(tb); dl = docs_on(st.get("docs"))
        check("fresh tabs: ticks made in one tab survive the other tab's first save", {"0", "1"} <= dl and tb.locator('input[data-doc="0"]').is_checked(), sorted(dl))
        check("fresh tabs: the other tab's saved school is kept", k in st.get("saved", {}), list(st.get("saved", {}).keys()))
        check("freshtabs: no script errors", not real_errors(errs), real_errors(errs))
        X.close()

    # ---------- two students, one device (v20) ----------
    if want("shared"):
        server("/__fake/reset", {})
        errs = []
        UA = {"uid": "student-a", "email": "a@example.com", "displayName": "Student A", "photoURL": ""}
        UB = {"uid": "student-b", "email": "b@example.com", "displayName": "Student B", "photoURL": ""}
        who = lambda pg, u: pg.evaluate("u=>{window.__FAKE_SIGNIN_USER=u}", u)
        out = lambda pg, act="signout": (pg.click("#acct button"), pg.wait_for_selector(f'[data-act="{act}"]'), pg.click(f'[data-act="{act}"]'), pg.wait_for_timeout(2500))
        X, px = device(p, b, "iPhone 14", errs=errs)
        ks = school_keys(px, 4)
        who(px, UA); sign_in(px); pg = px
        toggle_school(px, ks[0]); toggle_school(px, ks[1]); px.wait_for_timeout(2500)
        check("shared device: A's list reaches A's account", {ks[0], ks[1]} <= set((cloud("student-a") or {}).get("saved", {})), cloud("student-a"))
        out(px)
        toggle_school(px, ks[2]); px.wait_for_timeout(800)  # the next person saves one before signing in
        who(px, UB); sign_in(px); px.wait_for_timeout(2500)
        cb = set((cloud("student-b") or {}).get("saved", {})); lb = set(local(px).get("saved", {}))
        check("shared device: A's list is not copied into B's account", not ({ks[0], ks[1]} & cb), sorted(cb))
        check("shared device: A's list is off the device once B signs in", not ({ks[0], ks[1]} & lb), sorted(lb))
        check("shared device: what B saved before signing in is kept", ks[2] in cb and ks[2] in lb, (sorted(cb), sorted(lb)))
        out(px)
        who(px, UA); sign_in(px); px.wait_for_timeout(2500)
        ca = set((cloud("student-a") or {}).get("saved", {})); la = set(local(px).get("saved", {}))
        check("shared device: A signs in again and has A's list, without B's", {ks[0], ks[1]} <= la and ks[2] not in la and ks[2] not in ca, (sorted(la), sorted(ca)))
        out(px, "signoutclear")
        st = local(px)
        check("sign out and clear: nothing saved is left on the device", not st.get("saved") and not px.evaluate("localStorage.getItem('wandering-eric:sync')"), st.get("saved"))
        check("sign out and clear: the account keeps its list", {ks[0], ks[1]} <= set((cloud("student-a") or {}).get("saved", {})), cloud("student-a"))
        who(px, UA); sign_in(px); px.wait_for_timeout(2500)
        check("sign out and clear: signing in again brings the list back", {ks[0], ks[1]} <= set(local(px).get("saved", {})), local(px).get("saved"))
        # a device that last signed in before v20 has no owner note; the sync record says whose items it holds
        out(px); px.evaluate("localStorage.removeItem('wandering-eric:owner')")
        who(px, UB); sign_in(px); px.wait_for_timeout(2500)
        cb = set((cloud("student-b") or {}).get("saved", {}))
        check("shared device: also safe on a device signed in before this version", not ({ks[0], ks[1]} & cb), sorted(cb))
        check("shared: no script errors", not real_errors(errs), real_errors(errs))
        X.close()
    b.close()

fails = [r for r in RESULTS if not r[1]]
print(f"\n{len(RESULTS) - len(fails)} of {len(RESULTS)} passed")
sys.exit(1 if fails else 0)
