// Guarda só a própria página (abre rápido e o Android aceita instalar).
// Os vídeos e a API do FxTwitter/vxTwitter sempre vêm da internet.
const CACHE = "baixador-x-v2";
const ARQUIVOS = ["./", "./index.html", "./manifest.webmanifest", "./icone-192.png", "./icone-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARQUIVOS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  // página nova primeiro; sem internet, usa a guardada
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        const copia = r.clone();
        caches.open(CACHE).then((c) => c.put(e.request.mode === "navigate" ? "./" : e.request, copia));
        return r;
      })
      .catch(() => caches.match(e.request.mode === "navigate" ? "./" : e.request))
  );
});
