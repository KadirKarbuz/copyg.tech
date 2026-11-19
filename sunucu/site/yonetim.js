// Yönetici paneli: kayıt onayı/reddi, askıya alma, dükkan listesi.
(function () {
  "use strict";
  const { t, api, el } = ORTAK;
  const $ = (s) => document.querySelector(s);
  let dukkanlar = [];
  let sekme = "bekleyen";

  async function yukle() {
    const { kod, veri } = await api("/api/yonetim/dukkanlar");
    if (kod === 401) { location.href = "/giris"; return; }
    if (!veri.basarili) { hata(veri.hata); return; }
    dukkanlar = veri.dukkanlar;
    ORTAK.csrfAyarla(veri.csrf);
    ciz();
  }

  function hata(m) { const d = $("#durum"); d.hidden = !m; d.textContent = m || ""; }

  async function islem(d, ad) {
    if (ad !== "onayla" && !confirm(t(ad === "reddet" ? "reddet" : "askiya_al") + ": " + d.ad + "?")) return;
    const { kod, veri } = await api(`/api/yonetim/dukkan/${d.id}/${ad}`, { yontem: "POST", govde: {} });
    if (kod !== 200 || !veri.basarili) { hata(veri.hata || t("hata")); return; }
    hata("");
    yukle();
  }

  function ciz() {
    $("#say-bekleyen").textContent = dukkanlar.filter((d) => d.durum === "bekliyor").length;
    $("#say-bugun").textContent = dukkanlar.reduce((a, d) => a + d.bugun_is, 0);
    $("#sekme-bekleyen").setAttribute("aria-pressed", String(sekme === "bekleyen"));
    $("#sekme-tum").setAttribute("aria-pressed", String(sekme === "tum"));
    const liste = $("#liste");
    liste.textContent = "";
    const gosterilen = sekme === "bekleyen" ? dukkanlar.filter((d) => d.durum === "bekliyor") : dukkanlar;
    if (!gosterilen.length) {
      liste.appendChild(el("p", { class: "bilgi", text: t("bekleyen_yok") }));
      return;
    }
    gosterilen.forEach((d) => {
      const dugmeler = el("div", { class: "dugme-sira" });
      if (!d.varsayilan) {
        if (d.durum !== "onayli") dugmeler.appendChild(el("button", { type: "button", class: "dugme kucuk yesil", onclick: () => islem(d, "onayla") }, t(d.durum === "bekliyor" ? "onayla" : "yeniden_ac")));
        if (d.durum === "bekliyor") dugmeler.appendChild(el("button", { type: "button", class: "dugme kucuk tehlike", onclick: () => islem(d, "reddet") }, t("reddet")));
        if (d.durum === "onayli") dugmeler.appendChild(el("button", { type: "button", class: "dugme kucuk tehlike", onclick: () => islem(d, "askiya") }, t("askiya_al")));
      }
      liste.appendChild(el("article", { class: "kart dukkan-satir" },
        el("div", { class: "satir-ust" },
          el("h2", { text: d.ad }),
          el("span", { class: "cip " + d.durum, text: d.varsayilan ? t("varsayilan_d") : t("d_" + d.durum) })),
        el("dl", {},
          el("dt", { text: t("eposta") }), el("dd", { text: d.eposta || "—" }),
          el("dt", { text: t("telefon") }), el("dd", { text: d.telefon || "—" }),
          el("dt", { text: t("adres") }), el("dd", { text: d.adres || "—" }),
          el("dt", { text: t("kayit_tarihi") }), el("dd", { text: (d.olusturma || "").replace("T", " ") }),
          el("dt", { text: t("bugun_is") }), el("dd", { text: String(d.bugun_is) }),
          el("dt", { text: t("bekleyen_is") }), el("dd", { text: String(d.bekleyen_is) }),
          el("dt", { text: t("durum") }), el("dd", { text: t(d.acik ? "acik" : "kapali") })),
        dugmeler));
    });
  }

  $("#sekme-bekleyen").addEventListener("click", () => { sekme = "bekleyen"; ciz(); });
  $("#sekme-tum").addEventListener("click", () => { sekme = "tum"; ciz(); });
  $("#cikis").addEventListener("click", async () => {
    await api("/api/hesap/cikis", { yontem: "POST", govde: {} });
    location.href = "/giris";
  });
  ORTAK.dilDegisince(ciz);
  ORTAK.basla();
  yukle();
})();
