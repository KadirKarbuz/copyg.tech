// Müşteri sayfası. Bütün yazılar diller.js'ten gelir.
(function () {
  "use strict";

  const DESTEKLENEN = new Set([
    ".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff",
    ".doc", ".docx", ".ppt", ".pptx", ".zip"
  ]);

  const $ = (secici) => document.querySelector(secici);
  const dilKutusu = $("#dil");
  const girdi = $("#dosya-girdisi");
  const liste = $("#liste");
  const gonderDugmesi = $("#gonder");
  const durum = $("#durum");
  const sonuc = $("#sonuc");

  let secilenler = [];   // {dosya, ayar:{renk,baski,kagit,kopya}, hata}
  let dil = "tr";

  // ---------------------------------------------------------------- dil
  function t(anahtar) {
    const sozluk = DILLER[dil] || DILLER.tr;
    return sozluk[anahtar] || DILLER.tr[anahtar] || anahtar;
  }

  function diliUygula(kod) {
    dil = DILLER[kod] ? kod : "tr";
    const sozluk = DILLER[dil];
    document.documentElement.lang = dil;
    document.documentElement.dir = sozluk.yon;
    document.title = sozluk.baslik;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    dilKutusu.value = dil;
    kartlariCiz();
    if (!sonuc.hidden) sonuc.querySelector(".sonuc-baslik").textContent = t("sira");
  }

  function diliSec() {
    const tarayici = (navigator.languages && navigator.languages[0]) ||
                     navigator.language || "tr";
    const kok = tarayici.toLowerCase().slice(0, 2);
    return DILLER[kok] ? kok : "tr";
  }

  // --------------------------------------------------------- yardımcılar
  function uzanti(ad) {
    const nokta = ad.lastIndexOf(".");
    return nokta >= 0 ? ad.slice(nokta).toLowerCase() : "";
  }

  function boyutYaz(bayt) {
    if (bayt >= 1024 * 1024) {
      return (bayt / (1024 * 1024)).toFixed(1).replace(".", dil === "tr" ? "," : ".") + " MB";
    }
    return Math.max(1, Math.round(bayt / 1024)) + " KB";
  }

  function durumYaz(metin, tur) {
    durum.textContent = metin || "";
    durum.className = "durum" + (tur ? " " + tur : "");
  }

  // ------------------------------------------------------------- kartlar
  function dosyaEkle(dosyaListesi) {
    for (const dosya of dosyaListesi) {
      const hata = DESTEKLENEN.has(uzanti(dosya.name)) ? "" : t("desteklenmiyor");
      secilenler.push({
        dosya,
        hata,
        ayar: { renk: "sb", baski: "tek", kagit: "A4", kopya: 1 }
      });
    }
    kartlariCiz();
  }

  function gecerliVar() {
    return secilenler.some((s) => !s.hata);
  }

  function kartlariCiz() {
    liste.innerHTML = "";
    secilenler.forEach((kayit, sira) => {
      const kart = document.createElement("article");
      kart.className = "kart";

      const ust = document.createElement("div");
      ust.className = "kart-ust";

      const ad = document.createElement("span");
      ad.className = "kart-ad";
      ad.textContent = kayit.dosya.name;

      const boyut = document.createElement("span");
      boyut.className = "kart-boyut";
      boyut.textContent = boyutYaz(kayit.dosya.size);

      const kaldir = document.createElement("button");
      kaldir.type = "button";
      kaldir.className = "kaldir";
      kaldir.textContent = t("kaldir");
      kaldir.addEventListener("click", () => {
        secilenler.splice(sira, 1);
        kartlariCiz();
      });

      ust.append(ad, boyut, kaldir);
      kart.append(ust);

      if (kayit.hata) {
        const p = document.createElement("p");
        p.className = "kart-hata";
        p.textContent = kayit.hata;
        kart.append(p);
      } else {
        kart.append(
          ayarGrubu("renk", "renk", kayit.ayar, [
            ["sb", "sb"], ["renkli", "renkli"]
          ]),
          ayarGrubu("yuz", "baski", kayit.ayar, [
            ["tek", "tek"], ["cift", "cift"]
          ]),
          ayarGrubu("kagit", "kagit", kayit.ayar, [
            ["A4", "A4"], ["A3", "A3"]
          ]),
          kopyaGrubu(kayit.ayar)
        );
      }
      liste.append(kart);
    });
    gonderDugmesi.disabled = !gecerliVar();
  }

  function ayarGrubu(baslikAnahtari, alan, ayar, secenekler) {
    const kutu = document.createElement("div");
    kutu.className = "ayar";
    const baslik = document.createElement("div");
    baslik.className = "ayar-baslik";
    baslik.textContent = t(baslikAnahtari);
    const satir = document.createElement("div");
    satir.className = "secenekler";
    satir.setAttribute("role", "group");
    for (const [deger, anahtar] of secenekler) {
      const dugme = document.createElement("button");
      dugme.type = "button";
      dugme.className = "secenek";
      dugme.textContent = t(anahtar);
      dugme.setAttribute("aria-pressed", String(ayar[alan] === deger));
      dugme.addEventListener("click", () => {
        ayar[alan] = deger;
        satir.querySelectorAll(".secenek").forEach((b) => {
          b.setAttribute("aria-pressed", String(b === dugme));
        });
      });
      satir.append(dugme);
    }
    kutu.append(baslik, satir);
    return kutu;
  }

  function kopyaGrubu(ayar) {
    const kutu = document.createElement("div");
    kutu.className = "ayar";
    const baslik = document.createElement("div");
    baslik.className = "ayar-baslik";
    baslik.textContent = t("kopya");

    const grup = document.createElement("div");
    grup.className = "kopya";
    const eksi = document.createElement("button");
    eksi.type = "button";
    eksi.textContent = "−";
    eksi.setAttribute("aria-label", "-");
    const deger = document.createElement("output");
    const arti = document.createElement("button");
    arti.type = "button";
    arti.textContent = "+";
    arti.setAttribute("aria-label", "+");

    function yaz() {
      deger.textContent = String(ayar.kopya);
      eksi.disabled = ayar.kopya <= 1;
      arti.disabled = ayar.kopya >= 999;
    }
    eksi.addEventListener("click", () => {
      ayar.kopya = Math.max(1, ayar.kopya - 1);
      yaz();
    });
    arti.addEventListener("click", () => {
      ayar.kopya = Math.min(999, ayar.kopya + 1);
      yaz();
    });
    yaz();
    grup.append(eksi, deger, arti);
    kutu.append(baslik, grup);
    return kutu;
  }

  // ------------------------------------------------------------ gönderim
  async function gonder() {
    if (!gecerliVar()) {
      durumYaz(t("bos"), "hata");
      return;
    }
    const govde = new FormData();
    const ayarlar = [];
    for (const kayit of secilenler) {
      if (kayit.hata) continue;
      govde.append("dosya", kayit.dosya, kayit.dosya.name);
      ayarlar.push(kayit.ayar);
    }
    govde.append("ayarlar", JSON.stringify(ayarlar));

    gonderDugmesi.disabled = true;
    gonderDugmesi.textContent = t("gonderiliyor");
    durumYaz("");
    try {
      const cevap = await fetch("/api/yukle", { method: "POST", body: govde });
      let veri = {};
      try { veri = await cevap.json(); } catch (e) { veri = {}; }
      if (!cevap.ok || !veri.basarili) {
        durumYaz(veri.hata || t("hata"), "hata");
        return;
      }
      sonucGoster(veri);
    } catch (e) {
      durumYaz(t("hata"), "hata");
    } finally {
      gonderDugmesi.disabled = !gecerliVar();
      gonderDugmesi.textContent = t("gonder");
    }
  }

  function sonucGoster(veri) {
    secilenler = [];
    kartlariCiz();
    liste.innerHTML = "";
    $("#sira-numarasi").textContent = String(veri.sira);

    const kutu = $("#sonuc-liste");
    kutu.innerHTML = "";
    const ul = document.createElement("ul");
    for (const is of veri.isler || []) {
      const li = document.createElement("li");
      li.textContent = is.dosya;
      ul.append(li);
    }
    if (ul.children.length) kutu.append(ul);
    if (veri.atlanan && veri.atlanan.length) {
      const p = document.createElement("p");
      p.className = "atlanan";
      p.textContent = t("atlanan") + " " + veri.atlanan.join("; ");
      kutu.append(p);
    }
    sonuc.hidden = false;
    durumYaz("");
    sonuc.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // --------------------------------------------------------------- olaylar
  $("#dosya-sec").addEventListener("click", () => girdi.click());
  girdi.addEventListener("change", () => {
    dosyaEkle(girdi.files);
    girdi.value = "";
    durumYaz("");
  });

  const secimAlani = $("#secim-alani");
  ["dragenter", "dragover"].forEach((olay) => {
    secimAlani.addEventListener(olay, (e) => {
      e.preventDefault();
      secimAlani.classList.add("uzerinde");
    });
  });
  ["dragleave", "drop"].forEach((olay) => {
    secimAlani.addEventListener(olay, (e) => {
      e.preventDefault();
      secimAlani.classList.remove("uzerinde");
    });
  });
  secimAlani.addEventListener("drop", (e) => {
    if (e.dataTransfer && e.dataTransfer.files) dosyaEkle(e.dataTransfer.files);
  });

  gonderDugmesi.addEventListener("click", gonder);
  dilKutusu.addEventListener("change", () => diliUygula(dilKutusu.value));
  $("#yeni").addEventListener("click", () => {
    sonuc.hidden = true;
    durumYaz("");
    girdi.click();
  });

  diliUygula(diliSec());
})();
