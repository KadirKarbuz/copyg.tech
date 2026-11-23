// Dükkan paneli: durum, duyuru, hizmetler, QR, fiyatlar, program anahtarı.
(function () {
  "use strict";
  const { t, api, para, el } = ORTAK;
  const $ = (s) => document.querySelector(s);
  const HIZMETLER = ["sb", "renkli", "tek", "cift", "A4", "A3", "foto"];
  // "foto" sözleşmede kalır, hiçbir akış kullanmadığı için panelde gösterilmez.
  const GORUNEN_HIZMETLER = HIZMETLER.filter((h) => h !== "foto");
  const FIYAT_ALANLARI = ["tek_yuz", "tek_yuz_renkli", "cift_yuz", "cift_yuz_renkli"];
  let bilgi = null;

  async function cikis() {
    await api("/api/hesap/cikis", { yontem: "POST", govde: {} });
    location.href = "/giris";
  }

  async function yukle() {
    const { kod, veri } = await api("/api/panel");
    if (kod === 401) { location.href = "/giris"; return; }
    $("#yukleniyor").hidden = true;
    if (!veri.basarili) { $("#yukleniyor").hidden = false; $("#yukleniyor").textContent = veri.hata || t("hata"); return; }
    bilgi = veri;
    ORTAK.csrfAyarla(veri.csrf);
    ciz();
  }

  function ciz() {
    if (!bilgi) return;
    const d = bilgi.dukkan;
    $("#dukkan-adi").textContent = d.ad;
    const onayli = d.durum === "onayli";
    $("#onay-durumu").hidden = onayli;
    $("#onayli").hidden = !onayli;
    if (!onayli) {
      const anahtar = { bekliyor: "onay_bekliyor", reddedildi: "reddedildi", askida: "askida" }[d.durum] || "onay_bekliyor";
      $("#onay-baslik").textContent = t(anahtar);
      $("#onay-aciklama").textContent = t(anahtar + "_acik");
      return;
    }
    $("#bugun-is").textContent = bilgi.bugun_is;
    $("#bekleyen-is").textContent = bilgi.bekleyen_is;
    $("#ac").setAttribute("aria-pressed", String(d.acik));
    $("#kapa").setAttribute("aria-pressed", String(!d.acik));
    if (document.activeElement !== $("#duyuru")) $("#duyuru").value = d.duyuru || "";

    const kutu = $("#hizmetler");
    kutu.textContent = "";
    GORUNEN_HIZMETLER.forEach((h) => {
      const girdi = el("input", { type: "checkbox", role: "switch" });
      girdi.checked = d.hizmetler[h] !== false;
      girdi.addEventListener("change", () => kaydet({ hizmetler: { [h]: girdi.checked } }));
      kutu.appendChild(el("label", { class: "anahtar" },
        el("span", { text: h === "A4" || h === "A3" ? h : t(h === "foto" ? "foto" : h) }), girdi, el("span", { class: "ray", "aria-hidden": "true" })));
    });

    $("#qr").src = "/api/panel/qr.svg?v=" + encodeURIComponent(d.sayfa);
    $("#qr-indir").href = "/api/panel/qr.svg";
    $("#qr-ad").textContent = d.ad;
    $("#baglanti").value = d.sayfa;

    const govde = $("#fiyat-tablo tbody");
    govde.textContent = "";
    $("#fiyat-yok").hidden = !!d.fiyatlar;
    $("#fiyat-tablo").hidden = !d.fiyatlar;
    if (d.fiyatlar) {
      FIYAT_ALANLARI.forEach((a) => govde.appendChild(el("tr", {}, el("td", { text: t("f_" + a) }), el("td", { text: para(d.fiyatlar[a]) }))));
      govde.appendChild(el("tr", {}, el("td", { text: t("f_tamami") }), el("td", { text: t(d.fiyatlar.dosya_tamami_renkli ? "evet" : "hayir") })));
      const carpan = d.fiyatlar.a3_carpani === undefined ? 2 : d.fiyatlar.a3_carpani;
      govde.appendChild(el("tr", {}, el("td", { text: t("f_a3") }), el("td", { text: "× " + Number(carpan).toLocaleString(ORTAK.dil()) })));
    }
    $("#fiyat-zamani").textContent = d.fiyat_zamani ? t("son_guncelleme", { z: d.fiyat_zamani.replace("T", " ") }) : "";

    $("#anahtar-durum").textContent = t(d.anahtar_var ? "anahtar_var" : "anahtar_yok_m");

    const cihazKutu = $("#cihazlar");
    cihazKutu.textContent = "";
    if (!bilgi.cihazlar.length) cihazKutu.appendChild(el("p", { class: "soluk", text: t("cihaz_yok") }));
    bilgi.cihazlar.forEach((c) => {
      cihazKutu.appendChild(el("div", { class: "cihaz" },
        el("div", {},
          el("strong", { text: c.cihaz || "—" }),
          el("small", { text: t("cihaz_bilgi", {
            o: (c.olusturma || "").replace("T", " "),
            s: c.son_kullanim ? c.son_kullanim.replace("T", " ") : t("hic"),
          }) }),
          c.is_alir ? el("span", { class: "cip onayli", text: t("is_alan") }) : null),
        el("div", { class: "dugme-sira" },
          c.is_alir ? null : el("button", { type: "button", class: "dugme kucuk ikincil", onclick: () => aliciYap(c) }, t("is_alan_yap")),
          el("button", { type: "button", class: "dugme kucuk tehlike", onclick: () => cihazKes(c) }, t("baglantiyi_kes")))));
    });
  }

  async function cihazKes(c) {
    if (!confirm(t("kes_onay", { c: c.cihaz || "—" }))) return;
    const { kod, veri } = await api(`/api/panel/cihaz/${c.id}/kes`, { yontem: "POST", govde: {} });
    if (kod !== 200 || !veri.basarili) { alert(veri.hata || t("hata")); return; }
    bilgi.cihazlar = bilgi.cihazlar.filter((x) => x.id !== c.id);
    bilgi.dukkan.anahtar_var = bilgi.cihazlar.length > 0;
    ciz();
  }

  // Siteden gelen işleri tek bilgisayar alır; panelden seçilir.
  async function aliciYap(c) {
    const { kod, veri } = await api(`/api/panel/cihaz/${c.id}/alici`, { yontem: "POST", govde: {} });
    if (kod !== 200 || !veri.basarili) { alert(veri.hata || t("hata")); return; }
    bilgi.cihazlar.forEach((x) => { x.is_alir = x.id === c.id ? 1 : 0; });
    ciz();
  }

  async function kaydet(degisiklik) {
    const { kod, veri } = await api("/api/panel/durum", { yontem: "PUT", govde: degisiklik });
    if (kod === 200 && veri.basarili) {
      Object.assign(bilgi.dukkan, { acik: veri.acik, duyuru: veri.duyuru, hizmetler: veri.hizmetler });
    } else {
      alert(veri.hata || t("hata"));
    }
    ciz();
    return kod === 200;
  }

  async function anahtarUret() {
    const { kod, veri } = await api("/api/panel/anahtar", { yontem: "POST", govde: {} });
    if (kod !== 200 || !veri.basarili) { alert(veri.hata || t("hata")); return; }
    $("#anahtar-deger").textContent = veri.anahtar;
    $("#anahtar-yeni").hidden = false;
    yukle();
  }

  function kopyala(metin, dugme) {
    const bitti = () => { const eski = dugme.textContent; dugme.textContent = t("kopyalandi"); setTimeout(() => { dugme.textContent = eski; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(metin).then(bitti, () => {});
  }

  $("#ac").addEventListener("click", () => kaydet({ acik: true }));
  $("#kapa").addEventListener("click", () => kaydet({ acik: false }));
  $("#duyuru-kaydet").addEventListener("click", async () => {
    const dugme = $("#duyuru-kaydet");
    if (await kaydet({ duyuru: $("#duyuru").value })) {
      dugme.textContent = t("kaydedildi");
      setTimeout(() => { dugme.textContent = t("kaydet"); }, 1500);
    }
  });
  $("#anahtar-uret").addEventListener("click", anahtarUret);
  $("#anahtar-kopyala").addEventListener("click", (e) => kopyala($("#anahtar-deger").textContent, e.currentTarget));
  $("#baglanti-kopyala").addEventListener("click", (e) => kopyala($("#baglanti").value, e.currentTarget));
  $("#qr-yazdir").addEventListener("click", () => window.print());
  $("#cikis").addEventListener("click", cikis);
  ORTAK.dilDegisince(ciz);

  ORTAK.basla();
  yukle();
})();
