// Service Worker：サイトのページ・データ・構造の絵を保存して、オフラインでも診断と図鑑が動くようにする。
// このファイルは scripts/build.py が作ります（直接書きかえないでください。もとは scripts/sw.template.js）。
const VERSION = "__VERSION__";
const ASSETS = __ASSETS__;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

// ページ・JS・CSS・データは「ネットを先に見る」：つながっていれば、いつも新しい版を出す。
// つながらないときだけ、保存した版を出す。絵はほとんど変わらないので、保存した版を先に出す。
const FRESH = /\.(html|js|css|json|webmanifest)$|\/$/;

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) return; // 出典リンクなど外のページはそのまま
  if (event.request.mode === "navigate" || FRESH.test(url.pathname)) {
    event.respondWith(
      fetch(event.request, { cache: "no-cache" })
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(VERSION).then((c) => c.put(event.request, copy)).catch(() => {});
          }
          return res;
        })
        // ?a=h2o や ?from=share がついていても、同じページの保存した版を出す
        .catch(() => caches.match(event.request, { ignoreSearch: true }).then((hit) => hit || Response.error())),
    );
    return;
  }
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((hit) => hit || fetch(event.request)),
  );
});
