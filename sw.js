// Service Worker：サイトのページ・データ・構造の絵を保存して、オフラインでも診断と図鑑が動くようにする。
// このファイルは scripts/build.py が作ります（直接書きかえないでください。もとは scripts/sw.template.js）。
const VERSION = "bunshindan-feb5284ef850";
const ASSETS = ["./","css/style.css","logic.js","js/app.js","js/compat.js","js/zukan.js","data/molecules.json","data/reactions.json","data/elements.json","data/questions.json","manifest.webmanifest","icons/icon.svg","icons/icon-192.png","icons/icon-512.png","img/mol/h2o.svg","img/mol/h2.svg","img/mol/o2.svg","img/mol/o3.svg","img/mol/n2.svg","img/mol/co2.svg","img/mol/he.svg","img/mol/nacl.svg","img/mol/nh3.svg","img/mol/ch4.svg","img/mol/ethanol.svg","img/mol/acetic.svg","img/mol/glucose.svg","img/mol/sucrose.svg","img/mol/caffeine.svg","img/mol/h2o2.svg","img/mol/nahco3.svg","img/mol/caco3.svg","img/mol/vitc.svg","img/mol/glu.svg","img/mol/ethylene.svg","img/mol/limonene.svg","img/mol/vanillin.svg","img/mol/bcarotene.svg","img/mol/curcumin.svg","img/mol/co.svg","img/mol/propane.svg","img/mol/butane.svg","img/mol/octane.svg","img/mol/methanol.svg","img/mol/acetone.svg","img/mol/hcl.svg","img/mol/naoh.svg","img/mol/cao.svg","img/mol/caoh2.svg","img/mol/na2co3.svg","img/mol/naclo.svg","img/mol/cl2.svg","img/mol/so2.svg","img/mol/h2s.svg","img/mol/h2so4.svg","img/mol/fe.svg","img/mol/fe2o3.svg","img/mol/mg.svg","img/mol/mgo.svg","img/mol/sio2.svg","img/mol/kcl.svg","img/mol/naf.svg","img/mol/ne.svg","img/mol/ar.svg","img/mol/n2o.svg","img/mol/urea.svg","img/mol/fructose.svg","img/mol/lactose.svg","img/mol/citric.svg","img/mol/lactic.svg","img/mol/capsaicin.svg","img/mol/menthol.svg","img/mol/aspirin.svg","img/mol/theobromine.svg","img/mol/glycine.svg","img/mol/glycerol.svg","img/mol/chlorophyll.svg","img/mol/naphthalene.svg","img/mol/naoac.svg","m/acetic/","m/acetone/","m/ar/","m/aspirin/","m/bcarotene/","m/butane/","m/caco3/","m/caffeine/","m/cao/","m/caoh2/","m/capsaicin/","m/ch4/","m/chlorophyll/","m/citric/","m/cl2/","m/co/","m/co2/","m/curcumin/","m/ethanol/","m/ethylene/","m/fe/","m/fe2o3/","m/fructose/","m/glu/","m/glucose/","m/glycerol/","m/glycine/","m/h2/","m/h2o/","m/h2o2/","m/h2s/","m/h2so4/","m/hcl/","m/he/","m/kcl/","m/lactic/","m/lactose/","m/limonene/","m/menthol/","m/methanol/","m/mg/","m/mgo/","m/n2/","m/n2o/","m/na2co3/","m/nacl/","m/naclo/","m/naf/","m/nahco3/","m/naoac/","m/naoh/","m/naphthalene/","m/ne/","m/nh3/","m/o2/","m/o3/","m/octane/","m/propane/","m/sio2/","m/so2/","m/sucrose/","m/theobromine/","m/urea/","m/vanillin/","m/vitc/","zukan/"];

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
