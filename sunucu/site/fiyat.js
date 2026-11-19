// Tahmini fiyat ve sayfa renk taraması.
// fiyatHesapla, sunucu.py içindeki fiyat_hesapla ile BİREBİR aynı kural ve
// işlem sırasıdır (testler ikisini karşılaştırır). Birini değiştiren
// ötekini de değiştirmeli.
(function (kok) {
  "use strict";

  // Dükkan programının kuralı (Pillow convert("L")): sayfa 72 dpi × 0.5
  // ölçekte çizilir; bir pikselde R, G, B ile gri arasındaki en büyük fark
  // bu eşikten büyükse sayfa renklidir.
  const RENK_ESIGI = 20;
  const RENK_OLCEGI = 0.5;

  function fiyatHesapla(fiyatlar, sayfa, renkliSayfalar, renk, baski, kopya, kagit) {
    if (kagit === undefined) kagit = "A4";
    if (!fiyatlar || !sayfa || (kagit !== "A4" && kagit !== "A3")) return null;
    let renkli;
    if (renk !== "renkli") {
      renkli = 0;
    } else if (fiyatlar.dosya_tamami_renkli || renkliSayfalar === null ||
               renkliSayfalar === undefined) {
      renkli = sayfa;
    } else {
      renkli = new Set(renkliSayfalar.filter((s) => s >= 1 && s <= sayfa)).size;
    }
    const sb = sayfa - renkli;
    let tutar;
    if (baski === "cift") {
      tutar = (sb * fiyatlar.cift_yuz + renkli * fiyatlar.cift_yuz_renkli) / 2;
    } else {
      tutar = sb * fiyatlar.tek_yuz + renkli * fiyatlar.tek_yuz_renkli;
    }
    if (kagit === "A3") {
      tutar = tutar * (fiyatlar.a3_carpani === undefined ? 2 : fiyatlar.a3_carpani);
    }
    return Math.floor(tutar * kopya * 100 + 0.5) / 100;
  }

  // Pillow'un "L" dönüşümü: gri = (R*299 + G*587 + B*114) / 1000; Pillow
  // bunu tamsayıyla, yuvarlayarak hesaplar (19595/38470/7471, >> 16).
  function gri(r, g, b) {
    return (r * 19595 + g * 38470 + b * 7471 + 0x8000) >> 16;
  }

  // RGBA piksel dizisi (ImageData.data) renkli mi?
  function pikselRenkliMi(veri) {
    for (let i = 0; i < veri.length; i += 4) {
      const r = veri[i], g = veri[i + 1], b = veri[i + 2];
      const l = gri(r, g, b);
      const fark = Math.max(Math.abs(r - l), Math.abs(g - l), Math.abs(b - l));
      if (fark > RENK_ESIGI) return true;
    }
    return false;
  }

  const FIYAT = { RENK_ESIGI, RENK_OLCEGI, gri, fiyatHesapla, pikselRenkliMi };
  if (typeof module !== "undefined" && module.exports) module.exports = FIYAT;
  else kok.FIYAT = FIYAT;
})(typeof window !== "undefined" ? window : globalThis);
