# -*- coding: utf-8 -*-
"""Ayarların doğrulanması ve güvenli yazılması (pencere açmaz).

Ayarlar penceresi yalnızca bu modülü çağırır; para ve yazıcı ayarlarının
kuralları burada, arayüzden bağımsız ve test edilebilir durumdadır.

Kurallar:
  - Değerler önce geçici dosyaya yazılır, sonra yer değiştirilir (atomik).
  - Dosyadaki bilinmeyen anahtarlar korunur (ileri sürüm uyumu).
  - Eski sürüm dosyaları okunur: eksik anahtar varsayılanıyla gelir.
  - Gizli anahtar hiçbir yere yazılmaz; yalnız ayarlar.json'a gider.
"""

import json
import math
import os
import tempfile
from pathlib import Path

import sayac

# Ayarlar penceresinin kaydedebileceği anahtarlar (sayac ile aynı liste).
KAYDEDILEBILIR_AYARLAR = (
    "renkli_yazici", "siyah_beyaz_yazici",
    "sunucu_adresi", "sunucu_anahtari", "sunucu_yoklama_saniye",
    "tema", "yazi_boyutu", "gorunen_sutunlar", "renk_esigi",
    "hizmetler", "dukkan_acik", "duyuru",
    "sumatra_yolu", "libreoffice_yolu",
)


class AyarHatasi(ValueError):
    """Geçersiz bir ayar değeri. `alan` hangi ayarın bozuk olduğunu söyler."""

    def __init__(self, alan, mesaj):
        self.alan = alan
        super().__init__(mesaj)


# ---------------------------------------------------------------------------
# METİNDEN DEĞER OKUMA (giriş alanları)
# ---------------------------------------------------------------------------

def sayi_coz(metin, en_az=0.0, en_cok=None):
    """Kullanıcının yazdığı sayıyı çözer: '1,50' ve '1.50' aynıdır.

    Boş, sayı olmayan, sonsuz/NaN ya da sınır dışı değer ValueError olur.
    """
    metin = (metin or "").strip().replace(",", ".")
    if not metin:
        raise ValueError("boş bırakılamaz")
    try:
        deger = float(metin)
    except (TypeError, ValueError):
        raise ValueError(f"sayı değil: {metin!r}")
    if not math.isfinite(deger):
        raise ValueError("sayı sonlu olmalı")
    if deger < en_az:
        raise ValueError(f"{en_az:g} değerinden küçük olamaz")
    if en_cok is not None and deger > en_cok:
        raise ValueError(f"{en_cok:g} değerinden büyük olamaz")
    return deger


def fiyat_coz(metin):
    """Bir fiyat alanını çözer: negatif/boş kabul edilmez."""
    return sayi_coz(metin, en_az=0.0)


def ornek_fiyat(fiyatlar, kagit="A4"):
    """Fiyatlar sekmesindeki örnek hesabı yapar.

    Örnek: 25 sayfa çift yüz; sayfaların yarısı (12) renkli, kalanı (13)
    siyah-beyaz. Çift yüz fiyatı YAPRAK başına olduğu için her yüz yarım
    yaprak fiyatı öder. A3'te tutar `a3_carpani` ile çarpılır. Sonuç
    kuruşa yarım-yukarı yuvarlanır.
    """
    renkli_yuz = 25 // 2
    siyah_yuz = 25 - renkli_yuz
    tutar = (renkli_yuz * fiyatlar["cift_yuz_renkli"] / 2.0
             + siyah_yuz * fiyatlar["cift_yuz"] / 2.0)
    if kagit == "A3":
        tutar *= float(fiyatlar.get(sayac.A3_CARPANI_ANAHTARI,
                                    sayac.VARSAYILAN_A3_CARPANI))
    return sayac.kurus_yuvarla(tutar)


# ---------------------------------------------------------------------------
# ATOMİK YAZMA
# ---------------------------------------------------------------------------

def atomik_yaz(yol, veri):
    """JSON'u geçici dosyaya yazıp yer değiştirir.

    Yazma sırasında elektrik kesilse bile eski dosya bozulmadan kalır.
    """
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = None
    try:
        fd, gecici = tempfile.mkstemp(
            dir=str(yol.parent), prefix=yol.name + ".", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as dosya:
            json.dump(veri, dosya, ensure_ascii=False, indent=2)
            dosya.flush()
            os.fsync(dosya.fileno())
        os.replace(gecici, yol)
        gecici = None
    finally:
        if gecici:
            try:
                os.unlink(gecici)
            except OSError:
                pass


def _ham_oku(yol):
    """Dosyayı sözlük olarak okur; yoksa/bozuksa boş sözlük."""
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return veri if isinstance(veri, dict) else {}


# ---------------------------------------------------------------------------
# DEĞER DOĞRULAMA (kaydetme öncesi)
# ---------------------------------------------------------------------------

def ayar_degeri_dogrula(anahtar, deger):
    """Tek bir ayar değerini doğrular ve temizlenmiş hâlini döndürür.

    Geçersizse AyarHatasi fırlatır. Arayüz de kaydetmeden önce bunu
    kullanabilir; dosyaya yazmaz.
    """
    if anahtar not in KAYDEDILEBILIR_AYARLAR:
        raise AyarHatasi(anahtar, f"bilinmeyen ayar: {anahtar}")

    if anahtar in ("renkli_yazici", "siyah_beyaz_yazici",
                   "sunucu_adresi", "sunucu_anahtari",
                   "duyuru", "sumatra_yolu", "libreoffice_yolu"):
        if not isinstance(deger, str):
            raise AyarHatasi(anahtar, f"{anahtar} metin olmalı")
        deger = deger.strip()
        if anahtar == "duyuru":
            deger = deger[:200]
        return deger

    if anahtar == "sunucu_yoklama_saniye":
        if isinstance(deger, bool) or not isinstance(deger, int) \
                or not 1 <= deger <= 60:
            raise AyarHatasi(anahtar, "yoklama süresi 1-60 arası tam sayı olmalı")
        return deger

    if anahtar == "yazi_boyutu":
        if isinstance(deger, bool) or not isinstance(deger, int) \
                or not 8 <= deger <= 24:
            raise AyarHatasi(anahtar, "yazı boyutu 8-24 arası tam sayı olmalı")
        return deger

    if anahtar == "renk_esigi":
        if isinstance(deger, bool) or not isinstance(deger, int) \
                or not 1 <= deger <= 100:
            raise AyarHatasi(anahtar, "renk eşiği 1-100 arası tam sayı olmalı")
        return deger

    if anahtar == "tema":
        if deger not in ("acik", "koyu"):
            raise AyarHatasi(anahtar, "tema 'acik' ya da 'koyu' olmalı")
        return deger

    if anahtar == "gorunen_sutunlar":
        if not isinstance(deger, (list, tuple)) or not deger:
            raise AyarHatasi(anahtar, "en az bir sütun seçilmeli")
        bilinmeyen = [s for s in deger if s not in sayac.SUTUNLAR]
        if bilinmeyen:
            raise AyarHatasi(
                anahtar, f"bilinmeyen sütun: {', '.join(map(str, bilinmeyen))}")
        return [s for s in sayac.SUTUNLAR if s in deger]

    if anahtar == "hizmetler":
        if not isinstance(deger, dict):
            raise AyarHatasi(anahtar, "hizmetler bir nesne olmalı")
        temiz = {}
        for ad in sayac.HIZMET_ANAHTARLARI:
            if ad in deger:
                if not isinstance(deger[ad], bool):
                    raise AyarHatasi(
                        anahtar, f"hizmetler.{ad} true/false olmalı")
                temiz[ad] = deger[ad]
        return temiz

    if anahtar == "dukkan_acik":
        if not isinstance(deger, bool):
            raise AyarHatasi(anahtar, "dukkan_acik true/false olmalı")
        return deger

    raise AyarHatasi(anahtar, f"bilinmeyen ayar: {anahtar}")


def fiyatlari_dogrula(fiyatlar):
    """Fiyat sözlüğünü doğrular; bilinmeyen anahtarları yok sayar."""
    if not isinstance(fiyatlar, dict):
        raise AyarHatasi("fiyatlar", "fiyatlar bir nesne olmalı")
    temiz = {}
    for anahtar in sayac.FIYAT_ANAHTARLARI:
        if anahtar not in fiyatlar:
            raise AyarHatasi(anahtar, f"{anahtar} eksik")
        deger = fiyatlar[anahtar]
        if isinstance(deger, bool) or not isinstance(deger, (int, float)):
            raise AyarHatasi(anahtar, f"{anahtar} sayı olmalı")
        if not math.isfinite(float(deger)) or deger < 0:
            raise AyarHatasi(anahtar, f"{anahtar} negatif olamaz")
        temiz[anahtar] = float(deger)
    tamami = fiyatlar.get(sayac.TAMAMI_RENKLI_ANAHTARI, False)
    if not isinstance(tamami, bool):
        raise AyarHatasi(sayac.TAMAMI_RENKLI_ANAHTARI, "true/false olmalı")
    temiz[sayac.TAMAMI_RENKLI_ANAHTARI] = tamami

    # A3 çarpanı: yoksa 2; 0 ve altı reddedilir (sözleşme sürüm 4).
    carpan = fiyatlar.get(sayac.A3_CARPANI_ANAHTARI,
                          sayac.VARSAYILAN_A3_CARPANI)
    if isinstance(carpan, bool) or not isinstance(carpan, (int, float)) \
            or not math.isfinite(float(carpan)) or carpan <= 0:
        raise AyarHatasi(
            sayac.A3_CARPANI_ANAHTARI,
            "a3_carpani 0'dan büyük bir sayı olmalı")
    temiz[sayac.A3_CARPANI_ANAHTARI] = float(carpan)
    return temiz


# ---------------------------------------------------------------------------
# DEPO
# ---------------------------------------------------------------------------

class AyarlarDeposu:
    """ayarlar.json ve fiyatlar.json dosyalarını okur/yazar."""

    def __init__(self, ayar_yolu=None, fiyat_yolu=None):
        self.ayar_yolu = Path(ayar_yolu) if ayar_yolu else sayac.AYAR_DOSYASI
        self.fiyat_yolu = Path(fiyat_yolu) if fiyat_yolu else sayac.FIYAT_DOSYASI

    def ayarlari_oku(self, uyarilar=None):
        return sayac.ayarlar_yukle(uyarilar, yol=self.ayar_yolu)

    def fiyatlari_oku(self, uyarilar=None):
        return sayac.fiyatlar_yukle(uyarilar, yol=self.fiyat_yolu)

    def ayarlari_kaydet(self, degisiklikler):
        """Verilen anahtarları doğrular, dosyaya atomik yazar.

        Bilinmeyen anahtarlar dosyada olduğu gibi kalır. Dönüş: tüm
        ayarların doğrulanmış hâli.
        """
        if not isinstance(degisiklikler, dict):
            raise AyarHatasi("ayarlar", "değişiklikler bir nesne olmalı")
        temiz = {}
        for anahtar, deger in degisiklikler.items():
            temiz[anahtar] = ayar_degeri_dogrula(anahtar, deger)

        ham = _ham_oku(self.ayar_yolu)
        ham.update(temiz)
        atomik_yaz(self.ayar_yolu, ham)
        return sayac.ayarlar_yukle([], yol=self.ayar_yolu)

    def fiyatlari_kaydet(self, fiyatlar):
        """Fiyatları doğrular, dosyaya atomik yazar."""
        temiz = fiyatlari_dogrula(fiyatlar)
        ham = _ham_oku(self.fiyat_yolu)
        ham.update(temiz)
        atomik_yaz(self.fiyat_yolu, ham)
        return sayac.fiyatlar_yukle([], yol=self.fiyat_yolu)


def site_fiyati_coz(deger):
    """Sitenin `tahmini_fiyat` değerini sayıya çevirir; olmuyorsa None."""
    if isinstance(deger, bool) or deger is None:
        return None
    try:
        sayi = float(str(deger).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return sayi if math.isfinite(sayi) else None


def site_fiyati_notu(satir):
    """Sitenin tahmini fiyatı programın hesabından farklıysa Not'a yazar.

    Temel not her çağrıda güncel `satir["not"]`tan çıkarılır; yalnız bu
    fonksiyonun daha önce eklediği metin (`satir["site_notu_eki"]`) sondan
    kesilir. Böylece sayım sonradan "HATA"/"TAHMİNİ" yazsa da kaybolmaz ve
    karşılaştırma metni birikmez. Satırın güncel `not` değerini döndürür.
    """
    temel = satir.get("not") or ""
    onceki = satir.get("site_notu_eki") or ""
    if onceki and temel.endswith(onceki):
        temel = temel[:-len(onceki)]
        if temel.endswith("; "):
            temel = temel[:-2]
    ek = ""
    site = site_fiyati_coz(satir.get("site_fiyati"))
    if site is not None:
        burada = float(satir.get("fiyat") or 0.0)
        if abs(site - burada) > 0.005:
            ek = (f"Site tahmini {sayac.para(site)} TL; "
                  f"burada {sayac.para(burada)} TL")
    satir["not"] = temel + ("; " if temel and ek else "") + ek
    satir["site_notu_eki"] = ek
    return satir["not"]

def hizmetleri_birlestir(mevcut, secilen):
    """Arayüzde görünmeyen hizmetleri (ör. foto) koruyarak birleştirir.

    Dönüş yalnız sayac.HIZMET_ANAHTARLARI'nı içerir; hiçbir yerde
    değeri olmayan anahtar True kabul edilir.
    """
    mevcut = mevcut if isinstance(mevcut, dict) else {}
    secilen = secilen if isinstance(secilen, dict) else {}
    sonuc = {}
    for anahtar in sayac.HIZMET_ANAHTARLARI:
        if anahtar in secilen:
            sonuc[anahtar] = bool(secilen[anahtar])
        else:
            sonuc[anahtar] = bool(mevcut.get(anahtar, True))
    return sonuc


def hizmet_gonderisi(ayarlar):
    """Siteye gönderilecek hizmet bilgisini üretir (gizli anahtar YOK).

    Sözleşme (sürüm 4): anahtarlar tam olarak
    sb, renkli, tek, cift, A4, A3, foto; duyuru en çok 200 karakter.
    Sunucu kısmi güncelleme de kabul eder.
    """
    return {
        "hizmetler": {ad: bool(ayarlar["hizmetler"].get(ad, False))
                      for ad in sayac.HIZMET_ANAHTARLARI},
        "acik": bool(ayarlar.get("dukkan_acik", True)),
        "duyuru": str(ayarlar.get("duyuru") or "")[:200],
    }


def site_hizmet_ayarlari(bilgi, mevcut_hizmetler=None):
    """`GET /api/dukkan` yanıtından yerel ayarlara alınacak alanları üretir.

    Hizmetler, açık/kapalı ve duyuru iki yerden değiştirilebildiği için
    program açılışta siteyi kaynak kabul eder; ayarlar.json'a yalnız burada
    dönen değerler yazılır. Eksik/geçersiz alanlar atlanır; hiçbiri yoksa
    boş sözlük döner. Dönüş `ayarlari_kaydet`e verilebilir.
    """
    if not isinstance(bilgi, dict):
        return {}
    sonuc = {}

    hizmetler = bilgi.get("hizmetler")
    if isinstance(hizmetler, dict):
        birlesik = dict(mevcut_hizmetler or {})
        bulundu = False
        for ad in sayac.HIZMET_ANAHTARLARI:
            deger = hizmetler.get(ad)
            if isinstance(deger, bool):
                birlesik[ad] = deger
                bulundu = True
        if bulundu:
            sonuc["hizmetler"] = birlesik

    acik = bilgi.get("acik")
    if isinstance(acik, bool):
        sonuc["dukkan_acik"] = acik

    duyuru = bilgi.get("duyuru")
    if isinstance(duyuru, str):
        sonuc["duyuru"] = duyuru[:200]

    return sonuc


def site_fiyatlari(bilgi, yerel_fiyatlar):
    """İş almayan bilgisayar için sitedeki fiyatlar (iş alan bilgisayarınki).

    Bir dükkânda fiyatların kaynağı iş alan bilgisayardır; öteki
    bilgisayarlar kasada aynı tutarı görsün diye fiyatları siteden alır.
    `GET /api/dukkan` yanıtındaki fiyatlar doğrulanır; bozuksa ya da yerel
    fiyatlarla aynıysa None döner, farklıysa yazılacak temiz sözlüğü döner.
    """
    if not isinstance(bilgi, dict) or not isinstance(bilgi.get("fiyatlar"),
                                                     dict):
        return None
    try:
        temiz = fiyatlari_dogrula(bilgi["fiyatlar"])
    except AyarHatasi:
        return None
    try:
        yerel = fiyat_gonderisi(yerel_fiyatlar)
    except (KeyError, TypeError, ValueError):
        yerel = None
    return None if temiz == yerel else temiz


def fiyat_gonderisi(fiyatlar):
    """Siteye gönderilecek fiyat bilgisini üretir (gizli anahtar YOK).

    Sözleşme (sürüm 4): dört fiyat + `dosya_tamami_renkli` + `a3_carpani`.
    `_aciklama` gibi metin alanları gönderilmez.
    """
    gonderi = {anahtar: float(fiyatlar[anahtar])
               for anahtar in sayac.FIYAT_ANAHTARLARI}
    gonderi[sayac.TAMAMI_RENKLI_ANAHTARI] = bool(
        fiyatlar[sayac.TAMAMI_RENKLI_ANAHTARI])
    gonderi[sayac.A3_CARPANI_ANAHTARI] = float(
        fiyatlar[sayac.A3_CARPANI_ANAHTARI])
    return gonderi
