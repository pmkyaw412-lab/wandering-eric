/* Keeps a copy of the last page that loaded and its script (site.js, v34), so the guide still opens when the
   connection drops. The network is always tried first; the copy is used only when the network fails. Nothing else is stored. */
var C = "wandering-eric-page-v2"; /* v34: a new name, because pages and scripts kept before then do not fit the new addresses */
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(Promise.all([caches.delete("wandering-eric-page-v1"), self.clients.claim()])); });
self.addEventListener("fetch", function (e) {
  var r = e.request, u = new URL(r.url), key;
  if (r.method !== "GET" || u.origin !== self.location.origin) return;
  /* v34: every page of the site is the same program, so one copy of whichever was opened last serves them all */
  if (r.mode === "navigate" && /^\/((index|steps|study|schools|scholarships|class|blog|faq|privacy|write)(\/[a-z\/]*)?(\.html)?)?$/.test(u.pathname)) key = "/";
  else if (u.pathname === "/site.js") key = "/site.js"; /* whatever ?v= it was asked for with: one copy is kept */
  else return;
  e.respondWith(fetch(r).then(function (res) {
    if (res.ok) { var c = res.clone(); e.waitUntil(caches.open(C).then(function (k) { return k.put(key, c); })); }
    return res;
  }).catch(function () {
    return caches.match(key, { cacheName: C }).then(function (m) { return m || Response.error(); });
  }));
});
