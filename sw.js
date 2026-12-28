/* Keeps a copy of the last page that loaded, so the guide still opens when the connection drops.
   The network is always tried first; the copy is used only when the network fails. Nothing else is stored. */
var C = "wandering-eric-page-v1";
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) {
  var r = e.request;
  if (r.method !== "GET" || r.mode !== "navigate") return;
  var u = new URL(r.url);
  if (u.origin !== self.location.origin || (u.pathname !== "/" && u.pathname !== "/index.html")) return;
  e.respondWith(fetch(r).then(function (res) {
    if (res.ok) { var c = res.clone(); e.waitUntil(caches.open(C).then(function (k) { return k.put("/", c); })); }
    return res;
  }).catch(function () {
    return caches.match("/", { cacheName: C }).then(function (m) { return m || Response.error(); });
  }));
});
