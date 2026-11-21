// Müşteri sayfası: dosya seç → önizle ve ayarla → fiyatı gör → gönder →
// sıra numarası. Bütün yazılar diller.js'ten gelir.
(function () {
  "use strict";
  const { t, api, para, el } = ORTAK;

  const DESTEKLENEN = new Set([
    ".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff",
    ".doc", ".docx", ".ppt", ".pptx", ".zip",
  ]);
  const RESIM = new Set([".jpg", ".jpeg", ".png", ".tif", ".tiff"]);
  const KUCUK_GENISLIK = 120;      // resim dosyalarının tarama genişliği
  const KUCUK_RESIM_SINIRI = 60;   // en çok bu kadar küçük resim gösterilir
  const TARAMA_SINIRI = 500;       // bundan uzun belgede renk taranmaz

  const $ = (s) => document.querySelector(s);
  const eslesme = location.pathname.match(/^\/d\/([A-Za-z0-9_-]{8,40})\/?$/);
  const KOD = eslesme ? eslesme[1] : null;
  const BILGI_YOLU = KOD ? `/api/d/${KOD}` : "/api/sayfa";
  const YUKLE_YOLU = KOD ? `/api/d/${KOD}/yukle` : "/api/yukle";

  let dukkan = null;
  let secilenler = [];
  let sayac = 0;
  let gonderiliyor = false;

  // ------------------------------------------------------------ yardımcı
  function uzanti(ad) {
    const n = ad.lastIndexOf(".");
    return n >= 0 ? ad.slice(n).toLowerCase() : "";
  }
  function boyutYaz(bayt) {
    if (bayt >= 1024 * 1024) {
      return (bayt / 1048576).toLocaleString(ORTAK.dil(), { maximumFractionDigits: 1 }) + " MB";
    }
    return Math.max(1, Math.round(bayt / 1024)) + " KB";
  }
  function turBul(ad) {
    const u = uzanti(ad);
    if (!DESTEKLENEN.has(u)) return "yok";
    if (u === ".pdf") return "pdf";
    if (RESIM.has(u)) return "resim";
    if (u === ".zip") return "zip";
    return "ofis";
  }
  function hizmetAcik(deger) {
    return !dukkan || dukkan.hizmetler[deger] !== false;
  }
  function ilkAcik(liste) {
    return liste.find(hizmetAcik) || liste[0];
  }
  function durumYaz(metin, tur) {
    const d = $("#durum");
    d.hidden = !metin;
    d.textContent = metin || "";
    d.className = "durum" + (tur ? " " + tur : "");
  }
  function tuvaldenUrl(tuval) {
    return new Promise((coz) => {
      if (tuval.toBlob) {
        tuval.toBlob((b) => coz(b ? URL.createObjectURL(b) : tuval.toDataURL()), "image/jpeg", 0.8);
      } else coz(tuval.toDataURL("image/jpeg", 0.8));
    });
  }

  // ------------------------------------------------------------- pdf.js
  const PDFJS = "/vendor/pdfjs/";
  let pdfjsSozu = null;
  function pdfjsYukle() {
    if (!pdfjsSozu) {
      pdfjsSozu = import(PDFJS + "pdf.min.mjs").then((m) => {
        m.GlobalWorkerOptions.workerSrc = PDFJS + "pdf.worker.min.mjs";
        return m;
      }).catch(() => null);
    }
    return pdfjsSozu;
  }

  // genislik verilmezse program gibi 72 dpi × RENK_OLCEGI ölçekte çizer.
  async function sayfaCiz(belge, no, genislik) {
    const sayfa = await belge.getPage(no);
    const vp1 = sayfa.getViewport({ scale: 1 });
    const vp = sayfa.getViewport({ scale: genislik ? genislik / vp1.width : FIYAT.RENK_OLCEGI });
    const tuval = document.createElement("canvas");
    tuval.width = Math.max(1, Math.ceil(vp.width));
    tuval.height = Math.max(1, Math.ceil(vp.height));
    const ctx = tuval.getContext("2d", { willReadFrequently: true });
    // canvasContext verilince pdf.js ana iş parçacığında çizer; piksel
    // okumak (renk taraması) için bu gerekir.
    await sayfa.render({ canvasContext: ctx, viewport: vp }).promise;
    sayfa.cleanup();
    return { tuval, ctx };
  }

  async function pdfTara(s) {
    const pdfjs = await pdfjsYukle();
    if (!pdfjs) { s.tarama = "yok"; return bitir(s); }
    try {
      const veri = new Uint8Array(await s.dosya.arrayBuffer());
      const belge = await pdfjs.getDocument({
        data: veri, isEvalSupported: false, enableScripting: false,
        cMapUrl: PDFJS + "cmaps/", cMapPacked: true,
        standardFontDataUrl: PDFJS + "standard_fonts/", wasmUrl: PDFJS + "wasm/",
      }).promise;
      if (s.kaldirildi) { belge.loadingTask.destroy().catch(() => {}); return; }
      s.pdf = belge;
      s.sayfa = belge.numPages;
      s.renkli = [];
      const enCok = Math.min(belge.numPages, TARAMA_SINIRI);
      s.ilerleme = 0;
      kartGuncelle(s);
      toplamGuncelle();   // sayfa sayısı belli: siyah-beyaz fiyat artık kesin
      for (let i = 1; i <= enCok; i++) {
        if (s.kaldirildi) return;
        const { tuval, ctx } = await sayfaCiz(belge, i);
        const renkli = FIYAT.pikselRenkliMi(ctx.getImageData(0, 0, tuval.width, tuval.height).data);
        if (renkli) s.renkli.push(i);
        if (i <= KUCUK_RESIM_SINIRI) s.kucukler.push({ url: await tuvaldenUrl(tuval), renkli, no: i });
        s.ilerleme = i;
        if (i % 3 === 0 || i === enCok) kartGuncelle(s);
      }
      if (belge.numPages > enCok) s.renkli = null;
      s.tarama = "bitti";
    } catch (e) {
      s.sayfa = null;
      s.renkli = null;
      s.tarama = "yok";
      if (e && e.name === "PasswordException") s.hata = t("sifreli");
    }
    bitir(s);
  }

  async function resimTara(s) {
    s.sayfa = 1;
    try {
      const bmp = await createImageBitmap(s.dosya);
      const olcek = Math.min(1, KUCUK_GENISLIK / bmp.width);
      const tuval = document.createElement("canvas");
      tuval.width = Math.max(1, Math.round(bmp.width * olcek));
      tuval.height = Math.max(1, Math.round(bmp.height * olcek));
      const ctx = tuval.getContext("2d", { willReadFrequently: true });
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, tuval.width, tuval.height);
      ctx.drawImage(bmp, 0, 0, tuval.width, tuval.height);
      if (bmp.close) bmp.close();
      const renkli = FIYAT.pikselRenkliMi(ctx.getImageData(0, 0, tuval.width, tuval.height).data);
      s.renkli = renkli ? [1] : [];
      s.kucukler.push({ url: URL.createObjectURL(s.dosya), renkli, no: 1 });
    } catch (e) {
      s.renkli = null;   // ör. TIFF: tarayıcı açamaz; renk bilinmez
    }
    s.tarama = "bitti";
    bitir(s);
  }

  function bitir(s) {
    if (s.kaldirildi) return;
    kartGuncelle(s);
    toplamGuncelle();
  }

  // ------------------------------------------------------------ dosyalar
  function dosyaEkle(liste) {
    for (const dosya of liste) {
      const tur = turBul(dosya.name);
      const s = {
        no: ++sayac, dosya, tur,
        hata: tur === "yok" ? t("desteklenmiyor") :
              (dukkan && dosya.size > dukkan.limitMb * 1048576 ? t("buyuk") : ""),
        ayar: {
          renk: ilkAcik(["sb", "renkli"]),
          baski: ilkAcik(["tek", "cift"]),
          kagit: ilkAcik(["A4", "A3"]),
          kopya: 1,
        },
        sayfa: null, renkli: null, kucukler: [], pdf: null,
        tarama: (tur === "pdf" || tur === "resim") ? "suruyor" : "yok",
        ilerleme: 0,
      };
      secilenler.push(s);
      $("#liste").appendChild(kartOlustur(s));
      if (s.hata) s.tarama = "yok";
      else if (tur === "pdf") pdfTara(s);
      else if (tur === "resim") resimTara(s);
    }
    toplamGuncelle();
  }

  function dosyaKaldir(s) {
    s.kaldirildi = true;
    s.kucukler.forEach((k) => { if (k.url.startsWith("blob:")) URL.revokeObjectURL(k.url); });
    // pdf.js 6: belgenin kendi destroy() yöntemi yok; yükleme görevi kapatılır.
    if (s.pdf) s.pdf.loadingTask.destroy().catch(() => {});
    secilenler = secilenler.filter((x) => x !== s);
    s.kart.remove();
    toplamGuncelle();
  }

  // --------------------------------------------------------------- kart
  function bolumlu(s, alan, secenekler) {
    const kutu = el("div", { class: "bolumlu", role: "group", "aria-label": t(alan === "renk" ? "renk" : alan === "baski" ? "yuz" : "kagit") });
    secenekler.forEach((deger) => {
      const acik = hizmetAcik(deger);
      const dugme = el("button", {
        type: "button", "aria-pressed": String(s.ayar[alan] === deger), disabled: !acik,
        onclick: () => {
          s.ayar[alan] = deger;
          kutu.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === dugme)));
          fiyatGuncelle(s);
          toplamGuncelle();
        },
      }, deger === "A4" || deger === "A3" ? deger : t(deger));
      if (!acik) dugme.appendChild(el("small", { text: t("hizmet_yok") }));
      kutu.appendChild(dugme);
    });
    return kutu;
  }

  function kopyaSecici(s) {
    const girdi = el("input", {
      type: "number", min: "1", max: "999", inputmode: "numeric", value: String(s.ayar.kopya),
      "aria-label": t("kopya"),
    });
    const ayarla = (n) => {
      s.ayar.kopya = Math.min(999, Math.max(1, parseInt(n, 10) || 1));
      girdi.value = String(s.ayar.kopya);
      fiyatGuncelle(s);
      toplamGuncelle();
    };
    girdi.addEventListener("change", () => ayarla(girdi.value));
    return el("div", { class: "sayac" },
      el("button", { type: "button", "aria-label": t("azalt"), onclick: () => ayarla(s.ayar.kopya - 1) }, "−"),
      girdi,
      el("button", { type: "button", "aria-label": t("artir"), onclick: () => ayarla(s.ayar.kopya + 1) }, "+"));
  }

  function satir(etiket, icerik) {
    return el("div", { class: "ayar-satir" }, el("span", { class: "ayar-etiket", text: etiket }), icerik);
  }

  function kartOlustur(s) {
    const kart = el("article", { class: "kart dosya-kart" });
    s.kart = kart;
    s.parca = {
      alt: el("div", { class: "dosya-alt" }),
      kucukler: el("div", { class: "kucukresimler", hidden: true }),
      hata: el("p", { class: "bilgi hata dosya-hata", hidden: true }),
      fiyat: el("strong"),
      fiyatEtiket: el("span"),
    };
    const etiket = uzanti(s.dosya.name).slice(1, 5).toUpperCase() || "?";
    kart.append(
      el("div", { class: "dosya-ust" },
        el("div", { class: "dosya-simge", "aria-hidden": "true", text: etiket }),
        el("div", { class: "dosya-bilgi" },
          el("div", { class: "dosya-ad", text: s.dosya.name }), s.parca.alt),
        el("button", { type: "button", class: "kaldir", "aria-label": t("kaldir"), onclick: () => dosyaKaldir(s) }, "×")),
      s.parca.kucukler, s.parca.hata);
    if (!s.hata) {
      kart.append(
        el("div", { class: "ayarlar" },
          satir(t("renk"), bolumlu(s, "renk", ["sb", "renkli"])),
          satir(t("yuz"), bolumlu(s, "baski", ["tek", "cift"])),
          satir(t("kagit"), bolumlu(s, "kagit", ["A4", "A3"])),
          satir(t("kopya"), kopyaSecici(s))),
        el("div", { class: "dosya-fiyat" }, s.parca.fiyatEtiket, s.parca.fiyat));
    }
    kartGuncelle(s);
    return kart;
  }

  function altYazi(s) {
    const parcalar = [boyutYaz(s.dosya.size)];
    if (s.tarama === "suruyor") {
      parcalar.push(s.sayfa ? t("taraniyor", { i: s.ilerleme, n: s.sayfa }) : t("yukleniyor"));
    } else if (s.sayfa) {
      parcalar.push(t("sayfa_n", { n: s.sayfa }));
      if (s.renkli && s.renkli.length) parcalar.push(t("renkli_n", { n: s.renkli.length }));
    } else if (!s.hata) {
      parcalar.push(t(s.tur === "zip" ? "zip_not" : "sayfa_bilinmiyor"));
    }
    return parcalar.join(" · ");
  }

  function kartGuncelle(s) {
    if (!s.kart) return;
    s.parca.alt.textContent = altYazi(s);
    s.parca.hata.hidden = !s.hata;
    s.parca.hata.textContent = s.hata || "";
    if (s.hata && s.kart.querySelector(".ayarlar")) {
      s.kart.querySelector(".ayarlar").remove();
      s.kart.querySelector(".dosya-fiyat").remove();
    }
    const kutu = s.parca.kucukler;
    const var_olan = kutu.querySelectorAll(".kucukresim").length;
    s.kucukler.slice(var_olan).forEach((k) => {
      kutu.appendChild(el("button", {
        type: "button", class: "kucukresim" + (k.renkli ? " renkli" : ""),
        "aria-label": t("buyut") + " " + k.no, onclick: () => buyut(s, k.no),
      }, el("img", { src: k.url, alt: "", loading: "lazy" }), el("span", { text: String(k.no) })));
    });
    const fazla = kutu.querySelector(".daha-fazla");
    if (s.tarama === "bitti" && s.sayfa > s.kucukler.length && s.kucukler.length && !fazla) {
      kutu.appendChild(el("span", { class: "daha-fazla", text: "+" + (s.sayfa - s.kucukler.length) }));
    }
    kutu.hidden = s.kucukler.length === 0;
    fiyatGuncelle(s);
    gonderDurumu();
  }

  // Şu an gönderilse siteye gidecek sayfa bilgisi (tarama bitmediyse eksik).
  function gonderimBilgisi(s) {
    return FIYAT.gonderimBilgisi(s.tarama, s.sayfa, s.renkli, s.ayar.renk);
  }

  // Gösterilen tahmin, gönderilen bilgiyle sunucunun bulacağı tahmindir.
  function dosyaFiyati(s) {
    const b = gonderimBilgisi(s);
    return FIYAT.fiyatHesapla(dukkan && dukkan.fiyatlar, b.sayfa, b.renkli_sayfalar,
      s.ayar.renk, s.ayar.baski, s.ayar.kopya, s.ayar.kagit);
  }

  function fiyatGuncelle(s) {
    if (s.hata || !s.parca.fiyat.isConnected) return;
    s.parca.fiyatEtiket.textContent = t("tahmini");
    const f = dosyaFiyati(s);
    let metin;
    if (f !== null) metin = para(f);
    else metin = s.tarama === "suruyor" ? "…" : t("fiyat_dukkanda");
    s.parca.fiyat.textContent = metin;
  }

  // -------------------------------------------------------------- toplam
  function gecerliler() { return secilenler.filter((s) => !s.hata); }

  function toplamGuncelle() {
    const liste = gecerliler();
    $("#alt-cubuk").hidden = secilenler.length === 0;
    adim(secilenler.length ? 2 : 1);
    let toplam = 0, bilinmeyen = 0;
    liste.forEach((s) => {
      const f = dosyaFiyati(s);
      if (f === null) bilinmeyen++; else toplam += f;
    });
    toplam = Math.round(toplam * 100) / 100;
    $("#toplam-tutar").textContent = liste.length && bilinmeyen < liste.length ? para(toplam) : "—";
    $("#toplam-not").textContent = bilinmeyen ? t("kesin_not") + " " + t("toplam_eksik") : t("kesin_not");
    gonderDurumu();
  }

  // Sayfa taraması beklenmez: müşteri hemen gönderebilir (tarama yalnız
  // tahmini fiyat içindir; kesin sayımı dükkân programı yapar).
  function gonderDurumu() {
    const dugme = $("#gonder");
    const durum = FIYAT.gonderDugmesi(gonderiliyor, gecerliler().length);
    dugme.disabled = durum.kapali;
    dugme.textContent = t(durum.metin);
  }

  function adim(n) {
    [1, 2, 3].forEach((i) => $("#adim-" + i).classList.toggle("etkin", i === n));
  }

  // -------------------------------------------------------------- gönder
  function gonder() {
    const liste = gecerliler();
    if (!liste.length) { durumYaz(t("bos"), "hata"); return; }
    gonderiliyor = true;
    gonderDurumu();
    durumYaz("");
    const form = new FormData();
    liste.forEach((s) => form.append("dosya", s.dosya, s.dosya.name));
    form.append("ayarlar", JSON.stringify(liste.map((s) => Object.assign({
      renk: s.ayar.renk, baski: s.ayar.baski, kagit: s.ayar.kagit, kopya: s.ayar.kopya,
    }, gonderimBilgisi(s)))));
    const xhr = new XMLHttpRequest();
    const cubuk = $("#ilerleme");
    cubuk.hidden = false;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) cubuk.firstElementChild.style.width = Math.round(e.loaded / e.total * 100) + "%";
    };
    xhr.onload = () => {
      let veri = {};
      try { veri = JSON.parse(xhr.responseText); } catch (e) { /* boş */ }
      gonderiliyor = false;
      cubuk.hidden = true;
      cubuk.firstElementChild.style.width = "0";
      if (xhr.status === 200 && veri.basarili) sonucGoster(veri, liste);
      else { durumYaz(veri.hata || t("hata"), "hata"); gonderDurumu(); }
    };
    xhr.onerror = () => {
      gonderiliyor = false;
      cubuk.hidden = true;
      durumYaz(t("hata"), "hata");
      gonderDurumu();
    };
    xhr.open("POST", YUKLE_YOLU);
    xhr.send(form);
  }

  function sonucGoster(veri, liste) {
    $("#akis").hidden = true;
    $("#alt-cubuk").hidden = true;
    $("#sonuc").hidden = false;
    $("#sira-numarasi").textContent = veri.sira;
    adim(3);
    const kutu = $("#sonuc-liste");
    kutu.textContent = "";
    (veri.isler || []).forEach((i) => {
      const fiyat = i.tahmini_fiyat === null || i.tahmini_fiyat === undefined ? "" : " — " + para(i.tahmini_fiyat);
      kutu.appendChild(el("div", { text: "• " + i.dosya + fiyat }));
    });
    if (veri.atlanan && veri.atlanan.length) {
      kutu.appendChild(el("p", { text: t("atlanan") + " " + veri.atlanan.join(", ") }));
    }
    liste.forEach(dosyaKaldir);
    window.scrollTo(0, 0);
  }

  function sifirla() {
    secilenler.slice().forEach(dosyaKaldir);
    $("#sonuc").hidden = true;
    $("#akis").hidden = false;
    durumYaz("");
    toplamGuncelle();
  }

  // ------------------------------------------------------------ büyütme
  let buyutulen = null;
  async function buyut(s, no) {
    buyutulen = { s, no };
    const pencere = $("#buyutme");
    const govde = $("#buyutme-govde");
    $("#buyutme-baslik").textContent = no + " / " + (s.sayfa || 1);
    $("#onceki").disabled = no <= 1;
    $("#sonraki").disabled = no >= (s.sayfa || 1);
    if (!pencere.open) pencere.showModal();
    govde.textContent = "…";
    if (s.tur === "resim") {
      govde.textContent = "";
      govde.appendChild(el("img", { src: s.kucukler[0].url, alt: s.dosya.name }));
      return;
    }
    try {
      const genislik = Math.min(1600, Math.round(Math.min(window.innerWidth, 900) * (window.devicePixelRatio || 1)));
      const { tuval } = await sayfaCiz(s.pdf, no, genislik);
      if (!buyutulen || buyutulen.no !== no) return;
      govde.textContent = "";
      govde.appendChild(tuval);
    } catch (e) {
      govde.textContent = t("onizleme_yok");
    }
  }

  // ------------------------------------------------------------ başlangıç
  async function dukkaniYukle() {
    const { kod, veri } = await api(BILGI_YOLU);
    $("#yukleniyor").hidden = true;
    if (kod !== 200 || !veri.basarili) {
      $("#sayfa-yok").hidden = false;
      return;
    }
    dukkan = veri.dukkan;
    dukkan.limitMb = veri.dosya_limiti_mb || 50;
    const baslik = $("#dukkan-adi");
    baslik.removeAttribute("data-i18n");
    baslik.textContent = dukkan.ad;
    document.body.dataset.dukkan = dukkan.ad;
    if (dukkan.duyuru) {
      $("#duyuru").hidden = false;
      $("#duyuru").textContent = dukkan.duyuru;
    }
    if (!dukkan.acik) { $("#kapali").hidden = false; return; }
    $("#akis").hidden = false;
  }

  ORTAK.dilDegisince(() => {
    if (dukkan) document.title = dukkan.ad + " — " + t("baslik");
    // Kartlar yeni dilde yeniden çizilir (küçük resimler korunur).
    const liste = $("#liste");
    liste.textContent = "";
    secilenler.forEach((s) => liste.appendChild(kartOlustur(s)));
    toplamGuncelle();
  });

  $("#dosya-sec").addEventListener("click", () => $("#dosya-girdisi").click());
  $("#dosya-girdisi").addEventListener("change", (e) => {
    dosyaEkle(Array.from(e.target.files || []));
    e.target.value = "";
  });
  $("#gonder").addEventListener("click", gonder);
  $("#yeni").addEventListener("click", sifirla);
  $("#kapat-buyutme").addEventListener("click", () => { buyutulen = null; $("#buyutme").close(); });
  $("#onceki").addEventListener("click", () => buyutulen && buyut(buyutulen.s, buyutulen.no - 1));
  $("#sonraki").addEventListener("click", () => buyutulen && buyut(buyutulen.s, buyutulen.no + 1));

  ORTAK.basla();
  dukkaniYukle();
})();
