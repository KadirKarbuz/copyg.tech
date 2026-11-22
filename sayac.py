# -*- coding: utf-8 -*-
r"""
FOTOKOPİ SAYAC — fotokopici dükkanı için sayfa sayacı ve fiyat hesaplayıcı
==========================================================================
Bir klasördeki (ve alt klasörlerdeki) PDF, Word ve resim dosyalarının
sayfa sayısını bulur; tek yüz / çift yüz seçimine göre YÜZ ve YAPRAK
sayısını ve fiyatı hesaplar. Sonucu ekranda tablo olarak gösterir ve
Excel'de açılabilen bir CSV dosyasına kaydeder.

Kullanım (komut satırı):
    python sayac.py "C:\dosyalarin\oldugu\klasor"
    python sayac.py "C:\klasor" --cift          (tüm dosyalar çift yüz)
    python sayac.py "C:\klasor" --kopya 3       (her dosyadan 3 kopya)
    python sayac.py "C:\klasor" --csv sonuc.csv (çıktı dosyasının adı)

Fiyatlar bu programın yanındaki "fiyatlar.json" dosyasından okunur:
tek yüz fiyatları YÜZ başına, çift yüz fiyatları YAPRAK (iki yüzü de
basılmış kâğıt) başınadır. Program hiçbir zaman çökmez: sayamadığı
dosyayı "HATA" olarak işaretler ve devam eder.
"""

import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# Windows konsolunda Türkçe karakterlerin bozulmaması için çıktıyı UTF-8'e zorla
for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# AYARLAR
# ---------------------------------------------------------------------------

# Tanıdığımız dosya türleri: uzantı -> tabloda görünecek tür adı
# (uzantılar büyük/küçük harf farkı olmadan kontrol edilir: .PDF, .Jpg vb.)
UZANTILAR = {
    ".pdf": "PDF",
    ".jpg": "Resim", ".jpeg": "Resim", ".png": "Resim",
    ".tif": "Resim", ".tiff": "Resim",
    ".docx": "Word", ".doc": "Word",
    ".pptx": "PowerPoint", ".ppt": "PowerPoint",
}

# Fiyat dosyası bu programın yanında durur.
# EXE'ye paketlenince (__file__ geçici klasöre gider) exe'nin yanından oku.
if getattr(sys, "frozen", False):
    FIYAT_DOSYASI = Path(sys.executable).with_name("fiyatlar.json")
    AYAR_DOSYASI = Path(sys.executable).with_name("ayarlar.json")
else:
    FIYAT_DOSYASI = Path(__file__).with_name("fiyatlar.json")
    AYAR_DOSYASI = Path(__file__).with_name("ayarlar.json")

# Renk eşiği: bir pikselin gri tonundan bu kadar farklı olması "renkli" sayılır.
# Küçük farklar (sıkıştırma artıkları, tarayıcı gürültüsü) yok sayılır.
RENK_ESIGI = 20

# Küçük renk kuralı (karar S2): renkli piksellerin oranı binde bu sayıyı
# (%0,5) geçmeyen sayfa siyah-beyaz sayılır; kırmızı bir sayfa numarası ya
# da bir iki renkli harf sayfayı renkli yapmaz. Müşteri sayfası
# (sunucu/site/fiyat.js) aynı kuralı kullanır; biri değişirse öteki de.
RENKLI_ALAN_BINDE = 5


def renk_esigi_ayarla(deger):
    """Renk eşiğini değiştirir (yalnız deneme ve teşhis için).

    Program bunu artık çağırmaz: eşik müşteri sayfasıyla (site/fiyat.js)
    aynı kalmalı, yoksa sitedeki tahmin ile dükkândaki sayım ayrışır.
    Değer 1-100 arası tam sayı olmalı; geçersizse ValueError fırlatılır.
    """
    global RENK_ESIGI
    if isinstance(deger, bool) or not isinstance(deger, int):
        raise ValueError("renk eşiği tam sayı olmalı")
    if not 1 <= deger <= 100:
        raise ValueError("renk eşiği 1-100 arasında olmalı")
    RENK_ESIGI = deger


class DosyaHatasi(Exception):
    """Bir dosya sayılamayınca fırlatılır. Program çökmez, dosya 'HATA' olur."""


# ---------------------------------------------------------------------------
# FİYATLAR
# ---------------------------------------------------------------------------

FIYAT_ANAHTARLARI = ("tek_yuz", "cift_yuz", "tek_yuz_renkli", "cift_yuz_renkli")
TAMAMI_RENKLI_ANAHTARI = "dosya_tamami_renkli"
A3_CARPANI_ANAHTARI = "a3_carpani"
VARSAYILAN_A3_CARPANI = 2.0


def sifir_fiyatlar():
    """Her fiyat 0. Fiyat dosyası okunamadığında kullanılan güvenli değer."""
    fiyatlar = {anahtar: 0.0 for anahtar in FIYAT_ANAHTARLARI}
    fiyatlar[TAMAMI_RENKLI_ANAHTARI] = False
    fiyatlar[A3_CARPANI_ANAHTARI] = VARSAYILAN_A3_CARPANI
    return fiyatlar


def kurus_yuvarla(deger):
    """Tutarı kuruşa yarım-yukarı yuvarlar (Python round bankacı yuvarlar)."""
    return float(Decimal(str(deger)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP))


def fiyatlar_yukle(uyarilar=None, yol=None):
    """fiyatlar.json dosyasını okur. Sorunları 'uyarilar' listesine yazar.

    Program çökmez: okunamayan değer 0 kabul edilir; ancak sorun artık
    SESSİZ DEĞİLDİR — çağıran taraf uyarıları gösterir.
    `yol` verilmezse sayac.FIYAT_DOSYASI kullanılır (testler için).
    """
    if uyarilar is None:
        uyarilar = []
    yol = Path(yol) if yol is not None else FIYAT_DOSYASI

    varsayilan = {
        "_aciklama": ("Tek yüz fiyatları YÜZ başına, çift yüz fiyatları "
                      "YAPRAK (iki yüzü de basılmış kâğıt) başınadır. "
                      "'tek_yuz'/'cift_yuz' siyah-beyaz, "
                      "'tek_yuz_renkli'/'cift_yuz_renkli' renkli baskı içindir."),
        "tek_yuz": 0.0, "cift_yuz": 0.0,
        "tek_yuz_renkli": 0.0, "cift_yuz_renkli": 0.0,
        TAMAMI_RENKLI_ANAHTARI: False,
        A3_CARPANI_ANAHTARI: VARSAYILAN_A3_CARPANI,
    }
    if not yol.exists():
        try:
            yol.write_text(
                json.dumps(varsayilan, ensure_ascii=False, indent=2),
                encoding="utf-8")
            uyarilar.append(
                f"'fiyatlar.json' bulunamadı, 0 fiyatla oluşturuldu: "
                f"{yol}")
        except OSError as e:
            uyarilar.append(
                f"'fiyatlar.json' bulunamadı ve oluşturulamadı ({e}); "
                f"fiyatlar 0 kabul edildi.")
        return sifir_fiyatlar()

    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except Exception as e:
        uyarilar.append(
            f"fiyatlar.json okunamadı ({e}); tüm fiyatlar 0 kabul edildi.")
        return sifir_fiyatlar()

    if not isinstance(veri, dict):
        uyarilar.append(
            "fiyatlar.json içeriği bir JSON nesnesi değil; "
            "tüm fiyatlar 0 kabul edildi.")
        return sifir_fiyatlar()

    fiyatlar = {}
    for anahtar in FIYAT_ANAHTARLARI:
        ham = veri.get(anahtar)
        if ham is None:
            uyarilar.append(
                f"fiyatlar.json'da '{anahtar}' yok; 0 kabul edildi.")
            fiyatlar[anahtar] = 0.0
            continue
        try:
            deger = float(ham)
            if deger < 0:
                raise ValueError("negatif fiyat")
        except (TypeError, ValueError):
            uyarilar.append(
                f"fiyatlar.json'da '{anahtar}' geçersiz ({ham!r}); "
                f"0 kabul edildi. (Ondalık için nokta kullanın.)")
            deger = 0.0
        fiyatlar[anahtar] = deger

    # "Renkli" seçilen dosyada fiyat hangi yüzlerden alınacak?
    # Varsayılan (False): yalnızca gerçekten renkli sayfalar renkli fiyattan.
    # True: dosyanın tamamı renkli sayılır (eski davranışa dönmek için).
    ham = veri.get(TAMAMI_RENKLI_ANAHTARI, False)
    if isinstance(ham, bool):
        fiyatlar[TAMAMI_RENKLI_ANAHTARI] = ham
    else:
        uyarilar.append(
            f"fiyatlar.json'da '{TAMAMI_RENKLI_ANAHTARI}' true/false "
            f"olmalı ({ham!r}); false kabul edildi.")
        fiyatlar[TAMAMI_RENKLI_ANAHTARI] = False

    # A3 çarpanı: eski dosyalarda yoksa 2 kabul edilir; 0 ve altı geçersiz.
    ham = veri.get(A3_CARPANI_ANAHTARI)
    if ham is None:
        fiyatlar[A3_CARPANI_ANAHTARI] = VARSAYILAN_A3_CARPANI
    else:
        try:
            if isinstance(ham, bool):
                raise ValueError
            deger = float(ham)
            if not math.isfinite(deger) or deger <= 0:
                raise ValueError
        except (TypeError, ValueError):
            uyarilar.append(
                f"fiyatlar.json'da '{A3_CARPANI_ANAHTARI}' 0'dan büyük bir "
                f"sayı olmalı ({ham!r}); {VARSAYILAN_A3_CARPANI:g} kabul "
                f"edildi.")
            deger = VARSAYILAN_A3_CARPANI
        fiyatlar[A3_CARPANI_ANAHTARI] = deger
    return fiyatlar


# ---------------------------------------------------------------------------
# AYARLAR (yazıcı adları, sunucu adresi)
# ---------------------------------------------------------------------------

# Varsayılanlar: canlı sunucu. Gizli anahtar buraya YAZILMAZ; müşteri
# dükkanındaki ayarlar.json içine elle yazılır. Yerel denemede adres ve
# anahtar ayarlar.json'da 127.0.0.1 / 'yerel-anahtar-degistir' yapılır.
VARSAYILAN_SUNUCU_ADRESI = "https://copyg.tech"
VARSAYILAN_SUNUCU_ANAHTARI = ""
VARSAYILAN_YOKLAMA_SANIYE = 3


# Hizmet anahtarları: siteye "bu dükkanda var/yok" olarak gönderilir.
# copyg.tech sözleşmesi (sürüm 4) tam olarak bu 7 anahtarı kabul eder.
HIZMET_ANAHTARLARI = ("sb", "renkli", "tek", "cift", "A4", "A3", "foto")

# Eski ayarlar.json dosyalarındaki anahtarlar yeni adlara çevrilir.
HIZMET_ESKI_ANAHTARLARI = {
    "siyah_beyaz": "sb",
    "cift_yuz": "cift",
    "a3": "A3",
}


def varsayilan_ayarlar():
    return {
        "_aciklama": (
            "renkli_yazici / siyah_beyaz_yazici: yazıcıların Windows'taki "
            "adları (boş bırakılabilir). sunucu_adresi / sunucu_anahtari: "
            "yükleme sunucusunun adresi ve gizli anahtarı. "
            "sunucu_yoklama_saniye: yeni işlerin kaç saniyede bir "
            "sorulacağı (1-60). 'gorunen_sutunlar' tabloda görünecek "
            "sütunlar; 'tema' acik/koyu; 'yazi_boyutu' 8-24; "
            "'renk_esigi' artık kullanılmıyor (renk kuralı site ile aynı, "
            "sabit); 'hizmetler' siteye bildirilen "
            "hizmetler; 'sumatra_yolu' / 'libreoffice_yolu' elle seçilen "
            "araç yolları. VPS günü adres ve anahtar değiştirilecek."),
        "renkli_yazici": "",
        "siyah_beyaz_yazici": "",
        "sunucu_adresi": VARSAYILAN_SUNUCU_ADRESI,
        "sunucu_anahtari": VARSAYILAN_SUNUCU_ANAHTARI,
        "sunucu_yoklama_saniye": VARSAYILAN_YOKLAMA_SANIYE,
        "tema": "acik",
        "yazi_boyutu": 10,
        "gorunen_sutunlar": list(SUTUNLAR),
        "renk_esigi": RENK_ESIGI,
        "hizmetler": {anahtar: True for anahtar in HIZMET_ANAHTARLARI},
        "dukkan_acik": True,
        "duyuru": "",
        "sumatra_yolu": "",
        "libreoffice_yolu": "",
    }


def ayarlar_yukle(uyarilar=None, yol=None):
    """ayarlar.json'ı okur; yoksa varsayılanlarla oluşturur.

    Eksik/geçersiz değer varsayılana döner ve uyarı listesine yazılır.
    `yol` verilmezse sayac.AYAR_DOSYASI kullanılır (testler için).
    """
    if uyarilar is None:
        uyarilar = []
    yol = Path(yol) if yol is not None else AYAR_DOSYASI
    varsayilan = varsayilan_ayarlar()

    if not yol.exists():
        try:
            yol.write_text(
                json.dumps(varsayilan, ensure_ascii=False, indent=2),
                encoding="utf-8")
            uyarilar.append(
                f"'ayarlar.json' bulunamadı, varsayılanlarla oluşturuldu: "
                f"{yol}")
        except OSError as e:
            uyarilar.append(
                f"'ayarlar.json' oluşturulamadı ({e}); varsayılanlar "
                f"kullanıldı.")
        return varsayilan

    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except Exception as e:
        uyarilar.append(
            f"ayarlar.json okunamadı ({e}); varsayılanlar kullanıldı.")
        return varsayilan

    if not isinstance(veri, dict):
        uyarilar.append(
            "ayarlar.json içeriği bir JSON nesnesi değil; varsayılanlar "
            "kullanıldı.")
        return varsayilan

    ayarlar = varsayilan_ayarlar()
    for anahtar in ("renkli_yazici", "siyah_beyaz_yazici",
                    "sunucu_adresi", "sunucu_anahtari"):
        ham = veri.get(anahtar)
        if ham is None:
            continue
        if isinstance(ham, str):
            ayarlar[anahtar] = ham.strip()
        else:
            uyarilar.append(
                f"ayarlar.json'da '{anahtar}' metin olmalı ({ham!r}); "
                f"varsayılan kullanıldı.")

    ham = veri.get("sunucu_yoklama_saniye")
    if ham is not None:
        try:
            if isinstance(ham, bool) or not isinstance(ham, int):
                raise ValueError
            if not 1 <= ham <= 60:
                raise ValueError
            ayarlar["sunucu_yoklama_saniye"] = ham
        except (TypeError, ValueError):
            uyarilar.append(
                f"ayarlar.json'da 'sunucu_yoklama_saniye' 1-60 arası tam "
                f"sayı olmalı ({ham!r}); varsayılan "
                f"({VARSAYILAN_YOKLAMA_SANIYE}) kullanıldı.")

    # --- görünüm ve hizmet ayarları (eski dosyalarda yoksa sessizce
    # varsayılan kalır; yalnızca BOZUK değer uyarı üretir) -----------------
    ham = veri.get("tema")
    if ham is not None:
        if ham in ("acik", "koyu"):
            ayarlar["tema"] = ham
        else:
            uyarilar.append(
                f"ayarlar.json'da 'tema' acik/koyu olmalı ({ham!r}); "
                f"varsayılan kullanıldı.")

    ham = veri.get("yazi_boyutu")
    if ham is not None:
        if isinstance(ham, int) and not isinstance(ham, bool) and 8 <= ham <= 24:
            ayarlar["yazi_boyutu"] = ham
        else:
            uyarilar.append(
                f"ayarlar.json'da 'yazi_boyutu' 8-24 arası tam sayı olmalı "
                f"({ham!r}); varsayılan kullanıldı.")

    ham = veri.get("renk_esigi")
    if ham is not None:
        if isinstance(ham, int) and not isinstance(ham, bool) and 1 <= ham <= 100:
            ayarlar["renk_esigi"] = ham
        else:
            uyarilar.append(
                f"ayarlar.json'da 'renk_esigi' 1-100 arası tam sayı olmalı "
                f"({ham!r}); varsayılan kullanıldı.")

    ham = veri.get("gorunen_sutunlar")
    if ham is not None:
        if (isinstance(ham, list) and ham
                and all(isinstance(s, str) for s in ham)):
            bilinmeyen = [s for s in ham if s not in SUTUNLAR]
            secilen = [s for s in SUTUNLAR if s in ham]
            if bilinmeyen:
                uyarilar.append(
                    f"ayarlar.json'da bilinmeyen sütun adları yok sayıldı: "
                    f"{', '.join(bilinmeyen)}")
            if secilen:
                ayarlar["gorunen_sutunlar"] = secilen
            else:
                uyarilar.append(
                    "ayarlar.json'da 'gorunen_sutunlar' tanınan sütun "
                    "içermiyor; hepsi gösterilecek.")
        else:
            uyarilar.append(
                f"ayarlar.json'da 'gorunen_sutunlar' boş olmayan bir liste "
                f"olmalı ({ham!r}); hepsi gösterilecek.")

    ham = veri.get("hizmetler")
    if ham is not None:
        if isinstance(ham, dict):
            eski_adlar = {yeni: eski for eski, yeni
                          in HIZMET_ESKI_ANAHTARLARI.items()}
            for anahtar in HIZMET_ANAHTARLARI:
                deger = ham.get(anahtar)
                if deger is None and anahtar in eski_adlar:
                    deger = ham.get(eski_adlar[anahtar])
                if deger is None:
                    continue
                if isinstance(deger, bool):
                    ayarlar["hizmetler"][anahtar] = deger
                else:
                    uyarilar.append(
                        f"ayarlar.json'da 'hizmetler.{anahtar}' true/false "
                        f"olmalı ({deger!r}); varsayılan kullanıldı.")
        else:
            uyarilar.append(
                f"ayarlar.json'da 'hizmetler' bir nesne olmalı ({ham!r}); "
                f"varsayılan kullanıldı.")

    ham = veri.get("dukkan_acik")
    if ham is not None:
        if isinstance(ham, bool):
            ayarlar["dukkan_acik"] = ham
        else:
            uyarilar.append(
                f"ayarlar.json'da 'dukkan_acik' true/false olmalı "
                f"({ham!r}); varsayılan kullanıldı.")

    ham = veri.get("duyuru")
    if ham is not None:
        if isinstance(ham, str):
            ayarlar["duyuru"] = ham[:200]
            if len(ham) > 200:
                uyarilar.append(
                    "ayarlar.json'da 'duyuru' 200 karaktere kısaltıldı.")
        else:
            uyarilar.append(
                f"ayarlar.json'da 'duyuru' metin olmalı ({ham!r}); "
                f"varsayılan kullanıldı.")

    for anahtar in ("sumatra_yolu", "libreoffice_yolu"):
        ham = veri.get(anahtar)
        if ham is not None:
            if isinstance(ham, str):
                ayarlar[anahtar] = ham.strip()
            else:
                uyarilar.append(
                    f"ayarlar.json'da '{anahtar}' metin olmalı ({ham!r}); "
                    f"varsayılan kullanıldı.")
    return ayarlar


# ---------------------------------------------------------------------------
# PDF SAYFA SAYMA
# ---------------------------------------------------------------------------

def pdf_sayfa_say(yol):
    """PDF'in sayfa sayısını pypdf ile bulur. Sorun olursa DosyaHatasi fırlatır."""
    from pypdf import PdfReader
    okuyucu = PdfReader(str(yol), strict=False)
    # Şifreli PDF'lerde önce boş şifreyle açmayı deneriz (çoğu "korumalı" PDF böyledir)
    if okuyucu.is_encrypted:
        try:
            if not okuyucu.decrypt(""):
                raise DosyaHatasi("şifreli PDF (şifre çözülemedi)")
        except DosyaHatasi:
            raise
        except Exception as e:
            raise DosyaHatasi(f"şifreli PDF ({e})")
    sayfa = len(okuyucu.pages)
    if sayfa <= 0:
        raise DosyaHatasi("PDF'de sayfa yok (bozuk olabilir)")
    return sayfa


# ---------------------------------------------------------------------------
# KÂĞIT ÖLÇÜSÜ (A4 / A3)
# ---------------------------------------------------------------------------

# Ölçüler puan (1/72 inç) cinsindendir: A4 = 595 × 842, A3 = 842 × 1191.
OLCU_TOLERANSI = 30.0
OLCULER = {"A4": (595.0, 842.0), "A3": (842.0, 1191.0)}


def olcu_siniflandir(genislik, yukseklik):
    """Puan cinsinden ölçüyü 'A4' / 'A3' olarak sınıflandırır.

    Yön (yatay/dikey) fark etmez: kısa ve uzun kenar karşılaştırılır.
    Tanınmıyorsa None döner — sistem tahmin yürütmez.
    """
    try:
        kisa, uzun = sorted((float(genislik), float(yukseklik)))
    except (TypeError, ValueError):
        return None
    for ad, (hedef_kisa, hedef_uzun) in OLCULER.items():
        if (abs(kisa - hedef_kisa) <= OLCU_TOLERANSI
                and abs(uzun - hedef_uzun) <= OLCU_TOLERANSI):
            return ad
    return None


def olcu_karari(genislik, yukseklik):
    """Ölçüden kâğıt kararı ve uyarı gerekip gerekmediği.

    Dönüş: (kagit|None, uyari_gerekli)
      - A4 / A3 olarak tanınan ölçü: (ad, False)
      - A4'ten küçük ya da ona yakın bilinmeyen ölçüler (Letter, 16:9
        slayt vb.): ("A4", False) — sessizce A4 kabul edilir
      - A4'ten belirgin büyük ama A3 olmayan ölçü (SRA3 vb.):
        (None, True) — çağıran A4 varsayar ve uyarır
    """
    sinif = olcu_siniflandir(genislik, yukseklik)
    if sinif:
        return sinif, False
    try:
        kisa, uzun = sorted((float(genislik), float(yukseklik)))
    except (TypeError, ValueError):
        return None, False
    a4_kisa, a4_uzun = OLCULER["A4"]
    if kisa > a4_kisa + OLCU_TOLERANSI and uzun > a4_uzun + OLCU_TOLERANSI:
        return None, True
    return "A4", False


def pdf_olcusu(yol):
    """PDF'in ilk sayfasının ölçüsünü 'A4'/'A3'/None olarak döndürür."""
    from pypdf import PdfReader
    try:
        okuyucu = PdfReader(str(yol), strict=False)
        if okuyucu.is_encrypted and not okuyucu.decrypt(""):
            return None
        if not okuyucu.pages:
            return None
        kutu = okuyucu.pages[0].mediabox
        return olcu_karari(float(kutu.width), float(kutu.height))[0]
    except Exception:
        return None


def resim_olcusu(yol):
    """Resmin DPI bilgisi varsa fiziksel ölçüsünü 'A4'/'A3'/None olarak döndürür.

    DPI yoksa tahmin yürütülmez (None).
    """
    from PIL import Image
    try:
        with Image.open(yol) as resim:
            dpi = resim.info.get("dpi")
            if not dpi or len(dpi) != 2 or not all(dpi):
                return None
            genislik_pt = resim.width / float(dpi[0]) * 72.0
            yukseklik_pt = resim.height / float(dpi[1]) * 72.0
            return olcu_karari(genislik_pt, yukseklik_pt)[0]
    except Exception:
        return None


def pdf_olcu_karari(yol):
    """PDF'ten kâğıt kararı: (kagit|None, uyari_gerekli)."""
    from pypdf import PdfReader
    try:
        okuyucu = PdfReader(str(yol), strict=False)
        if okuyucu.is_encrypted and not okuyucu.decrypt(""):
            return None, False
        if not okuyucu.pages:
            return None, False
        kutu = okuyucu.pages[0].mediabox
        return olcu_karari(float(kutu.width), float(kutu.height))
    except Exception:
        return None, False


def resim_olcu_karari(yol):
    """Resim DPI bilgisinden kâğıt kararı: (kagit|None, uyari_gerekli).

    DPI yoksa karar verilemez; bu durum uyarı gerektirmez.
    """
    from PIL import Image
    try:
        with Image.open(yol) as resim:
            dpi = resim.info.get("dpi")
            if not dpi or len(dpi) != 2 or not all(dpi):
                return None, False
            genislik_pt = resim.width / float(dpi[0]) * 72.0
            yukseklik_pt = resim.height / float(dpi[1]) * 72.0
            return olcu_karari(genislik_pt, yukseklik_pt)
    except Exception:
        return None, False


def kagit_karari(yol, tur=None):
    """Dosyanın kâğıt kararı. Dönüş: (kagit|None, uyari_gerekli, kaynak).

    A4'e yakın/küçük ölçüler (Letter, 16:9 slayt) sessizce A4 sayılır;
    yalnız A4'ten belirgin büyük ama A3 olmayan ölçü uyarı gerektirir.
    Word/PowerPoint için ölçü dosyadan okunamaz: (None, False, ...).
    """
    tur = tur or UZANTILAR.get(yol.suffix.lower())
    if tur == "PDF":
        kagit, uyari = pdf_olcu_karari(yol)
        return kagit, uyari, "PDF sayfa ölçüsü"
    if tur == "Resim":
        kagit, uyari = resim_olcu_karari(yol)
        return kagit, uyari, "resim DPI bilgisi"
    return None, False, "dosya türünden okunamıyor"


def kagit_onerisi(yol, tur=None):
    """Dosyanın kâğıt ölçüsünü önerir. Dönüş: ('A4'|'A3'|None, kaynak).

    Eski çağıranlar için korunur; ayrıntılı karar `kagit_karari`'ndadır.
    """
    kagit, _uyari, kaynak = kagit_karari(yol, tur)
    return kagit, kaynak


# ---------------------------------------------------------------------------
# RENK KONTROLÜ
# ---------------------------------------------------------------------------

def beyaz_zemine_oturt(resim):
    """Saydamlığı olan resmi beyaz zemin üzerine oturtup RGB döndürür.

    Saydamlık atılırsa (doğrudan RGB'ye çevrilirse) saydam alan siyah olur;
    hem baskıda hem renk sayımında bu yanlış sonuç verir. Bu yüzden
    saydam pikseller önce beyaz kâğıda yerleştirilir.
    """
    from PIL import Image
    saydam = (resim.mode in ("RGBA", "LA")
              or (resim.mode == "P" and "transparency" in resim.info))
    if not saydam:
        return resim.convert("RGB")
    rgba = resim.convert("RGBA")
    zemin = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    zemin.alpha_composite(rgba)
    return zemin.convert("RGB")


def resim_renkli_mi(resim):
    """Bir PIL resmine bakar: renkli mi, siyah-beyaz mı?

    Yöntem: resmi gri tonlama (siyah-beyaz) sürümüyle karşılaştırırız.
    Bir pikselin R, G, B değerlerinden biri grisinden renk eşiğinden fazla
    ayrılıyorsa o piksel renklidir. Renkli piksellerin oranı binde
    RENKLI_ALAN_BINDE'yi geçerse resim renkli sayılır.
    Saydam alanlar beyaz kâğıt gibi değerlendirilir.
    """
    from PIL import ImageChops
    rgb = beyaz_zemine_oturt(resim)
    gri = rgb.convert("L").convert("RGB")
    kirmizi, yesil, mavi = ImageChops.difference(rgb, gri).split()
    # Her pikselin en büyük kanal farkı (0-255)
    en_buyuk = ImageChops.lighter(ImageChops.lighter(kirmizi, yesil), mavi)
    renkli = sum(en_buyuk.histogram()[RENK_ESIGI + 1:])
    toplam = rgb.width * rgb.height
    return renkli * 1000 > toplam * RENKLI_ALAN_BINDE


def pdf_renkli_say(yol):
    """PDF'in kaç sayfası renkli, pypdfium2 ile bulur.

    Dönüş: (renkli, uyari)
      - renkli: renkli sayfa sayısı; kontrol hiç yapılamadıysa None
      - uyari : sorun yoksa None, varsa insan diliyle açıklama

    Her sayfanın küçük bir resmini çıkarıp renk kontrolü yaparız.
    Kontrol edilemeyen sayfa uyarıyla birlikte siyah-beyaz sayılır;
    böylece sorun sessizce fiyata yansımaz.
    """
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return None, "renk kontrolü yapılamadı (pypdfium2 kurulu değil)"

    try:
        pdf = pdfium.PdfDocument(str(yol))
    except Exception as e:
        return None, f"renk kontrolü yapılamadı ({e})"

    try:
        renkli = 0
        kontrol_edilemeyen = []
        for i in range(len(pdf)):
            try:
                sayfa = pdf[i]
                # Küçük çözünürlük yeterli: hızlı çalışır, renk yine görülür
                bitmap = sayfa.render(scale=0.5)
                with bitmap.to_pil() as resim:
                    if resim_renkli_mi(resim):
                        renkli += 1
            except Exception:
                kontrol_edilemeyen.append(i + 1)

        if kontrol_edilemeyen:
            ilk = ", ".join(str(s) for s in kontrol_edilemeyen[:5])
            devam = "..." if len(kontrol_edilemeyen) > 5 else ""
            return renkli, (
                f"renk kontrolü {len(kontrol_edilemeyen)} sayfada "
                f"yapılamadı (sayfa {ilk}{devam}); o sayfalar siyah-beyaz "
                f"sayıldı")
        return renkli, None
    finally:
        pdf.close()


# ---------------------------------------------------------------------------
# RESİM SAYFA SAYMA
# ---------------------------------------------------------------------------

def resim_say(yol):
    """Resmin (sayfa sayısı, renkli sayfa sayısı) bilgisini bulur.

    Kural: her resim 1 sayfadır. Yalnız çok sayfalı TIFF dosyalarında
    gerçek kare (frame) sayısı kullanılır ve her kare ayrıca kontrol edilir.
    """
    from PIL import Image
    with Image.open(yol) as resim:
        resim.load()  # dosyayı gerçekten açıp bozuk olup olmadığını kontrol eder
        if resim.format == "TIFF" and hasattr(resim, "n_frames"):
            toplam = int(resim.n_frames)
            renkli = 0
            for i in range(toplam):
                resim.seek(i)  # i. kareye geç
                if resim_renkli_mi(resim):
                    renkli += 1
            return toplam, renkli
        return 1, (1 if resim_renkli_mi(resim) else 0)


# ---------------------------------------------------------------------------
# WORD SAYFA SAYMA (üç yöntem, sırayla denenir)
# ---------------------------------------------------------------------------

class WordSayici:
    """Yöntem (a): Microsoft Word varsa sayfaları ona sorarız — en doğrusu bu.

    Not: Bu yöntem için bilgisayarda hem Microsoft Word hem de pywin32
    paketi kurulu olmalı. İkisinden biri yoksa otomatik devre dışı kalır.
    """

    def __init__(self):
        self.uygulama = None

    def ac(self):
        """Word'ü arka planda açar. Başaramazsa False döner."""
        try:
            import win32com.client
            self.uygulama = win32com.client.Dispatch("Word.Application")
            self.uygulama.Visible = False       # pencere görünmesin
            self.uygulama.DisplayAlerts = 0     # uyarı kutuları açılmasın
            return True
        except Exception:
            self.uygulama = None
            return False

    def say(self, yol):
        """Bir Word dosyasını salt-okunur açıp sayfa sayısını sorar."""
        doc = self.uygulama.Documents.Open(
            str(yol), ReadOnly=True, AddToRecentFiles=False)
        try:
            # 2 = wdStatisticPages (Word'ün "sayfa sayısı" istatistiği)
            return int(doc.ComputeStatistics(2))
        finally:
            doc.Close(False)  # değişiklik kaydetmeden kapat

    def kapat(self):
        if self.uygulama:
            try:
                self.uygulama.Quit()
            except Exception:
                pass


def libreoffice_bul(yol=None):
    """Bilgisayarda LibreOffice var mı? Varsa programın tam yolunu döndürür.

    `yol` verilirse önce o denenir (Ayarlar penceresinde elle seçilen yol).
    """
    if yol and os.path.isfile(yol):
        return yol
    bulunan = shutil.which("soffice")
    if bulunan:
        return bulunan
    for aday in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                 r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if os.path.exists(aday):
            return aday
    return None


def libreoffice_ile_say(word_yolu, soffice_yolu):
    """Yöntem (b): LibreOffice ile dosyayı PDF'e çevirip sayfaları sayarız."""
    with tempfile.TemporaryDirectory() as gecici:
        sonuc = subprocess.run(
            [soffice_yolu, "--headless", "--convert-to", "pdf",
             "--outdir", gecici, str(word_yolu)],
            capture_output=True, timeout=180)
        cikan_pdf = Path(gecici) / (word_yolu.stem + ".pdf")
        if sonuc.returncode != 0 or not cikan_pdf.exists():
            raise DosyaHatasi("LibreOffice PDF'e çeviremedi")
        return pdf_sayfa_say(cikan_pdf)


def docx_bilgiden_say(yol):
    """Yöntem (c), .docx: dosyanın içine gömülü sayfa bilgisi (docProps/app.xml).

    Word'ün kaydettiği 'Pages' değeri okunur. Bu bir TAHMİNİ değerdir
    (kâğıt boyutu/printer'a göre Word'de değişebilir).
    """
    with zipfile.ZipFile(yol) as arsiv:
        try:
            icerik = arsiv.read("docProps/app.xml").decode("utf-8", "ignore")
        except KeyError:
            raise DosyaHatasi("dosyada sayfa bilgisi yok (docProps/app.xml)")
    eslesme = re.search(r"<Pages>(\d+)</Pages>", icerik)
    if not eslesme:
        raise DosyaHatasi("dosyada sayfa bilgisi yok (Pages)")
    return int(eslesme.group(1))


def doc_bilgiden_say(yol):
    """Yöntem (c), eski .doc: dosyanın özet bilgisi (SummaryInformation).

    Eski Word biçimi .doc dosyalarında sayfa sayısı dosya özelliklerinde
    kayıtlıdır. Bu da bir TAHMİNİ değerdir.
    """
    import olefile
    ole = olefile.OleFileIO(str(yol))
    try:
        meta = ole.get_metadata()
    finally:
        ole.close()
    if getattr(meta, "num_pages", None):
        return int(meta.num_pages)
    raise DosyaHatasi("dosyada sayfa bilgisi yok (özet bilgi)")


# ---------------------------------------------------------------------------
# POWERPOINT SAYFA (SLAYT) SAYMA
# ---------------------------------------------------------------------------

def pptx_slayt_say(yol):
    """.pptx içindeki slayt sayısını okur (ppt/slides/slideN.xml).

    Slayt sayısı, basılacak sayfa sayısıyla aynıdır; tahmin değildir.
    """
    with zipfile.ZipFile(yol) as arsiv:
        slaytlar = [ad for ad in arsiv.namelist()
                    if re.fullmatch(r"ppt/slides/slide\d+\.xml", ad)]
    if not slaytlar:
        raise DosyaHatasi("PowerPoint dosyasında slayt bulunamadı")
    return len(slaytlar)


# ---------------------------------------------------------------------------
# DOSYA TARAMA VE HESAP
# ---------------------------------------------------------------------------

def dosyalari_bul(kok):
    """Klasörü ve tüm alt klasörleri tarayıp desteklenen dosyaları listeler."""
    bulunan = []
    for klasor, _alt_klasorler, isimler in os.walk(kok):
        for isim in isimler:
            yol = Path(klasor) / isim
            if yol.suffix.lower() in UZANTILAR:
                bulunan.append(yol)
    # Türkçe karakter/boşluk içeren adlar da düzgün sıralansın
    bulunan.sort(key=lambda p: str(p).lower())
    return bulunan


def sayfa_say(yol, word_sayici, soffice_yolu, renk_kontrolu_var):
    """Tek bir dosyanın sayfa ve renkli sayfa sayısını bulur.

    Dönüş: (sayfa, renkli, yöntem, tahmini_mi, uyari)
    — sorun olursa DosyaHatasi fırlatır.
    — 'renkli' = kaç sayfanın renkli olduğu. Kontrol edilemiyorsa 0'dır.
    — 'uyari'  = fiyatı etkileyebilecek, ama dosyayı düşürmeyen sorun
                 (ör. renk kontrolü yapılamadı). Sorun yoksa None.
    """
    uzanti = yol.suffix.lower()

    if uzanti == ".pdf":
        sayfa = pdf_sayfa_say(yol)
        if renk_kontrolu_var:
            renkli, uyari = pdf_renkli_say(yol)
        else:
            # pypdfium2 yok: bu durum başta bir kez duyurulur, her
            # dosyada tekrar uyarı üretmeyiz.
            renkli, uyari = None, None
        return sayfa, (renkli or 0), "PDF bilgisi", False, uyari

    if uzanti in (".jpg", ".jpeg", ".png", ".tif", ".tiff"):
        sayfa, renkli = resim_say(yol)
        return sayfa, renkli, "Resim kuralı", False, None

    if uzanti == ".pptx":
        renk_uyarisi = ("PowerPoint dosyasında renk kontrol edilemedi; "
                        "siyah-beyaz sayıldı")
        return pptx_slayt_say(yol), 0, "PowerPoint bilgisi", False, renk_uyarisi
    if uzanti == ".ppt":
        # Eski .ppt biçiminden slayt sayısı güvenilir okunamaz: PDF'e çevir.
        if soffice_yolu:
            return (libreoffice_ile_say(yol, soffice_yolu), 0,
                    "LibreOffice→PDF", False,
                    "PowerPoint dosyasında renk kontrol edilemedi; "
                    "siyah-beyaz sayıldı")
        raise DosyaHatasi(
            "eski .ppt dosyası için LibreOffice gerekli (kurulu değil)")

    # Word dosyalarında renk anlaşılamaz: siyah-beyaz kabul edilir.
    # Bu fiyatı etkileyebileceği için her Word dosyası uyarı taşır.
    renk_uyarisi = "Word dosyasında renk kontrol edilemedi; siyah-beyaz sayıldı"

    # --- Word dosyaları: üç yöntem sırayla denenir ---
    # (a) Microsoft Word — en doğrusu
    if word_sayici.uygulama:
        try:
            return word_sayici.say(yol), 0, "Word", False, renk_uyarisi
        except Exception as e:
            raise DosyaHatasi(f"Word açamadı ({e})")

    # (b) LibreOffice ile PDF'e çevirip saymak
    if soffice_yolu:
        return (libreoffice_ile_say(yol, soffice_yolu), 0,
                "LibreOffice→PDF", False, renk_uyarisi)

    # (c) Dosyanın içindeki bilgi (TAHMİNİ)
    if uzanti == ".docx":
        return (docx_bilgiden_say(yol), 0, "Dosya bilgisi", True,
                renk_uyarisi)
    return (doc_bilgiden_say(yol), 0, "Dosya bilgisi", True, renk_uyarisi)


def hesapla(satir, fiyatlar):
    """Yüz, yaprak ve fiyat sütunlarını hesaplar.

    Tek yüz : yüz = sayfa × kopya,  yaprak = yüz (aynı sayı)
    Çift yüz: yüz = sayfa × kopya,  yaprak = yukarı yuvarlanmış(sayfa/2) × kopya

    Fiyat birimi: tek yüz fiyatları YÜZ başına, çift yüz fiyatları
    YAPRAK (iki yüzü de basılmış kâğıt) başınadır. Bu yüzden çift yüzde
    yaprak fiyatı iki yüze eşit paylaştırılır (fiyat / 2). Böylece:
      - 22 sayfa çift yüz = 11 yaprak × yaprak fiyatı (doğru),
      - tek yüzü renkli, diğer yüzü siyah-beyaz yaprakta her yüz
        kendi fiyatını öder (fazla para alınmaz),
      - son yaprağın boş kalan yüzü ücretlendirilmez.
    """
    if satir["sayfa"] is None:  # HATA'lı dosya
        satir["yuz"] = satir["yaprak"] = satir["fiyat"] = 0
        satir["renkli_yuz"] = 0
        return

    sayfa, kopya, renkli = satir["sayfa"], satir["kopya"], satir["renkli"]
    satir["yuz"] = sayfa * kopya
    # İşin baskı rengi seçilmişse o geçerlidir; seçilmemişse algılanan renk.
    renk_modu = satir.get("renk_modu")
    if renk_modu == "Siyah-Beyaz":
        satir["renkli_yuz"] = 0
    elif renk_modu == "Renkli":
        if fiyatlar.get(TAMAMI_RENKLI_ANAHTARI):
            # Ayar açıksa dosyanın tamamı renkli fiyattan sayılır
            satir["renkli_yuz"] = satir["yuz"]
        else:
            # Varsayılan: yalnızca gerçekten renkli sayfalar renkli,
            # kalanlar siyah-beyaz fiyattan
            satir["renkli_yuz"] = min(renkli, sayfa) * kopya
    else:
        satir["renkli_yuz"] = renkli * kopya
    if satir["baski"] == "Çift Yüz":
        satir["yaprak"] = math.ceil(sayfa / 2) * kopya
        fiyat_renkli = fiyatlar["cift_yuz_renkli"] / 2
        fiyat_siyah = fiyatlar["cift_yuz"] / 2
    else:
        satir["yaprak"] = satir["yuz"]
        fiyat_renkli = fiyatlar["tek_yuz_renkli"]
        fiyat_siyah = fiyatlar["tek_yuz"]

    siyah_yuz = satir["yuz"] - satir["renkli_yuz"]
    tutar = satir["renkli_yuz"] * fiyat_renkli + siyah_yuz * fiyat_siyah
    if satir.get("kagit") == "A3":
        try:
            carpan = float(fiyatlar.get(A3_CARPANI_ANAHTARI,
                                        VARSAYILAN_A3_CARPANI))
        except (TypeError, ValueError):
            carpan = VARSAYILAN_A3_CARPANI
        if not math.isfinite(carpan) or carpan <= 0:
            carpan = VARSAYILAN_A3_CARPANI
        tutar *= carpan
    # Kopya sayısı yüz sayısına zaten dahil; sonuç kuruşa yuvarlanır.
    satir["fiyat"] = kurus_yuvarla(tutar)


def sayi_metni(deger):
    """Ondalıklı sayıyı Türkçe biçimde yazar: 12.5 -> '12,5', 10 -> '10'."""
    try:
        deger = float(deger)
    except (TypeError, ValueError):
        return str(deger)
    if abs(deger - round(deger)) < 1e-9:
        return str(int(round(deger)))
    return f"{deger:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def baski_satirlari(satirlar, fiyatlar=None):
    """Kasiyer özetini seçenek seçenek döndürür.

    Her satır: kagit (A4/A3), renk (Renkli/Siyah-Beyaz), baski
    (Tek Yüz/Çift Yüz), yuz (yüz sayısı), sayi (ekranda gösterilecek
    değer) ve birim ("yüz" ya da "yaprak"). `fiyatlar` verilirse her
    grubun A3 çarpanı dahil tutarı da `fiyat` alanına yazılır.

    Tek yüzde birim yüzdür: sayı = yüz sayısı.
    Çift yüzde birim yapraktır: sayı = yüz sayısı / 2 (yarım yaprak
    olabilir; fiyat yarım yaprak üzerinden zaten böyle hesaplanıyor).
    """
    gruplar = {}
    for s in satirlar:
        if s["sayfa"] is None or s.get("not") == "desteklenmiyor":
            continue
        if s.get("basilamaz"):
            continue
        kagit = s.get("kagit") or "A4"
        renkli = s["renkli_yuz"]
        siyah = s["yuz"] - renkli
        for renk, adet in (("Renkli", renkli), ("Siyah-Beyaz", siyah)):
            if adet <= 0:
                continue
            anahtar = (kagit, renk, s["baski"])
            grup = gruplar.setdefault(anahtar, {
                "kagit": kagit, "renk": renk, "baski": s["baski"], "yuz": 0})
            grup["yuz"] += adet

    sonuc = []
    for grup in gruplar.values():
        if grup["baski"] == "Çift Yüz":
            grup["birim"] = "yaprak"
            grup["sayi"] = grup["yuz"] / 2.0
        else:
            grup["birim"] = "yüz"
            grup["sayi"] = grup["yuz"]
        if fiyatlar is not None:
            if grup["baski"] == "Çift Yüz":
                anahtar = ("cift_yuz_renkli" if grup["renk"] == "Renkli"
                           else "cift_yuz")
                birim_fiyat = fiyatlar[anahtar] / 2.0
            else:
                anahtar = ("tek_yuz_renkli" if grup["renk"] == "Renkli"
                           else "tek_yuz")
                birim_fiyat = fiyatlar[anahtar]
            carpan = 1.0
            if grup["kagit"] == "A3":
                carpan = float(fiyatlar.get(A3_CARPANI_ANAHTARI,
                                            VARSAYILAN_A3_CARPANI))
            grup["fiyat"] = kurus_yuvarla(
                grup["yuz"] * birim_fiyat * carpan)
        sonuc.append(grup)
    # Okunaklı ve hep aynı sıra: A4 önce, siyah-beyaz önce, tek yüz önce
    sonuc.sort(key=lambda g: (g["kagit"], g["renk"] != "Siyah-Beyaz",
                              g["baski"] != "Tek Yüz"))
    return sonuc


def baski_satiri_metni(grup):
    """Bir özet grubunu tek satır metne çevirir (kasiyer için)."""
    metin = (f"{grup['kagit']} · {grup['renk'].lower()} · "
             f"{grup['baski'].lower()} — {sayi_metni(grup['sayi'])} "
             f"{grup['birim']}")
    if "fiyat" in grup:
        metin += f" — {para(grup['fiyat'])} TL"
    return metin


def baski_ozeti(satirlar):
    """Kasiyer için baskı sayılarını toplar.

    Sayılamayan ve desteklenmeyen satırlar katılmaz. Dönüş sözlüğü:
    dosya, sayfa, yuz, renkli_yuz, siyah_yuz, yaprak, a4, a3, kopya.
    'a4'/'a3' bu ölçüyle basılacak İŞ (dosya) sayısıdır.
    """
    ozet = {"dosya": 0, "sayfa": 0, "yuz": 0, "renkli_yuz": 0,
            "siyah_yuz": 0, "yaprak": 0, "a4": 0, "a3": 0, "kopya": 0}
    for s in satirlar:
        if s["sayfa"] is None or s.get("not") == "desteklenmiyor":
            continue
        ozet["dosya"] += 1
        ozet["sayfa"] += s["sayfa"] or 0
        ozet["yuz"] += s["yuz"]
        ozet["renkli_yuz"] += s["renkli_yuz"]
        ozet["siyah_yuz"] += s["yuz"] - s["renkli_yuz"]
        ozet["yaprak"] += s["yaprak"]
        ozet["kopya"] += s["kopya"]
        if s.get("kagit") == "A3":
            ozet["a3"] += 1
        else:
            ozet["a4"] += 1
    return ozet


def secili_toplam(satirlar):
    """Kasaya gidecek toplam: dosya, yüz, yaprak ve fiyat.

    Sayılmamış (sayfa None), HATA, desteklenmiyor ve basılamaz
    satırlar katılmaz. Fiyat kuruşa yuvarlanır.
    """
    toplam = {"dosya": 0, "yuz": 0, "yaprak": 0}
    fiyat = Decimal("0")
    for s in satirlar:
        notu = s.get("not") or ""
        if (s.get("sayfa") is None or notu.startswith("HATA")
                or notu == "desteklenmiyor" or s.get("basilamaz")):
            continue
        toplam["dosya"] += 1
        toplam["yuz"] += s.get("yuz") or 0
        toplam["yaprak"] += s.get("yaprak") or 0
        fiyat += Decimal(str(s.get("fiyat") or 0))
    toplam["fiyat"] = kurus_yuvarla(fiyat)
    return toplam


# ---------------------------------------------------------------------------
# ÇIKTI: EKRAN TABLOSU + CSV
# ---------------------------------------------------------------------------

SUTUNLAR = ["Sıra", "Durum", "Dosya", "Tür", "Sayfa", "Renkli",
            "Baskı Rengi", "Baskı", "Kâğıt", "Kopya", "Yüz", "Yaprak",
            "Fiyat", "Yöntem", "Not"]


def para(girdi):
    """Parayı Türkçe biçimde yazar: 1234.5 -> '1.234,50'."""
    return f"{girdi:,.2f}".translate(str.maketrans(",.", ".,"))


def not_metni(satir):
    """Satırın 'Not' sütununda görünecek metni birleştirir.

    'not' (HATA / TAHMİNİ / desteklenmiyor) ile 'uyari' (ör. renk
    kontrolü yapılamadı) ayrı tutulur ki süzgeçler bozulmasın; ekranda
    ve CSV'de birlikte gösterilir. Basılmış satır da burada işaretlenir.
    """
    parcalar = []
    if satir.get("not"):
        parcalar.append(satir["not"])
    if satir.get("uyari"):
        parcalar.append(f"UYARI: {satir['uyari']}")
    if satir.get("renk_uyarisi"):
        parcalar.append(f"UYARI: {satir['renk_uyarisi']}")
    if satir.get("basilamaz"):
        parcalar.append(f"BASILAMAZ: {satir['basilamaz']}")
    if satir.get("basildi"):
        parcalar.append("BASILDI")
    return " — ".join(parcalar)


def renk_uyarisi(satir):
    """Renkli seçilmiş ama dosyada renkli sayfa yoksa uyarı metni döndürür.

    Boş dize: uyarı gerekmiyor (ya siyah-beyaz seçili ya da renkli sayfa var).
    Müşteri boşuna renkli parası ödemesin diye kasiyer uyarılır.
    """
    if (satir.get("renk_modu") == "Renkli"
            and satir.get("sayfa")
            and not satir.get("renkli")):
        return ("Renkli seçildi ama dosyada renkli sayfa bulunamadı. "
                "Kontrol edin: renkli fiyat yazılmasın.")
    return ""


def kagit_metni(satir):
    """Kâğıt sütununda görünecek metin. Ölçü tahmin edildiyse yıldız konur."""
    kagit = satir.get("kagit") or "-"
    if kagit != "-" and satir.get("kagit_tahmini"):
        return kagit + "*"
    return kagit


def satir_listeye_cevir(satir):
    """Satır sözlüğünü tablo/CSV için düz metin listesine çevirir."""
    hata_mi = satir["not"].startswith("HATA")
    return [
        str(satir.get("sira") or "-"),
        satir.get("durum") or "-",
        satir["dosya"],
        satir["tur"],
        "-" if hata_mi else str(satir["sayfa"]),
        "-" if hata_mi else str(satir["renkli"]),
        "-" if hata_mi else (satir.get("renk_modu") or "-"),
        satir["baski"],
        "-" if hata_mi else kagit_metni(satir),
        str(satir["kopya"]),
        "-" if hata_mi else str(satir["yuz"]),
        "-" if hata_mi else str(satir["yaprak"]),
        para(satir["fiyat"]),
        satir["yontem"],
        not_metni(satir),
    ]


def tablo_yazdir(satirlar):
    """Sonuçları ekranda hizalı bir tablo olarak yazdırır."""
    liste = [satir_listeye_cevir(s) for s in satirlar]
    if not liste:
        print("Tablo: dosya yok.")
        return

    # Her sütunun genişliğini içeriğe göre ayarla (dosya adı en çok 45 karakter)
    genislikler = []
    for i, baslik in enumerate(SUTUNLAR):
        en_uzun = max([baslik] + [str(s[i]) for s in liste], key=len)
        genislikler.append(min(len(en_uzun), 45 if i == 0 else 22))

    cizgi = "+".join("-" * (g + 2) for g in genislikler)
    baslik_satiri = " | ".join(b.ljust(g) for b, g in zip(SUTUNLAR, genislikler))
    print(cizgi)
    print(baslik_satiri)
    print(cizgi)
    for s in liste:
        hucreler = [str(v)[:g].ljust(g) for v, g in zip(s, genislikler)]
        print(" | ".join(hucreler))
    print(cizgi)


def csv_kaydet(satirlar, csv_yolu):
    """Sonucu Excel'de düzgün açılan CSV'ye yazar. Başarılıysa True.

    - 'utf-8-sig' kodlaması Excel'de Türkçe karakterlerin bozulmasını engeller
    - ';' ayırıcısı Türkçe Excel'in standart ayırıcısıdır
    """
    try:
        with open(csv_yolu, "w", newline="", encoding="utf-8-sig") as dosya:
            yazici = csv.writer(dosya, delimiter=";")
            yazici.writerow(SUTUNLAR)
            for satir in satirlar:
                yazici.writerow(satir_listeye_cevir(satir))
    except OSError as e:
        print(f"\nUYARI: CSV kaydedilemedi ({e}). "
              f"Dosya Excel'de açık olabilir ya da klasör yazılamıyor.")
        return False
    print(f"\nCSV kaydedildi: {csv_yolu}")
    return True


def toplam_ve_uyarilar(satirlar):
    """Genel toplamı ve hatalı/tahmini/uyarılı dosya bilgilerini yazar."""
    tamam = [s for s in satirlar if not s["not"].startswith("HATA")]
    hatali = [s for s in satirlar if s["not"].startswith("HATA")]
    tahmini = [s for s in satirlar if s["not"].startswith("TAHMİNİ")]
    uyarili = [s for s in satirlar if s.get("uyari")]

    ozet = baski_ozeti(satirlar)
    print("\n===== GENEL TOPLAM / KASİYER ÖZETİ =====")
    print(f"Dosya   : {len(satirlar)} "
          f"(sayılan {len(tamam)}, hatalı {len(hatali)})")
    print(f"Sayfa   : {ozet['sayfa']}  "
          f"(renkli: {sum(s['renkli'] or 0 for s in tamam)})")
    print(f"Yüz     : {ozet['yuz']}  "
          f"(renkli: {ozet['renkli_yuz']}, siyah-beyaz: {ozet['siyah_yuz']})")
    print(f"Yaprak  : {ozet['yaprak']}  "
          f"(A4 iş: {ozet['a4']}, A3 iş: {ozet['a3']})")
    print(f"Fiyat   : {para(sum(s['fiyat'] for s in tamam))} TL")
    print("Not: Çift yüz fiyatı YAPRAK başınadır; yaprak fiyatı iki "
          "yüze paylaştırılır.")

    if hatali:
        print("\n----- UYARI: SAYILAMAYAN DOSYALAR -----")
        for s in hatali:
            print(f"  HATA   {s['dosya']}  ({s['not']})")
    if tahmini:
        print("\n----- UYARI: SAYFASI TAHMİNİ OLAN DOSYALAR -----")
        for s in tahmini:
            print(f"  TAHMİNİ {s['dosya']}  (yöntem: {s['yontem']})")
    if uyarili:
        print("\n----- UYARI: FİYATI ETKİLEYEBİLECEK DURUMLAR -----")
        for s in uyarili:
            print(f"  UYARI  {s['dosya']}  ({s['uyari']})")


# ---------------------------------------------------------------------------
# ANA PROGRAM
# ---------------------------------------------------------------------------

def argumenleri_oku():
    cozumleyici = argparse.ArgumentParser(
        description="Fotokopi sayfa sayacı ve fiyat hesaplayıcı")
    cozumleyici.add_argument("klasor", help="Taranacak klasörün yolu")
    cozumleyici.add_argument("--cift", action="store_true",
                             help="Tüm dosyalar çift yüz sayılsın (varsayılan tek yüz)")
    cozumleyici.add_argument("--kopya", type=int, default=1,
                             help="Her dosyanın kopya adedi (varsayılan 1)")
    cozumleyici.add_argument("--csv", default=None,
                             help="CSV çıktı dosyasının yolu (varsayılan: sayac_sonuc.csv)")
    cozumler = cozumleyici.parse_args()
    if cozumler.kopya < 1:
        cozumleyici.error("--kopya en az 1 olmalı")
    return cozumler


def main():
    args = argumenleri_oku()
    kok = Path(args.klasor).expanduser()
    if not kok.is_dir():
        sys.exit(f"HATA: Klasör bulunamadı: {kok}")

    fiyat_uyarilari = []
    fiyatlar = fiyatlar_yukle(fiyat_uyarilari)
    for uyari in fiyat_uyarilari:
        print(f"UYARI: {uyari}")
    if not any(fiyatlar.values()):
        print("UYARI: Tüm fiyatlar 0 görünüyor; fiyatlar.json dosyasını "
              "kontrol edin. Hesaplanan tutarlar 0 TL olacak.")
    baski = "Çift Yüz" if args.cift else "Tek Yüz"

    # Word ve LibreOffice var mı, en başta bir kez bakılır
    soffice_yolu = libreoffice_bul()
    word_sayici = WordSayici()
    if word_sayici.ac():
        print("Bilgi: Microsoft Word bulundu, Word dosyaları Word ile sayılacak.")
    elif soffice_yolu:
        print("Bilgi: LibreOffice bulundu, Word dosyaları PDF'e çevrilerek sayılacak.")
    else:
        print("Bilgi: Word ve LibreOffice yok, Word dosyalarının sayfası "
              "dosya içi bilgiden TAHMİNİ okunacak.")

    # pypdfium2 kuruluysa PDF'lerde renk kontrolü yapabiliriz
    try:
        import pypdfium2  # noqa: F401 (kurulu mu diye bakıyoruz)
        renk_kontrolu_var = True
        print("Bilgi: Renk kontrolü açık (PDF sayfaları tek tek kontrol edilir).")
    except ImportError:
        renk_kontrolu_var = False
        print("Bilgi: pypdfium2 kurulu değil, PDF'lerde renk kontrolü yapılamaz "
              "(tüm sayfalar siyah-beyaz sayılır).")

    try:
        satirlar = []
        for yol in dosyalari_bul(kok):
            # Klasöre göre kısa ad (alt klasörler de görünsün diye)
            kisa_ad = yol.relative_to(kok)
            satir = {
                "dosya": str(kisa_ad),
                "tur": UZANTILAR[yol.suffix.lower()],
                "sayfa": None, "renkli": 0, "kopya": args.kopya, "baski": baski,
                "renk_modu": "", "kagit": "", "kagit_tahmini": False,
                "yuz": 0, "renkli_yuz": 0, "yaprak": 0, "fiyat": 0.0,
                "yontem": "", "not": "", "uyari": "",
            }
            try:
                sayfa, renkli, yontem, tahmini_mi, uyari = sayfa_say(
                    yol, word_sayici, soffice_yolu, renk_kontrolu_var)
                satir["sayfa"] = sayfa
                satir["renkli"] = renkli
                satir["yontem"] = yontem
                satir["uyari"] = uyari or ""
                if tahmini_mi:
                    satir["not"] = "TAHMİNİ"
                kagit, _kaynak = kagit_onerisi(yol, satir["tur"])
                if kagit:
                    satir["kagit"] = kagit
                else:
                    satir["kagit"] = "A4"
                    satir["kagit_tahmini"] = True
                    satir["uyari"] = ((satir["uyari"] + "; ") if satir["uyari"]
                                      else "") + "kâğıt ölçüsü anlaşılamadı; A4 varsayıldı"
                satir["renk_modu"] = "Renkli" if renkli else "Siyah-Beyaz"
            except DosyaHatasi as e:
                satir["yontem"] = "-"
                satir["not"] = f"HATA: {e}"
            except Exception as e:
                # Hiçbir beklenmedik sorun programı çökertmesin
                satir["yontem"] = "-"
                satir["not"] = f"HATA: beklenmeyen sorun ({type(e).__name__}: {e})"
            hesapla(satir, fiyatlar)
            satirlar.append(satir)
    finally:
        word_sayici.kapat()  # Word açıksa arkada açık kalmasın

    print(f"\nTaranan klasör: {kok}  ({len(satirlar)} dosya)\n")
    tablo_yazdir(satirlar)
    toplam_ve_uyarilar(satirlar)

    csv_yolu = Path(args.csv) if args.csv else Path(__file__).with_name("sayac_sonuc.csv")
    if not csv_kaydet(satirlar, csv_yolu):
        sys.exit(1)


if __name__ == "__main__":
    main()
