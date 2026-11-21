// Tahmini fiyat, sayfa renk taraması ve gönderim kuralları.
// fiyatHesapla, sunucu.py içindeki fiyat_hesapla ile BİREBİR aynı kural ve
// işlem sırasıdır (testler ikisini karşılaştırır). Birini değiştiren
// ötekini de değiştirmeli.
(function (kok) {
  "use strict";

  // Dükkan programının kuralı (sayac.resim_renkli_mi, Pillow convert("L")):
  // sayfa 72 dpi × 0.5 ölçekte çizilir; bir pikselde R, G, B ile gri
  // arasındaki en büyük fark RENK_ESIGI'nden büyükse piksel renklidir.
  // Renkli piksellerin oranı binde RENKLI_ALAN_BINDE'yi (%0,5) geçerse sayfa
  // renklidir; kırmızı bir sayfa numarası sayfayı renkli yapmaz.
  const RENK_ESIGI = 20;
  const RENKLI_ALAN_BINDE = 5;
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
    const toplam = Math.floor(veri.length / 4);
    let renkli = 0;
    for (let i = 0; i < veri.length; i += 4) {
      const r = veri[i], g = veri[i + 1], b = veri[i + 2];
      const l = gri(r, g, b);
      const fark = Math.max(Math.abs(r - l), Math.abs(g - l), Math.abs(b - l));
      if (fark > RENK_ESIGI) {
        renkli++;
        if (renkli * 1000 > toplam * RENKLI_ALAN_BINDE) return true;
      }
    }
    return false;
  }

  // Gönderilecek sayfa bilgisi. Taraması sürmekte olan dosyanın renkli
  // sayfa listesi yarımdır, gönderilmez: siyah-beyaz seçimde sayfa sayısı
  // fiyat için yeter; renkli seçimde tahmin verilmez (fiyatı dükkân hesaplar).
  function gonderimBilgisi(tarama, sayfa, renkliSayfalar, renk) {
    if (tarama !== "suruyor") {
      return { sayfa: sayfa === undefined ? null : sayfa,
               renkli_sayfalar: renkliSayfalar === undefined ? null : renkliSayfalar };
    }
    if (renk === "renkli") return { sayfa: null, renkli_sayfalar: null };
    return { sayfa: sayfa || null, renkli_sayfalar: null };
  }

  // "Gönder" düğmesi: tarama beklenmez; yalnız gönderim sürerken ya da
  // gönderilecek dosya yokken kapalıdır. metin = diller.js anahtarı.
  function gonderDugmesi(gonderiliyor, dosyaSayisi) {
    return {
      kapali: Boolean(gonderiliyor) || !dosyaSayisi,
      metin: gonderiliyor ? "gonderiliyor" : "gonder",
    };
  }

  const FIYAT = {
    RENK_ESIGI, RENKLI_ALAN_BINDE, RENK_OLCEGI, gri, fiyatHesapla, pikselRenkliMi,
    gonderimBilgisi, gonderDugmesi,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = FIYAT;
  else kok.FIYAT = FIYAT;
})(typeof window !== "undefined" ? window : globalThis);
