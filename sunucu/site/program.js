// Programı indir sayfası: paket yoksa "yakında".
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  ORTAK.basla();
  ORTAK.api("/api/program/surum").then(({ kod, veri }) => {
    if (kod !== 200 || !veri.hazir) { $("#yakinda").hidden = false; return; }
    $("#paket").hidden = false;
    $("#p-surum").textContent = veri.surum;
    $("#p-tarih").textContent = veri.tarih;
    $("#p-boyut").textContent = (veri.boyut / 1048576).toFixed(1) + " MB";
    $("#p-sha").textContent = veri.sha256;
  });
})();
