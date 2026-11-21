// Giriş ve kayıt formları.
(function () {
  "use strict";
  const { t, api } = ORTAK;
  const form = document.getElementById("form");
  const durum = document.getElementById("durum");
  const tur = document.body.dataset.form;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const veri = Object.fromEntries(new FormData(form).entries());
    if (tur === "kayit" && (veri.sifre || "").length < 10) {
      durum.hidden = false;
      durum.textContent = t("sifre_ipucu");
      return;
    }
    const dugme = form.querySelector("button[type=submit]");
    dugme.disabled = true;
    durum.hidden = true;
    const cevap = await api(tur === "kayit" ? "/api/hesap/kayit" : "/api/hesap/giris",
      { yontem: "POST", govde: veri });
    dugme.disabled = false;
    if (cevap.kod === 200 && cevap.veri.basarili) {
      location.href = cevap.veri.yonlendir || "/panel";
      return;
    }
    durum.hidden = false;
    if (cevap.veri.kod_gerekli) {
      // Yönetici iki adımlı doğrulama: şifre doğru, telefondaki kod isteniyor.
      const kodAlani = document.getElementById("kod-alan");
      const kod = document.getElementById("kod");
      kodAlani.hidden = false;
      if (cevap.veri.kod_yanlis) kod.value = "";
      kod.focus();
      durum.textContent = cevap.veri.kod_yanlis ? t("kod_yanlis") : t("kod_gerekli");
      return;
    }
    durum.textContent = cevap.veri.hata || t("hata");
  });

  ORTAK.basla();
})();
