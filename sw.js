// Service Worker：サイトのページ・データ・構造の絵を保存して、オフラインでも診断と図鑑が動くようにする。
// このファイルは scripts/build.py が作ります（直接書きかえないでください。もとは scripts/sw.template.js）。
const VERSION = "bunshindan-de71a4819343";
const ASSETS = ["./","css/style.css","logic.js","js/app.js","js/compat.js","js/zukan.js","data/molecules.json","data/reactions.json","data/elements.json","data/questions.json","data/types.json","manifest.webmanifest","icons/icon.svg","icons/icon-192.png","icons/icon-512.png","fonts/mplus-rounded-500.woff2","fonts/mplus-rounded-800.woff2","fonts/mplus-rounded-900.woff2","img/hakase/hakase-smile.webp","img/hakase/hakase-hmm.webp","img/hakase/hakase-laugh.webp","img/hakase/flask.webp","img/mol/h2o.svg","img/mol/h2.svg","img/mol/o2.svg","img/mol/o3.svg","img/mol/n2.svg","img/mol/co2.svg","img/mol/he.svg","img/mol/nacl.svg","img/mol/nh3.svg","img/mol/ch4.svg","img/mol/ethanol.svg","img/mol/acetic.svg","img/mol/glucose.svg","img/mol/sucrose.svg","img/mol/caffeine.svg","img/mol/h2o2.svg","img/mol/nahco3.svg","img/mol/caco3.svg","img/mol/vitc.svg","img/mol/glu.svg","img/mol/ethylene.svg","img/mol/limonene.svg","img/mol/vanillin.svg","img/mol/bcarotene.svg","img/mol/curcumin.svg","img/mol/co.svg","img/mol/propane.svg","img/mol/butane.svg","img/mol/octane.svg","img/mol/methanol.svg","img/mol/acetone.svg","img/mol/hcl.svg","img/mol/naoh.svg","img/mol/cao.svg","img/mol/caoh2.svg","img/mol/na2co3.svg","img/mol/naclo.svg","img/mol/cl2.svg","img/mol/so2.svg","img/mol/h2s.svg","img/mol/h2so4.svg","img/mol/fe.svg","img/mol/fe2o3.svg","img/mol/mg.svg","img/mol/mgo.svg","img/mol/sio2.svg","img/mol/kcl.svg","img/mol/naf.svg","img/mol/ne.svg","img/mol/ar.svg","img/mol/n2o.svg","img/mol/urea.svg","img/mol/fructose.svg","img/mol/lactose.svg","img/mol/citric.svg","img/mol/lactic.svg","img/mol/capsaicin.svg","img/mol/menthol.svg","img/mol/aspirin.svg","img/mol/theobromine.svg","img/mol/glycine.svg","img/mol/glycerol.svg","img/mol/chlorophyll.svg","img/mol/naphthalene.svg","img/mol/naoac.svg","img/mol/kr.svg","img/mol/xe.svg","img/mol/f2.svg","img/mol/no.svg","img/mol/no2.svg","img/mol/so3.svg","img/mol/acetylene.svg","img/mol/ethane.svg","img/mol/benzene.svg","img/mol/i2.svg","img/mol/br2.svg","img/mol/carbon.svg","img/mol/sulfur.svg","img/mol/cu.svg","img/mol/zn.svg","img/mol/al.svg","img/mol/au.svg","img/mol/na.svg","img/mol/k.svg","img/mol/ca.svg","img/mol/si.svg","img/mol/tio2.svg","img/mol/al2o3.svg","img/mol/cuo.svg","img/mol/zno.svg","img/mol/hno3.svg","img/mol/h3po4.svg","img/mol/h2co3.svg","img/mol/koh.svg","img/mol/nh4cl.svg","img/mol/nh4no3.svg","img/mol/kno3.svg","img/mol/cuso4.svg","img/mol/caso4.svg","img/mol/cacl2.svg","img/mol/agno3.svg","img/mol/mno2.svg","img/mol/ki.svg","img/mol/maltose.svg","img/mol/galactose.svg","img/mol/xylitol.svg","img/mol/formic.svg","img/mol/oxalic.svg","img/mol/malic.svg","img/mol/tartaric.svg","img/mol/butyric.svg","img/mol/benzoic.svg","img/mol/oleic.svg","img/mol/aspartame.svg","img/mol/msg.svg","img/mol/salicylic.svg","img/mol/acetaldehyde.svg","img/mol/cinnamaldehyde.svg","img/mol/eugenol.svg","img/mol/linalool.svg","img/mol/geraniol.svg","img/mol/isoamylacetate.svg","img/mol/ethylacetate.svg","img/mol/methylsalicylate.svg","img/mol/benzaldehyde.svg","img/mol/camphor.svg","img/mol/geosmin.svg","img/mol/pinene.svg","img/mol/allicin.svg","img/mol/piperine.svg","img/mol/aitc.svg","img/mol/lycopene.svg","img/mol/cyanidin.svg","img/mol/indigo.svg","img/mol/alizarin.svg","img/mol/astaxanthin.svg","img/mol/heme.svg","img/mol/bilirubin.svg","img/mol/retinal.svg","img/mol/luciferin.svg","img/mol/quinine.svg","img/mol/fluorescein.svg","img/mol/luminol.svg","img/mol/c60.svg","img/mol/retinol.svg","img/mol/thiamine.svg","img/mol/riboflavin.svg","img/mol/folic.svg","img/mol/vitd3.svg","img/mol/cholesterol.svg","img/mol/dopamine.svg","img/mol/serotonin.svg","img/mol/adrenaline.svg","img/mol/melatonin.svg","img/mol/atp.svg","img/mol/adenine.svg","img/mol/uricacid.svg","img/mol/theanine.svg","img/mol/acetaminophen.svg","img/mol/ibuprofen.svg","img/mol/penicillin.svg","img/mol/artemisinin.svg","img/mol/styrene.svg","img/mol/vinylchloride.svg","img/mol/propylene.svg","img/mol/ethyleneglycol.svg","img/mol/isopropanol.svg","img/mol/formaldehyde.svg","img/mol/nitroglycerin.svg","img/mol/hydrazine.svg","img/mol/toluene.svg","m/acetaldehyde/","m/acetaminophen/","m/acetic/","m/acetone/","m/acetylene/","m/adenine/","m/adrenaline/","m/agno3/","m/aitc/","m/al/","m/al2o3/","m/alizarin/","m/allicin/","m/ar/","m/artemisinin/","m/aspartame/","m/aspirin/","m/astaxanthin/","m/atp/","m/au/","m/bcarotene/","m/benzaldehyde/","m/benzene/","m/benzoic/","m/bilirubin/","m/br2/","m/butane/","m/butyric/","m/c60/","m/ca/","m/cacl2/","m/caco3/","m/caffeine/","m/camphor/","m/cao/","m/caoh2/","m/capsaicin/","m/carbon/","m/caso4/","m/ch4/","m/chlorophyll/","m/cholesterol/","m/cinnamaldehyde/","m/citric/","m/cl2/","m/co/","m/co2/","m/cu/","m/cuo/","m/curcumin/","m/cuso4/","m/cyanidin/","m/dopamine/","m/ethane/","m/ethanol/","m/ethylacetate/","m/ethylene/","m/ethyleneglycol/","m/eugenol/","m/f2/","m/fe/","m/fe2o3/","m/fluorescein/","m/folic/","m/formaldehyde/","m/formic/","m/fructose/","m/galactose/","m/geosmin/","m/geraniol/","m/glu/","m/glucose/","m/glycerol/","m/glycine/","m/h2/","m/h2co3/","m/h2o/","m/h2o2/","m/h2s/","m/h2so4/","m/h3po4/","m/hcl/","m/he/","m/heme/","m/hno3/","m/hydrazine/","m/i2/","m/ibuprofen/","m/indigo/","m/isoamylacetate/","m/isopropanol/","m/k/","m/kcl/","m/ki/","m/kno3/","m/koh/","m/kr/","m/lactic/","m/lactose/","m/limonene/","m/linalool/","m/luciferin/","m/luminol/","m/lycopene/","m/malic/","m/maltose/","m/melatonin/","m/menthol/","m/methanol/","m/methylsalicylate/","m/mg/","m/mgo/","m/mno2/","m/msg/","m/n2/","m/n2o/","m/na/","m/na2co3/","m/nacl/","m/naclo/","m/naf/","m/nahco3/","m/naoac/","m/naoh/","m/naphthalene/","m/ne/","m/nh3/","m/nh4cl/","m/nh4no3/","m/nitroglycerin/","m/no/","m/no2/","m/o2/","m/o3/","m/octane/","m/oleic/","m/oxalic/","m/penicillin/","m/pinene/","m/piperine/","m/propane/","m/propylene/","m/quinine/","m/retinal/","m/retinol/","m/riboflavin/","m/salicylic/","m/serotonin/","m/si/","m/sio2/","m/so2/","m/so3/","m/styrene/","m/sucrose/","m/sulfur/","m/tartaric/","m/theanine/","m/theobromine/","m/thiamine/","m/tio2/","m/toluene/","m/urea/","m/uricacid/","m/vanillin/","m/vinylchloride/","m/vitc/","m/vitd3/","m/xe/","m/xylitol/","m/zn/","m/zno/","zukan/"];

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
