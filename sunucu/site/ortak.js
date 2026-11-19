// Bütün sayfaların ortak yardımcıları: dil, çeviri, API çağrısı, para.
(function () {
  "use strict";

  const ORTAK = {};
  let dil = "tr";
  const dinleyiciler = [];

  function t(anahtar, degerler) {
    const sozluk = DILLER[dil] || DILLER.tr;
    let metin = sozluk[anahtar];
    if (metin === undefined) metin = DILLER.tr[anahtar];
    if (metin === undefined) metin = anahtar;
    if (degerler) {
      metin = metin.replace(/\{(\w+)\}/g, (_, ad) =>
        degerler[ad] === undefined ? "" : String(degerler[ad]));
    }
    return metin;
  }

  function diliUygula(kod) {
    dil = DILLER[kod] ? kod : "tr";
    try { localStorage.setItem("dil", dil); } catch (e) { /* gizli kip */ }
    const sozluk = DILLER[dil];
    document.documentElement.lang = dil;
    document.documentElement.dir = sozluk.yon;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", t(el.dataset.i18nAria));
    });
    document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
      el.setAttribute("placeholder", t(el.dataset.i18nPh));
    });
    const kutu = document.getElementById("dil");
    if (kutu) kutu.value = dil;
    const baslik = document.body.dataset.baslik;
    document.title = baslik ? t(baslik) : sozluk.baslik;
    dinleyiciler.forEach((f) => f(dil));
  }

  function baslangicDili() {
    try {
      const kayitli = localStorage.getItem("dil");
      if (kayitli && DILLER[kayitli]) return kayitli;
    } catch (e) { /* yok say */ }
    const tarayici = ((navigator.languages && navigator.languages[0]) ||
                      navigator.language || "tr").toLowerCase().slice(0, 2);
    return DILLER[tarayici] ? tarayici : "tr";
  }

  function dilKutusunuKur() {
    const kutu = document.getElementById("dil");
    if (!kutu) return;
    Object.keys(DILLER).forEach((kod) => {
      const secenek = document.createElement("option");
      secenek.value = kod;
      secenek.textContent = DILLER[kod].ad;
      kutu.appendChild(secenek);
    });
    kutu.addEventListener("change", () => diliUygula(kutu.value));
  }

  // Sunucuya JSON isteği. Panel/yönetim değişikliklerinde CSRF jetonu
  // X-CSRF başlığıyla gider (oturum çerezi HttpOnly'dir, JS göremez).
  let csrf = "";
  async function api(yol, secenek) {
    secenek = secenek || {};
    const basliklar = {};
    if (secenek.govde !== undefined) basliklar["Content-Type"] = "application/json";
    if (csrf && secenek.yontem && secenek.yontem !== "GET") basliklar["X-CSRF"] = csrf;
    let cevap;
    try {
      cevap = await fetch(yol, {
        method: secenek.yontem || "GET",
        headers: basliklar,
        credentials: "same-origin",
        body: secenek.govde !== undefined ? JSON.stringify(secenek.govde) : undefined,
      });
    } catch (e) {
      return { kod: 0, veri: { basarili: false, hata: t("hata") } };
    }
    let veri = {};
    try { veri = await cevap.json(); } catch (e) { /* boş */ }
    return { kod: cevap.status, veri };
  }

  function para(sayi) {
    const yazi = Number(sayi).toLocaleString(dil === "tr" ? "tr-TR" : dil, {
      minimumFractionDigits: 2, maximumFractionDigits: 2,
    });
    return t("para", { n: yazi });
  }

  function el(etiket, ozellik, ...cocuklar) {
    const e = document.createElement(etiket);
    Object.entries(ozellik || {}).forEach(([k, v]) => {
      if (v === undefined || v === null || v === false) return;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    });
    cocuklar.flat().forEach((c) => {
      if (c === null || c === undefined || c === false) return;
      e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return e;
  }

  ORTAK.t = t;
  ORTAK.api = api;
  ORTAK.para = para;
  ORTAK.el = el;
  ORTAK.dil = () => dil;
  ORTAK.csrfAyarla = (j) => { csrf = j || ""; };
  ORTAK.dilDegisince = (f) => dinleyiciler.push(f);
  ORTAK.diliUygula = diliUygula;
  ORTAK.basla = () => { dilKutusunuKur(); diliUygula(baslangicDili()); };
  window.ORTAK = ORTAK;
})();
