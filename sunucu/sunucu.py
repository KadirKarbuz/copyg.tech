# -*- coding: utf-8 -*-
"""FOTOKOPİ YÜKLEME SUNUCUSU — çok dükkanlı sürüm (sürüm 4)
=========================================================

Müşteri telefondan dükkanın QR'ını okutur, dosyasını yükler; sunucu dosyayı
yalnızca SAKLAR ve o dükkanın programına TESLİM eder. Dosya burada açılmaz,
çevrilmez, yazdırılmaz. Tek istisna ZIP'tir: güvenlik sınırları içinde
açılır ve içindeki yazdırılabilir dosyalar ayrı ayrı iş olarak listelenir.

Dükkan sahipleri sitede kaydolur; yönetici onaylayınca dükkanın sayfası
(https://alan/d/<kod>), QR'ı ve program anahtarı çalışır.

Çalıştırma:
    python sunucu/sunucu.py                    sunucuyu başlatır
    python sunucu/sunucu.py yonetici-ekle      yönetici hesabı açar

Bütün ayarlar `sunucu/ayarlar.json` dosyasındadır. Veri SQLite'tadır
(`veri/copyg.db`). Bağımlılık: yalnızca Python standart kütüphanesi.
"""

import base64
import getpass
import hashlib
import hmac
import io
import json
import math
import re
import secrets
import shutil
import sqlite3
import struct
import sys
import threading
import time
import unicodedata
import uuid
import zipfile
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

try:  # paket olarak (testler) ya da betik olarak (servis) çalışabilir
    from . import qrkod
except ImportError:  # pragma: no cover
    import qrkod

KOK = Path(__file__).resolve().parent
AYAR_DOSYASI = KOK / "ayarlar.json"

# Yüklenebilecek türler ve içerik imzaları (sunucu dosyayı AÇMAZ, yalnızca
# ilk baytlara bakar). Uzantı ve içerik ikisi de tutmalı.
UZANTILAR = {
    ".pdf": ("PDF", [b"%PDF-"]),
    ".jpg": ("JPEG", [b"\xff\xd8\xff"]),
    ".jpeg": ("JPEG", [b"\xff\xd8\xff"]),
    ".png": ("PNG", [b"\x89PNG\r\n\x1a\n"]),
    ".tif": ("TIFF", [b"II*\x00", b"MM\x00*"]),
    ".tiff": ("TIFF", [b"II*\x00", b"MM\x00*"]),
    ".doc": ("Word", [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"]),
    ".docx": ("Word", [b"PK\x03\x04"]),
    ".ppt": ("PowerPoint", [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"]),
    ".pptx": ("PowerPoint", [b"PK\x03\x04"]),
}
RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}

MAKS_AD_UZUNLUGU = 120

VARSAYILAN_AYARLAR = {
    "dinleme_adresi": "127.0.0.1",
    "port": 8765,
    "gizli_anahtar": "yerel-anahtar-degistir",
    "sayfa_url": "",
    "veri_klasoru": "veri",
    "dosya_limiti_mb": 50,
    "istek_basina_dosya_limiti": 10,
    "zip_icerik_limiti": 50,
    "zip_acilmis_limiti_mb": 200,
    "saatlik_ip_limiti": 60,
    "toplam_depolama_limiti_mb": 2048,
    "silme_saati": 24,
    "temizlik_araligi_dakika": 10,
    # -- sürüm 4 (çok dükkan) ----------------------------------------------
    # Eski tek anahtar "varsayılan dükkan" olarak çalışır; geçiş bitince
    # false yapılır.
    "eski_anahtar_gecerli": True,
    # Ana sayfa (/) varsayılan dükkanın yükleme sayfası olsun mu? (Eski
    # QR'lar copyg.tech'e gidiyor.) false ise ana sayfa tanıtım sayfasıdır.
    "ana_sayfa_varsayilan_dukkan": True,
    "varsayilan_dukkan_adi": "copyg",
    "dukkan_depolama_limiti_mb": 512,
    "dukkan_saatlik_yukleme_limiti": 300,
    "oturum_saati": 12,
    "giris_deneme_limiti": 10,        # 15 dakikada, IP ve e-posta başına
    "kayit_saatlik_limiti": 5,        # IP başına
    # Programı indir sayfasının paketi: <program_klasoru>/surum.json
    # ({"surum": "1.2.0", "dosya": "copyg-program-1.2.0.zip"}) + zip.
    "program_klasoru": "program",
}

HIZMETLER = ("sb", "renkli", "tek", "cift", "A4", "A3", "foto")
FIYAT_ALANLARI = ("tek_yuz", "tek_yuz_renkli", "cift_yuz", "cift_yuz_renkli")
OTURUM_CEREZI = "__Host-oturum"


class IstekHatasi(Exception):
    """İstemciye gösterilecek, kullanıcı diliyle yazılmış hata."""

    def __init__(self, mesaj, kod=400):
        super().__init__(mesaj)
        self.mesaj = mesaj
        self.kod = kod


# ---------------------------------------------------------------------------
# AYARLAR
# ---------------------------------------------------------------------------

def ayarlari_yukle(yol=AYAR_DOSYASI):
    """ayarlar.json'ı okur; eksik anahtarlar varsayılanla tamamlanır."""
    ayarlar = dict(VARSAYILAN_AYARLAR)
    if Path(yol).exists():
        try:
            veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        except Exception as e:
            raise SystemExit(f"ayarlar.json okunamadı: {e}")
        if not isinstance(veri, dict):
            raise SystemExit("ayarlar.json bir JSON nesnesi olmalı.")
        ayarlar.update({k: v for k, v in veri.items() if k in ayarlar})
    return ayarlar


# ---------------------------------------------------------------------------
# ŞİFRE, ANAHTAR, FİYAT
# ---------------------------------------------------------------------------

_SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}


def sifre_ozetle(sifre):
    tuz = secrets.token_bytes(16)
    ozet = hashlib.scrypt(sifre.encode("utf-8"), salt=tuz, dklen=32,
                          **_SCRYPT)
    return (f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}$"
            f"{tuz.hex()}${ozet.hex()}")


_SAHTE_OZET = None


def sifre_dogrula(sifre, kayitli):
    """Sabit süreli doğrulama; kayıt yoksa da aynı işi yapar."""
    global _SAHTE_OZET
    if not kayitli:
        if _SAHTE_OZET is None:
            _SAHTE_OZET = sifre_ozetle(secrets.token_hex(8))
        kayitli, gercek = _SAHTE_OZET, False
    else:
        gercek = True
    try:
        _, n, r, p, tuz, ozet = kayitli.split("$")
        hesap = hashlib.scrypt(sifre.encode("utf-8"),
                               salt=bytes.fromhex(tuz), n=int(n), r=int(r),
                               p=int(p), dklen=32)
    except Exception:
        return False
    return secrets.compare_digest(hesap.hex(), ozet) and gercek


def anahtar_ozeti(anahtar):
    return hashlib.sha256(anahtar.encode("utf-8")).hexdigest()


# İki adımlı doğrulama (TOTP, RFC 6238): telefondaki doğrulama uygulaması
# (Google/Microsoft Authenticator, Aegis...) 30 saniyede bir değişen 6 haneli
# kod üretir. HMAC-SHA1; yalnız standart kütüphane. Şimdilik yalnız yönetici.
TOTP_ADIM_SANIYE = 30


def totp_gizli_uret():
    """Yeni gizli anahtar: 20 rastgele bayt, base32 (32 harf)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def totp_kodu(gizli, adim, basamak=6):
    """Verilen 30 saniyelik adımın kodu (RFC 6238 / RFC 4226)."""
    anahtar = base64.b32decode(gizli.upper() + "=" * (-len(gizli) % 8))
    ozet = hmac.new(anahtar, struct.pack(">Q", adim), hashlib.sha1).digest()
    kayma = ozet[-1] & 0x0F
    sayi = struct.unpack(">I", ozet[kayma:kayma + 4])[0] & 0x7FFFFFFF
    return str(sayi % 10 ** basamak).zfill(basamak)


def totp_adimi_bul(gizli, kod, adim, son_adim):
    """Kod şimdiki adımın ya da saat kayması için bir öncesinin/sonrasının
    koduysa o adımı döndürür, değilse None. son_adim ve öncesi (kullanılmış
    kodlar) kabul edilmez."""
    if not isinstance(kod, str):
        return None
    kod = kod.replace(" ", "")
    if not re.fullmatch(r"[0-9]{6}", kod):
        return None
    for aday in (adim, adim - 1, adim + 1):
        if son_adim is not None and aday <= son_adim:
            continue
        if hmac.compare_digest(totp_kodu(gizli, aday), kod):
            return aday
    return None


def fiyatlari_dogrula(ham):
    """Dükkan programının gönderdiği fiyatlar.json içeriğini denetler."""
    if not isinstance(ham, dict):
        raise IstekHatasi("Fiyatlar bir JSON nesnesi olmalı.")
    sonuc = {}
    for alan in FIYAT_ALANLARI:
        deger = ham.get(alan)
        if (isinstance(deger, bool) or not isinstance(deger, (int, float))
                or not math.isfinite(deger)):
            raise IstekHatasi(f"Fiyat eksik ya da sayı değil: {alan}")
        if deger < 0 or deger > 1_000_000:
            raise IstekHatasi(f"Fiyat geçersiz: {alan}")
        sonuc[alan] = deger
    tamami = ham.get("dosya_tamami_renkli")
    if not isinstance(tamami, bool):
        raise IstekHatasi("Eksik ya da geçersiz: dosya_tamami_renkli "
                          "(true/false)")
    sonuc["dosya_tamami_renkli"] = tamami
    carpan = ham.get("a3_carpani", 2)
    if (isinstance(carpan, bool) or not isinstance(carpan, (int, float))
            or not math.isfinite(carpan) or carpan <= 0 or carpan > 1000):
        raise IstekHatasi("a3_carpani 0'dan büyük bir sayı olmalı.")
    sonuc["a3_carpani"] = carpan
    return sonuc


def fiyat_hesapla(fiyatlar, sayfa, renkli_sayfalar, renk, baski, kopya,
                  kagit="A4"):
    """Tahmini fiyat — site/fiyat.js ile BİREBİR aynı kural ve işlem sırası.

    * Siyah-beyaz seçiliyse hiçbir yüz renkli sayılmaz.
    * Renkli seçiliyse yalnız renkli sayfalar renkli fiyattan; fiyatlarda
      dosya_tamami_renkli true ise ya da renk bilgisi yoksa hepsi.
    * Tek yüz: fiyat YÜZ başına. Çift yüz: YAPRAK fiyatı iki yüze bölünür;
      yalnız dolu yüzler sayıldığı için son yaprağın boş yüzü ücretsizdir.
    * A3: A4 tutarı × a3_carpani (fiyatlarda yoksa 2).
    * Fiyat bilinmiyorsa (fiyat yok, sayfa sayısı yok) None.
    """
    if not fiyatlar or not sayfa or kagit not in ("A4", "A3"):
        return None
    if renk != "renkli":
        renkli = 0
    elif fiyatlar.get("dosya_tamami_renkli") or renkli_sayfalar is None:
        renkli = sayfa
    else:
        renkli = len({s for s in renkli_sayfalar if 1 <= s <= sayfa})
    sb = sayfa - renkli
    if baski == "cift":
        tutar = (sb * fiyatlar["cift_yuz"]
                 + renkli * fiyatlar["cift_yuz_renkli"]) / 2
    else:
        tutar = sb * fiyatlar["tek_yuz"] + renkli * fiyatlar["tek_yuz_renkli"]
    if kagit == "A3":
        tutar = tutar * fiyatlar.get("a3_carpani", 2)
    return math.floor(tutar * kopya * 100 + 0.5) / 100


def sayfa_bilgisi_dogrula(ham, uzanti):
    """Tarayıcının bildirdiği sayfa sayısı ve renkli sayfalar.

    Resim her zaman 1 sayfadır; Word/PowerPoint için sayfa bilinmez.
    """
    if not isinstance(ham, dict):
        ham = {}
    if uzanti in RESIM_UZANTILARI:
        sayfa = 1
    elif uzanti == ".pdf":
        sayfa = ham.get("sayfa")
        if isinstance(sayfa, bool) or not isinstance(sayfa, int) \
                or not 1 <= sayfa <= 10000:
            sayfa = None
    else:
        sayfa = None
    renkli = ham.get("renkli_sayfalar")
    if sayfa is None or not isinstance(renkli, list) or len(renkli) > 10000:
        renkli = None
    else:
        renkli = sorted({s for s in renkli
                         if isinstance(s, int) and not isinstance(s, bool)
                         and 1 <= s <= sayfa})
    return sayfa, renkli


# ---------------------------------------------------------------------------
# DOSYA GÜVENLİĞİ
# ---------------------------------------------------------------------------

def _ad_karakteri_uygun(karakter):
    """Adlarda tutulacak karakterler.

    Bütün yazı sistemlerinin harfleri ve rakamları geçer (Kiril, Arap,
    Fars, Çin, Türkçe…). Birleşik işaretler (é gibi harflerin ayrı
    parçaları) ve `. _ -` ile boşluk da kalır. Yol ayırıcıları, kontrol
    karakterleri ve öteki işaretler `_` olur.
    """
    return (karakter.isalnum()
            or unicodedata.category(karakter).startswith("M")
            or karakter in "._ -")


def dosya_adi_temizle(ad):
    """Yüklenen dosya adını güvenli, yol içermeyen bir ada çevirir."""
    ad = (ad or "").replace("\\", "/").split("/")[-1]
    temiz = []
    onceki_alt_cizgi = False
    for karakter in ad:
        if _ad_karakteri_uygun(karakter):
            temiz.append(karakter)
            onceki_alt_cizgi = False
        elif not onceki_alt_cizgi:
            temiz.append("_")
            onceki_alt_cizgi = True
    ad = "".join(temiz).strip(" .")
    if not ad:
        return "dosya"
    kok = Path(ad).stem[:MAKS_AD_UZUNLUGU]
    uzanti = Path(ad).suffix.lower()[:12]
    return (kok or "dosya") + uzanti


def _icerik_denetle(uzanti, bas, tarama):
    """İmza ve PDF şifre denetimi (hem bellekteki hem dosyadaki içerik)."""
    bilgi = UZANTILAR.get(uzanti)
    if not bilgi:
        return None, ("Bu dosya türü desteklenmiyor. PDF, JPG, PNG, TIFF, "
                      "Word ve PowerPoint gönderebilirsiniz.")
    tur, imzalar = bilgi
    if not any(bas.startswith(imza) for imza in imzalar):
        return None, ("Dosya içeriği uzantısıyla uyuşmuyor. Dosya bozuk "
                      "olabilir ya da adı değiştirilmiş olabilir.")
    if uzanti == ".pdf" and b"/Encrypt" in tarama:
        return None, ("PDF şifreli. Lütfen şifresiz PDF gönderin ya da "
                      "dosyayı görevliye verin.")
    return tur, None


def icerik_dogrula(uzanti, veri):
    """Uzantı ile bellekteki içeriğin ilk baytları uyuşuyor mu?

    Dönüş: (tur, hata_mesaji|None). Sunucu dosyayı AÇMAZ; yalnız imza bakar.
    """
    return _icerik_denetle(uzanti, veri[:4096], veri[:2_000_000])


def icerik_dogrula_dosya(uzanti, yol):
    """Uzantı ile diskteki dosyanın içeriği uyuşuyor mu? (belleğe almaz)"""
    try:
        with open(yol, "rb") as dosya:
            bas = dosya.read(4096)
            if uzanti == ".pdf":
                dosya.seek(0)
                tarama = dosya.read(2_000_000)
            else:
                tarama = b""
    except OSError:
        return None, "Dosya okunamadı."
    return _icerik_denetle(uzanti, bas, tarama)


def _zip_guvenli_ad(ad):
    """ZIP içindeki ad güvenli mi? (yol kaçışı, mutlak yol, sürücü harfi)"""
    ad = ad.replace("\\", "/")
    if ad.startswith("/") or ".." in ad.split("/"):
        return None
    if re.match(r"^[A-Za-z]:", ad):
        return None
    return ad


# ---------------------------------------------------------------------------
# VERİTABANI (SQLite) VE DEPO
# ---------------------------------------------------------------------------

SEMA = """
CREATE TABLE IF NOT EXISTS dukkan (
  id INTEGER PRIMARY KEY,
  kod TEXT UNIQUE NOT NULL,
  ad TEXT NOT NULL,
  eposta TEXT UNIQUE,
  sifre_ozet TEXT,
  telefon TEXT NOT NULL DEFAULT '',
  adres TEXT NOT NULL DEFAULT '',
  durum TEXT NOT NULL DEFAULT 'bekliyor',
  anahtar_ozet TEXT UNIQUE,
  acik INTEGER NOT NULL DEFAULT 1,
  duyuru TEXT NOT NULL DEFAULT '',
  hizmetler TEXT NOT NULL DEFAULT '{}',
  fiyatlar TEXT,
  fiyat_zamani TEXT,
  varsayilan INTEGER NOT NULL DEFAULT 0,
  klasor TEXT NOT NULL DEFAULT '',
  olusturma TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS isler (
  id TEXT PRIMARY KEY,
  dukkan_id INTEGER NOT NULL,
  sira INTEGER NOT NULL,
  tarih TEXT NOT NULL,
  olusturma TEXT NOT NULL,
  dosya TEXT NOT NULL,
  boyut INTEGER NOT NULL,
  ayar TEXT NOT NULL,
  kaynak TEXT NOT NULL,
  durum TEXT NOT NULL,
  durum_zamani TEXT,
  sayfa_tahmini INTEGER,
  renkli_sayfalar TEXT,
  tahmini_fiyat REAL
);
CREATE INDEX IF NOT EXISTS isler_dukkan ON isler(dukkan_id);
CREATE TABLE IF NOT EXISTS sayac (
  dukkan_id INTEGER PRIMARY KEY, tarih TEXT NOT NULL, son INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS gunluk (
  dukkan_id INTEGER NOT NULL, tarih TEXT NOT NULL, sayi INTEGER NOT NULL,
  PRIMARY KEY (dukkan_id, tarih));
CREATE TABLE IF NOT EXISTS program_anahtar (
  id INTEGER PRIMARY KEY, dukkan_id INTEGER NOT NULL,
  ozet TEXT UNIQUE NOT NULL, cihaz TEXT NOT NULL DEFAULT '',
  olusturma TEXT NOT NULL, son_kullanim TEXT,
  is_alir INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS program_anahtar_dukkan
  ON program_anahtar(dukkan_id);
CREATE TABLE IF NOT EXISTS yonetici (
  id INTEGER PRIMARY KEY, eposta TEXT UNIQUE NOT NULL,
  sifre_ozet TEXT NOT NULL, totp_gizli TEXT, totp_son_adim INTEGER);
CREATE TABLE IF NOT EXISTS oturum (
  ozet TEXT PRIMARY KEY, tur TEXT NOT NULL, sahip_id INTEGER NOT NULL,
  csrf TEXT NOT NULL, bitis TEXT NOT NULL);
"""


def varsayilan_hizmetler():
    return {h: True for h in HIZMETLER}


class Depo:
    """Dükkanlar, işler, oturumlar ve dosyalar. Erişim kilit altındadır.

    Dosyalar: veri/dosyalar/<dükkan klasörü>/<iş id>/<ad>. Varsayılan
    (eski) dükkanın klasörü kökün kendisidir: veri/dosyalar/<iş id>/ — eski
    sürümden kalan işler ve program bozulmasın diye.
    """

    def __init__(self, ayarlar, kok=KOK, saat=None):
        self.ayarlar = ayarlar
        self.kok = Path(kok)
        self.veri = self.kok / ayarlar["veri_klasoru"]
        self.dosyalar = self.veri / "dosyalar"
        self.gecici = self.veri / "gecici"
        self.kilit = threading.RLock()
        self._saat = saat or (lambda: datetime.now())
        self.dosyalar.mkdir(parents=True, exist_ok=True)
        self.gecici.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.veri / "copyg.db"),
                                  check_same_thread=False,
                                  isolation_level=None)
        self.db.row_factory = sqlite3.Row
        with self.kilit:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.executescript(SEMA)
            # Sürüm 4'ün ilk veritabanlarında "iş alan bilgisayar" sütunu yok
            sutunlar = {s["name"] for s in self.db.execute(
                "PRAGMA table_info(program_anahtar)")}
            if "is_alir" not in sutunlar:
                self.db.execute("ALTER TABLE program_anahtar ADD COLUMN "
                                "is_alir INTEGER NOT NULL DEFAULT 0")
            # İki adımlı doğrulama sütunları (2026-11-21'den önceki veriler)
            sutunlar = {s["name"] for s in self.db.execute(
                "PRAGMA table_info(yonetici)")}
            for sutun, tur in (("totp_gizli", "TEXT"),
                               ("totp_son_adim", "INTEGER")):
                if sutun not in sutunlar:
                    self.db.execute(f"ALTER TABLE yonetici ADD COLUMN "
                                    f"{sutun} {tur}")
        self.varsayilan_id = self._varsayilan_hazirla()
        with self.kilit:  # tek anahtarlı ara sürümden kalanlar cihaza taşınır
            self._yap("INSERT OR IGNORE INTO program_anahtar (dukkan_id, ozet,"
                      " cihaz, olusturma) SELECT id, anahtar_ozet, 'Panel', ?"
                      " FROM dukkan WHERE anahtar_ozet IS NOT NULL",
                      (self._zaman(),))
            self._yap("UPDATE dukkan SET anahtar_ozet=NULL")
        self._eski_veriyi_aktar()

    def kapat(self):
        """Veritabanı bağlantısını kapatır. Windows açık dosyayı silmeye izin
        vermez; testler geçici klasörü silmeden önce bunu çağırır."""
        with self.kilit:
            self.db.close()

    # -- zaman / tarih --------------------------------------------------

    def simdi(self):
        return self._saat()

    def bugun(self):
        return self.simdi().date().isoformat()

    def _zaman(self):
        return self.simdi().isoformat(timespec="seconds")

    # -- sorgu yardımcıları ------------------------------------------------

    def _hepsi(self, sql, parametre=()):
        with self.kilit:
            return [dict(s) for s in self.db.execute(sql, parametre)]

    def _bir(self, sql, parametre=()):
        with self.kilit:
            satir = self.db.execute(sql, parametre).fetchone()
            return dict(satir) if satir else None

    def _yap(self, sql, parametre=()):
        with self.kilit:
            return self.db.execute(sql, parametre)

    # -- kurulum / geçiş ---------------------------------------------------

    def _varsayilan_hazirla(self):
        with self.kilit:
            satir = self._bir("SELECT id FROM dukkan WHERE varsayilan=1")
            if satir:
                return satir["id"]
            imlec = self._yap(
                "INSERT INTO dukkan (kod, ad, durum, hizmetler, varsayilan, "
                "klasor, olusturma) VALUES (?, ?, 'onayli', ?, 1, '', ?)",
                (secrets.token_urlsafe(12),
                 str(self.ayarlar.get("varsayilan_dukkan_adi") or "copyg"),
                 json.dumps(varsayilan_hizmetler()), self._zaman()))
            return imlec.lastrowid

    def _eski_veriyi_aktar(self):
        """Sürüm 3'ün isler.json / sayac.json dosyalarını bir kez aktarır."""
        eski = self.veri / "isler.json"
        if eski.exists():
            try:
                isler = json.loads(eski.read_text(encoding="utf-8"))
            except Exception:
                isler = {}
            with self.kilit:
                for kayit in (isler or {}).values():
                    try:
                        self._yap(
                            "INSERT OR IGNORE INTO isler (id, dukkan_id, sira,"
                            " tarih, olusturma, dosya, boyut, ayar, kaynak, "
                            "durum, durum_zamani) VALUES "
                            "(?,?,?,?,?,?,?,?,?,?,?)",
                            (kayit["id"], self.varsayilan_id,
                             int(kayit.get("sira") or 0),
                             kayit.get("tarih") or self.bugun(),
                             kayit.get("olusturma") or self._zaman(),
                             kayit["dosya"], int(kayit.get("boyut") or 0),
                             json.dumps(ayar_dogrula(kayit.get("ayar"))),
                             kayit.get("kaynak") or "yukleme",
                             kayit.get("durum") or "bekliyor",
                             kayit.get("durum_zamani")))
                    except Exception:
                        continue
            eski.replace(eski.with_name("isler.json.aktarildi"))
        sayac = self.veri / "sayac.json"
        if sayac.exists():
            try:
                veri = json.loads(sayac.read_text(encoding="utf-8"))
                self._yap("INSERT OR REPLACE INTO sayac VALUES (?,?,?)",
                          (self.varsayilan_id, str(veri.get("tarih")),
                           int(veri.get("son", 0))))
            except Exception:
                pass
            sayac.replace(sayac.with_name("sayac.json.aktarildi"))

    # -- iş kayıtları ------------------------------------------------------

    @staticmethod
    def _is_sozluk(satir):
        kayit = {
            "id": satir["id"],
            "sira": satir["sira"],
            "tarih": satir["tarih"],
            "olusturma": satir["olusturma"],
            "dosya": satir["dosya"],
            "boyut": satir["boyut"],
            "ayar": json.loads(satir["ayar"]),
            "kaynak": satir["kaynak"],
            "durum": satir["durum"],
            "dukkan_id": satir["dukkan_id"],
            "sayfa_tahmini": satir["sayfa_tahmini"],
            "renkli_sayfalar": (json.loads(satir["renkli_sayfalar"])
                                if satir["renkli_sayfalar"] else None),
            "tahmini_fiyat": satir["tahmini_fiyat"],
        }
        if satir["durum_zamani"]:
            kayit["durum_zamani"] = satir["durum_zamani"]
        return kayit

    @property
    def isler(self):
        """Bütün işler {id: kayıt} (salt okunur görünüm)."""
        return {s["id"]: self._is_sozluk(s)
                for s in self._hepsi("SELECT * FROM isler")}

    def _klasor(self, dukkan_id):
        satir = self._bir("SELECT klasor FROM dukkan WHERE id=?",
                          (dukkan_id,))
        alt = satir["klasor"] if satir else ""
        return self.dosyalar / alt if alt else self.dosyalar

    def is_klasoru(self, is_id, dukkan_id):
        return self._klasor(dukkan_id) / is_id

    def yeni_sira(self, dukkan_id=None):
        """Dükkanın günlük sıra numarası; gün değişince 1'den başlar."""
        dukkan_id = dukkan_id or self.varsayilan_id
        with self.kilit:
            bugun = self.bugun()
            satir = self._bir("SELECT tarih, son FROM sayac WHERE "
                              "dukkan_id=?", (dukkan_id,))
            son = satir["son"] if satir and satir["tarih"] == bugun else 0
            son += 1
            self._yap("INSERT OR REPLACE INTO sayac VALUES (?,?,?)",
                      (dukkan_id, bugun, son))
            return son

    def is_ekle(self, sira, dosya_adi, veri, ayar, kaynak="yukleme",
                dukkan_id=None, bilgi=None):
        """Dosyayı (bellekteki baytlardan) diske yazar, işi kaydeder."""
        dukkan_id = dukkan_id or self.varsayilan_id
        with self.kilit:
            is_id = uuid.uuid4().hex
            klasor = self.is_klasoru(is_id, dukkan_id)
            klasor.mkdir(parents=True, exist_ok=False)
            guvenli = dosya_adi_temizle(dosya_adi)
            (klasor / guvenli).write_bytes(veri)
            return self._is_kaydet(is_id, guvenli, len(veri), sira, ayar,
                                   kaynak, dukkan_id, bilgi)

    def is_ekle_dosya(self, sira, dosya_adi, kaynak_yol, ayar,
                      kaynak="yukleme", dukkan_id=None, bilgi=None):
        """Geçici dosyayı yerine TAŞIYARAK işi kaydeder (belleğe almaz)."""
        dukkan_id = dukkan_id or self.varsayilan_id
        with self.kilit:
            is_id = uuid.uuid4().hex
            klasor = self.is_klasoru(is_id, dukkan_id)
            klasor.mkdir(parents=True, exist_ok=False)
            guvenli = dosya_adi_temizle(dosya_adi)
            yol = klasor / guvenli
            shutil.move(str(kaynak_yol), str(yol))
            return self._is_kaydet(is_id, guvenli, yol.stat().st_size,
                                   sira, ayar, kaynak, dukkan_id, bilgi)

    def _is_kaydet(self, is_id, guvenli, boyut, sira, ayar, kaynak,
                   dukkan_id, bilgi):
        bilgi = bilgi or {}
        renkli = bilgi.get("renkli_sayfalar")
        self._yap(
            "INSERT INTO isler (id, dukkan_id, sira, tarih, olusturma, dosya,"
            " boyut, ayar, kaynak, durum, sayfa_tahmini, renkli_sayfalar, "
            "tahmini_fiyat) VALUES (?,?,?,?,?,?,?,?,?,'bekliyor',?,?,?)",
            (is_id, dukkan_id, sira, self.bugun(), self._zaman(), guvenli,
             boyut, json.dumps(ayar), kaynak, bilgi.get("sayfa"),
             json.dumps(renkli) if renkli is not None else None,
             bilgi.get("tahmini_fiyat")))
        return self.is_getir(is_id)

    def _is_satiri(self, is_id, dukkan_id=None):
        satir = self._bir("SELECT * FROM isler WHERE id=?", (is_id,))
        if not satir or (dukkan_id is not None
                         and satir["dukkan_id"] != dukkan_id):
            return None
        return satir

    def dosya_yolu(self, is_id, dukkan_id=None):
        satir = self._is_satiri(is_id, dukkan_id)
        if not satir:
            return None
        yol = self.is_klasoru(is_id, satir["dukkan_id"]) / satir["dosya"]
        return yol if yol.is_file() else None

    def is_getir(self, is_id, dukkan_id=None):
        satir = self._is_satiri(is_id, dukkan_id)
        return self._is_sozluk(satir) if satir else None

    def isleri_listele(self, durum=None, dukkan_id=None):
        """İşleri sıra numarasına göre verir (en eski önce)."""
        sql, parametre = "SELECT * FROM isler WHERE 1=1", []
        if durum is not None:
            sql += " AND durum=?"
            parametre.append(durum)
        if dukkan_id is not None:
            sql += " AND dukkan_id=?"
            parametre.append(dukkan_id)
        sql += " ORDER BY tarih, sira, olusturma"
        return [self._is_sozluk(s) for s in self._hepsi(sql, parametre)]

    def durum_guncelle(self, is_id, durum, dukkan_id=None):
        with self.kilit:
            if not self._is_satiri(is_id, dukkan_id):
                return None
            self._yap("UPDATE isler SET durum=?, durum_zamani=? WHERE id=?",
                      (durum, self._zaman(), is_id))
            return self.is_getir(is_id)

    def is_sil(self, is_id, dukkan_id=None):
        with self.kilit:
            satir = self._is_satiri(is_id, dukkan_id)
            if not satir:
                return None
            self._yap("DELETE FROM isler WHERE id=?", (is_id,))
            shutil.rmtree(self.is_klasoru(is_id, satir["dukkan_id"]),
                          ignore_errors=True)
            return self._is_sozluk(satir)

    def eskileri_sil(self):
        """silme_saati'nden eski işleri, dosyalarını ve oturumları siler."""
        with self.kilit:
            sinir = self.simdi() - timedelta(hours=self.ayarlar["silme_saati"])
            silinen = []
            for satir in self._hepsi("SELECT id, dukkan_id, olusturma "
                                     "FROM isler"):
                try:
                    olus = datetime.fromisoformat(satir["olusturma"])
                except Exception:
                    olus = sinir - timedelta(seconds=1)
                if olus < sinir:
                    self._yap("DELETE FROM isler WHERE id=?", (satir["id"],))
                    shutil.rmtree(self.is_klasoru(satir["id"],
                                                  satir["dukkan_id"]),
                                  ignore_errors=True)
                    silinen.append(satir["id"])
            self._yap("DELETE FROM oturum WHERE bitis < ?", (self._zaman(),))
            self._gecici_temizle()
            return silinen

    # -- yükleme sırasında geçici dosyalar --------------------------------

    def yeni_gecici_klasor(self):
        """Bir yükleme isteğinin parçaları için geçici klasör açar."""
        klasor = self.gecici / uuid.uuid4().hex
        klasor.mkdir(parents=True, exist_ok=False)
        return klasor

    def _gecici_temizle(self):
        """Yarıda kalan isteklerden artakalan geçici klasörleri siler."""
        sinir = self.simdi() - timedelta(hours=1)
        try:
            girdiler = list(self.gecici.iterdir())
        except OSError:
            return
        for girdi in girdiler:
            try:
                if datetime.fromtimestamp(girdi.stat().st_mtime) < sinir:
                    shutil.rmtree(girdi, ignore_errors=True)
            except OSError:
                pass

    def toplam_boyut(self, dukkan_id=None):
        """İş dosyalarının toplam baytı (hepsi ya da bir dükkanınki)."""
        if dukkan_id is None:
            satir = self._bir("SELECT COALESCE(SUM(boyut),0) t FROM isler")
        else:
            satir = self._bir("SELECT COALESCE(SUM(boyut),0) t FROM isler "
                              "WHERE dukkan_id=?", (dukkan_id,))
        return int(satir["t"])

    def gunluk_artir(self, dukkan_id, sayi):
        self._yap("INSERT INTO gunluk VALUES (?,?,?) ON CONFLICT(dukkan_id, "
                  "tarih) DO UPDATE SET sayi = sayi + excluded.sayi",
                  (dukkan_id, self.bugun(), sayi))

    # -- dükkanlar ---------------------------------------------------------

    @staticmethod
    def _dukkan_sozluk(satir):
        if not satir:
            return None
        d = dict(satir)
        d["hizmetler"] = {**varsayilan_hizmetler(),
                          **json.loads(d["hizmetler"] or "{}")}
        d["fiyatlar"] = json.loads(d["fiyatlar"]) if d["fiyatlar"] else None
        d["acik"] = bool(d["acik"])
        d["varsayilan"] = bool(d["varsayilan"])
        d.pop("anahtar_ozet", None)
        d.pop("sifre_ozet", None)
        return d

    def dukkan_getir(self, dukkan_id):
        d = self._dukkan_sozluk(self._bir(
            "SELECT * FROM dukkan WHERE id=?", (dukkan_id,)))
        if d:
            d["anahtar_var"] = bool(self._bir(
                "SELECT 1 FROM program_anahtar WHERE dukkan_id=?",
                (dukkan_id,)))
        return d

    def varsayilan_dukkan(self):
        return self.dukkan_getir(self.varsayilan_id)

    def dukkan_kodla(self, kod):
        return self._dukkan_sozluk(self._bir(
            "SELECT * FROM dukkan WHERE kod=?", (kod,)))

    def dukkan_anahtarla(self, anahtar):
        """Program anahtarından dükkanı bulur (son kullanımı işler)."""
        if not anahtar:
            return None
        ozet = anahtar_ozeti(anahtar)
        satir = self._bir("SELECT dukkan_id FROM program_anahtar WHERE "
                          "ozet=?", (ozet,))
        if not satir:
            return None
        self._yap("UPDATE program_anahtar SET son_kullanim=? WHERE ozet=?",
                  (self._zaman(), ozet))
        return self.dukkan_getir(satir["dukkan_id"])

    def dukkan_giris_bilgisi(self, eposta):
        return self._bir("SELECT id, sifre_ozet FROM dukkan WHERE eposta=?",
                         (eposta,))

    def dukkan_kaydet(self, ad, eposta, sifre, telefon, adres):
        ozet = sifre_ozetle(sifre)
        with self.kilit:
            if self._bir("SELECT 1 FROM dukkan WHERE eposta=?", (eposta,)) \
                    or self._bir("SELECT 1 FROM yonetici WHERE eposta=?",
                                 (eposta,)):
                raise IstekHatasi("Bu e-posta ile zaten bir hesap var.", 409)
            imlec = self._yap(
                "INSERT INTO dukkan (kod, ad, eposta, sifre_ozet, telefon, "
                "adres, durum, hizmetler, olusturma) VALUES "
                "(?,?,?,?,?,?,'bekliyor',?,?)",
                (secrets.token_urlsafe(12), ad, eposta, ozet, telefon, adres,
                 json.dumps(varsayilan_hizmetler()), self._zaman()))
            dukkan_id = imlec.lastrowid
            self._yap("UPDATE dukkan SET klasor=? WHERE id=?",
                      (f"d{dukkan_id}", dukkan_id))
            return dukkan_id

    def dukkan_sifre_degistir(self, eposta, sifre):
        """Dükkânın şifresini değiştirir (yönetici komutu `dukkan-sifre`).

        Dükkânın açık oturumları kapanır; programın cihaz anahtarları
        geçerli kalır (dükkânın işi durmaz). Dönüş: kapatılan oturum sayısı.
        """
        if not isinstance(sifre, str) or not 10 <= len(sifre) <= 200:
            raise IstekHatasi("Şifre 10-200 karakter olmalı.")
        ozet = sifre_ozetle(sifre)
        with self.kilit:
            satir = self._bir("SELECT id FROM dukkan WHERE eposta=?",
                              (eposta,))
            if not satir:
                raise IstekHatasi("Bu e-posta ile kayıtlı dükkân yok.", 404)
            self._yap("UPDATE dukkan SET sifre_ozet=? WHERE id=?",
                      (ozet, satir["id"]))
            return self._yap(
                "DELETE FROM oturum WHERE tur='dukkan' AND sahip_id=?",
                (satir["id"],)).rowcount

    def dukkan_durum_ayarla(self, dukkan_id, durum):
        self._yap("UPDATE dukkan SET durum=? WHERE id=? AND varsayilan=0",
                  (durum, dukkan_id))
        return self.dukkan_getir(dukkan_id)

    def dukkan_guncelle(self, dukkan_id, acik=None, duyuru=None,
                        hizmetler=None):
        with self.kilit:
            d = self.dukkan_getir(dukkan_id)
            if not d:
                return None
            yeni_hizmet = dict(d["hizmetler"])
            yeni_hizmet.update(hizmetler or {})
            self._yap("UPDATE dukkan SET acik=?, duyuru=?, hizmetler=? "
                      "WHERE id=?",
                      (int(d["acik"] if acik is None else acik),
                       d["duyuru"] if duyuru is None else duyuru,
                       json.dumps(yeni_hizmet), dukkan_id))
            return self.dukkan_getir(dukkan_id)

    def fiyat_kaydet(self, dukkan_id, fiyatlar):
        self._yap("UPDATE dukkan SET fiyatlar=?, fiyat_zamani=? WHERE id=?",
                  (json.dumps(fiyatlar), self._zaman(), dukkan_id))
        return self.dukkan_getir(dukkan_id)

    def anahtar_yenile(self, dukkan_id, cihaz="Panel"):
        """Yeni cihaz anahtarı üretir; düz hâli YALNIZ bir kez döner.

        Her cihaz (program kurulumu) ayrı anahtar alır; veritabanında
        yalnız özet durur.
        """
        anahtar = secrets.token_urlsafe(32)
        self._yap("INSERT INTO program_anahtar (dukkan_id, ozet, cihaz, "
                  "olusturma) VALUES (?,?,?,?)",
                  (dukkan_id, anahtar_ozeti(anahtar), cihaz[:60],
                   self._zaman()))
        return anahtar

    def anahtar_sil(self, anahtar):
        imlec = self._yap("DELETE FROM program_anahtar WHERE ozet=?",
                          (anahtar_ozeti(anahtar),))
        return imlec.rowcount > 0

    def cihaz_sil(self, dukkan_id, cihaz_id):
        imlec = self._yap("DELETE FROM program_anahtar WHERE id=? AND "
                          "dukkan_id=?", (cihaz_id, dukkan_id))
        return imlec.rowcount > 0

    def cihazlar(self, dukkan_id):
        return self._hepsi("SELECT id, cihaz, olusturma, son_kullanim, "
                           "is_alir FROM program_anahtar WHERE dukkan_id=? "
                           "ORDER BY id", (dukkan_id,))

    def alici_mi(self, dukkan_id, ozet):
        """Bu cihaz anahtarı dükkânın "iş alan bilgisayarı" mı?

        Bir dükkânda siteden gelen işi tek bilgisayar alır; yoksa aynı iş
        iki bilgisayara düşüp iki kez basılabilir. Dükkânda iş alan
        bilgisayar yoksa (ilk bağlanan cihaz ya da iş alanın bağlantısı
        kesilmiş) soran cihaz iş alan olur. Eski tek anahtar (ozet None)
        her zaman iş alır.
        """
        if ozet is None:
            return True
        with self.kilit:
            satir = self._bir("SELECT ozet FROM program_anahtar WHERE "
                              "dukkan_id=? AND is_alir=1", (dukkan_id,))
            if satir is None:
                imlec = self._yap("UPDATE program_anahtar SET is_alir=1 "
                                  "WHERE ozet=? AND dukkan_id=?",
                                  (ozet, dukkan_id))
                return imlec.rowcount > 0
            return satir["ozet"] == ozet

    def alici_cihaz(self, dukkan_id):
        """İş alan bilgisayarın adı; yoksa None."""
        satir = self._bir("SELECT cihaz FROM program_anahtar WHERE "
                          "dukkan_id=? AND is_alir=1", (dukkan_id,))
        return satir["cihaz"] if satir else None

    def alici_yap(self, dukkan_id, cihaz_id):
        """Panelden seçilen cihazı dükkânın tek iş alan bilgisayarı yapar."""
        with self.kilit:
            if not self._bir("SELECT 1 FROM program_anahtar WHERE id=? AND "
                             "dukkan_id=?", (cihaz_id, dukkan_id)):
                return False
            self._yap("UPDATE program_anahtar SET is_alir = CASE WHEN id=? "
                      "THEN 1 ELSE 0 END WHERE dukkan_id=?",
                      (cihaz_id, dukkan_id))
            return True

    def dukkan_listele(self):
        bugun = self.bugun()
        satirlar = self._hepsi(
            "SELECT d.*, COALESCE(g.sayi,0) AS bugun_is, "
            "(SELECT COUNT(*) FROM isler i WHERE i.dukkan_id=d.id) "
            "AS bekleyen_is FROM dukkan d LEFT JOIN gunluk g "
            "ON g.dukkan_id=d.id AND g.tarih=? ORDER BY "
            "CASE d.durum WHEN 'bekliyor' THEN 0 ELSE 1 END, d.id", (bugun,))
        sonuc = []
        for s in satirlar:
            bugun_is, bekleyen = s.pop("bugun_is"), s.pop("bekleyen_is")
            d = self._dukkan_sozluk(s)
            d["anahtar_var"] = bool(self._bir(
                "SELECT 1 FROM program_anahtar WHERE dukkan_id=?", (d["id"],)))
            d["bugun_is"], d["bekleyen_is"] = bugun_is, bekleyen
            sonuc.append(d)
        return sonuc

    def bugun_is_sayisi(self, dukkan_id):
        s = self._bir("SELECT sayi FROM gunluk WHERE dukkan_id=? AND tarih=?",
                      (dukkan_id, self.bugun()))
        return s["sayi"] if s else 0

    # -- yönetici ve oturumlar --------------------------------------------

    def yonetici_ekle(self, eposta, sifre):
        ozet = sifre_ozetle(sifre)
        with self.kilit:
            if self._bir("SELECT 1 FROM dukkan WHERE eposta=?", (eposta,)):
                raise IstekHatasi("Bu e-posta bir dükkan hesabında kayıtlı.")
            self._yap("INSERT INTO yonetici (eposta, sifre_ozet) VALUES (?,?)"
                      " ON CONFLICT(eposta) DO UPDATE SET "
                      "sifre_ozet=excluded.sifre_ozet", (eposta, ozet))

    def yonetici_giris_bilgisi(self, eposta):
        return self._bir("SELECT id, sifre_ozet, totp_gizli, totp_son_adim "
                         "FROM yonetici WHERE eposta=?", (eposta,))

    def yonetici_totp_ayarla(self, eposta, gizli, son_adim=None):
        """İki adımlı doğrulamayı açar (gizli anahtar) ya da kapatır (None).
        son_adim: açarken onaylanan kodun adımı (o kod girişte geçmez)."""
        imlec = self._yap("UPDATE yonetici SET totp_gizli=?, totp_son_adim=? "
                          "WHERE eposta=?", (gizli, son_adim, eposta))
        if not imlec.rowcount:
            raise IstekHatasi("Bu e-posta ile yönetici yok.", 404)

    def totp_adimi(self):
        return int(self.simdi().timestamp()) // TOTP_ADIM_SANIYE

    def yonetici_totp_dogrula(self, yonetici_id, kod):
        """Girişteki kodu denetler. Kabul edilen adım kaydedilir; aynı kod
        (ve daha eski kodlar) bir daha geçmez."""
        with self.kilit:
            satir = self._bir("SELECT totp_gizli, totp_son_adim FROM yonetici"
                              " WHERE id=?", (yonetici_id,))
            if not satir or not satir["totp_gizli"]:
                return False
            adim = totp_adimi_bul(satir["totp_gizli"], kod, self.totp_adimi(),
                                  satir["totp_son_adim"])
            if adim is None:
                return False
            self._yap("UPDATE yonetici SET totp_son_adim=? WHERE id=?",
                      (adim, yonetici_id))
            return True

    def oturum_ac(self, tur, sahip_id):
        jeton, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        bitis = (self.simdi() + timedelta(
            hours=self.ayarlar["oturum_saati"])).isoformat(timespec="seconds")
        self._yap("INSERT INTO oturum VALUES (?,?,?,?,?)",
                  (anahtar_ozeti(jeton), tur, sahip_id, csrf, bitis))
        return jeton, csrf

    def oturum_bul(self, jeton):
        if not jeton:
            return None
        s = self._bir("SELECT * FROM oturum WHERE ozet=?",
                      (anahtar_ozeti(jeton),))
        if not s or s["bitis"] < self._zaman():
            return None
        return s

    def oturum_kapat(self, jeton):
        if jeton:
            self._yap("DELETE FROM oturum WHERE ozet=?",
                      (anahtar_ozeti(jeton),))


# ---------------------------------------------------------------------------
# IP HIZ SINIRI
# ---------------------------------------------------------------------------

class HizSiniri:
    """IP başına saatlik istek sayısı (bellekte, kişisel veri kaydedilmez)."""

    def __init__(self, limit, pencere_saniye=3600):
        self.limit = limit
        self.pencere = pencere_saniye
        self.kayitlar = defaultdict(deque)
        self.kilit = threading.Lock()

    def izin_var(self, ip, simdi=None):
        simdi = time.monotonic() if simdi is None else simdi
        with self.kilit:
            kuyruk = self.kayitlar[ip]
            while kuyruk and simdi - kuyruk[0] > self.pencere:
                kuyruk.popleft()
            if len(kuyruk) >= self.limit:
                return False
            kuyruk.append(simdi)
            return True


# ---------------------------------------------------------------------------
# YÜKLEME İŞLEME
# ---------------------------------------------------------------------------

class AkisOkuyucu:
    """Sınırlı HTTP gövdesini küçük tamponla, parça parça okur.

    Gövde bütünüyle belleğe ALINMAZ: yalnızca 64 KB'lık tampon tutulur,
    dosya parçaları okunurken doğrudan geçici dosyaya yazılır. Bu, büyük
    yüklemelerde belleğin şişmesini önler.
    """

    def __init__(self, dosya, uzunluk, parca=65536):
        self.dosya = dosya
        self.kalan = uzunluk
        self.parca = parca
        self.tampon = b""

    def doldur(self):
        if self.kalan <= 0:
            return False
        parca = self.dosya.read(min(self.parca, self.kalan))
        if not parca:
            raise IstekHatasi("Gönderim yarıda kesildi; tekrar deneyin.")
        self.kalan -= len(parca)
        self.tampon += parca
        return True

    def satir_oku(self, en_fazla=64 * 1024):
        while b"\r\n" not in self.tampon:
            if len(self.tampon) > en_fazla:
                raise IstekHatasi("Gönderilen veri okunamadı.")
            if not self.doldur():
                raise IstekHatasi("Gönderim yarıda kesildi; tekrar deneyin.")
        satir, _, self.tampon = self.tampon.partition(b"\r\n")
        return satir

    def veriyi_yaz(self, hedef, ayirici, en_fazla):
        """Ayırıcıya kadar olan baytları hedefe yazar; ayırıcıyı tüketir."""
        yazilan = 0
        # Ayırıcının bir kısmı tamponun sonunda başlamış olabilir; o kadarı
        # bir sonraki tur için tutulur.
        tut = len(ayirici) - 1
        while True:
            konum = self.tampon.find(ayirici)
            if konum >= 0:
                hedef.write(self.tampon[:konum])
                yazilan += konum
                self.tampon = self.tampon[konum + len(ayirici):]
                if yazilan > en_fazla:
                    raise IstekHatasi("Tek dosya sınırından büyük dosya.", 413)
                return yazilan
            guvenli = len(self.tampon) - tut
            if guvenli > 0:
                hedef.write(self.tampon[:guvenli])
                yazilan += guvenli
                if yazilan > en_fazla:
                    raise IstekHatasi("Tek dosya sınırından büyük dosya.", 413)
                self.tampon = self.tampon[guvenli:]
            if not self.doldur():
                raise IstekHatasi("Gönderim yarıda kesildi; tekrar deneyin.")

    def iki_bayt(self):
        while len(self.tampon) < 2:
            if not self.doldur():
                raise IstekHatasi("Gönderim yarıda kesildi; tekrar deneyin.")
        iki, self.tampon = self.tampon[:2], self.tampon[2:]
        return iki


def _sinir_bul(content_type):
    """Content-Type başlığından multipart sınırını (boundary) çıkarır."""
    if "multipart/form-data" not in (content_type or "").lower():
        raise IstekHatasi("Dosya gönderimi multipart/form-data olmalı.")
    eslesme = re.search(r'boundary="?([^";]+)"?', content_type)
    if not eslesme:
        raise IstekHatasi("Gönderilen veri okunamadı.")
    return eslesme.group(1).encode("utf-8")


def _disposition_param(disposition, ad):
    """Content-Disposition içinden name / filename değerini çıkarır."""
    eslesme = re.search(ad + r'\s*=\s*(?:"([^"]*)"|([^;]+))', disposition)
    if not eslesme:
        return None
    deger = (eslesme.group(1) if eslesme.group(1) is not None
             else eslesme.group(2).strip())
    try:
        # Tarayıcı dosya adını UTF-8 gönderir; latin-1 okuma geri çevrilir.
        return deger.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return deger


def multipart_akitar(dosya, uzunluk, content_type, gecici_klasor, dosya_limiti):
    """multipart/form-data gövdesini okuyup diske AKITAR.

    Dönüş: (alanlar, dosyalar). `dosyalar` üçlülerden oluşur:
    (dosya_adı, geçici_yol, boyut). Metin alanları en çok 64 KB tutulur.
    """
    sinir = _sinir_bul(content_type)
    okuyucu = AkisOkuyucu(dosya, uzunluk)
    baslangic = b"--" + sinir
    satir = okuyucu.satir_oku()
    for _ in range(32):  # ilk sınırdan önce açıklama satırı olabilir
        if satir == baslangic:
            break
        satir = okuyucu.satir_oku()
    if satir != baslangic:
        raise IstekHatasi("Gönderilen veri okunamadı.")

    alanlar, dosyalar = {}, []
    while True:
        basliklar = {}
        while True:
            satir = okuyucu.satir_oku()
            if not satir:
                break
            ad, _, deger = satir.partition(b":")
            basliklar[ad.strip().lower()] = deger.strip()
        disposition = basliklar.get(b"content-disposition", b"").decode(
            "latin-1")
        parca_adi = _disposition_param(disposition, "name")
        dosya_adi = _disposition_param(disposition, "filename")
        if dosya_adi is not None:
            hedef = Path(gecici_klasor) / ("parca_" + uuid.uuid4().hex)
            with open(hedef, "wb") as cikis:
                boyut = okuyucu.veriyi_yaz(cikis, b"\r\n--" + sinir,
                                           dosya_limiti)
            dosyalar.append((dosya_adi, hedef, boyut))
        elif parca_adi:
            tampon = io.BytesIO()
            okuyucu.veriyi_yaz(tampon, b"\r\n--" + sinir, 64 * 1024)
            alanlar[parca_adi] = tampon.getvalue().decode("utf-8", "replace")
        if okuyucu.iki_bayt() == b"--":
            break
    return alanlar, dosyalar


def ayar_dogrula(ham):
    """Müşterinin seçtiği ayarları denetler ve sadeleştirir."""
    if not isinstance(ham, dict):
        ham = {}
    renk = ham.get("renk")
    baski = ham.get("baski")
    kagit = ham.get("kagit")
    kopya = ham.get("kopya", 1)
    ayar = {
        "renk": renk if renk in ("sb", "renkli") else "sb",
        "baski": baski if baski in ("tek", "cift") else "tek",
        "kagit": kagit if kagit in ("A4", "A3") else "A4",
        "kopya": 1,
    }
    try:
        kopya = int(kopya)
    except (TypeError, ValueError):
        kopya = 1
    ayar["kopya"] = min(max(kopya, 1), 999)
    return ayar


class _ZipSiniri(Exception):
    """ZIP içindeki tek dosya sınırı aşıldı (iç yardımcı sinyal)."""


def zip_iceriklerini_ayir(zip_yolu, ayarlar, gecici_klasor):
    """ZIP'i doğrudan DİSKE açar; yazdırılabilir dosyaları listeler.

    Dönüş: ([(ad, geçici_yol, boyut)], atlanan). Parçalar belleğe alınmaz;
    sınırlar: içerik sayısı, tek dosya boyutu, toplam açılmış boyut,
    şifreli girdi yok, yol kaçışı yok. İç içe ZIP açılmaz (yalnız bir kat).
    """
    sonuc, atlanan = [], []
    toplam = 0
    tek_sinir = ayarlar["dosya_limiti_mb"] * 1024 * 1024
    toplam_sinir = ayarlar["zip_acilmis_limiti_mb"] * 1024 * 1024
    try:
        with zipfile.ZipFile(zip_yolu) as z:
            for bilgi in z.infolist():
                if bilgi.is_dir():
                    continue
                if bilgi.flag_bits & 0x1:
                    atlanan.append(f"{bilgi.filename}: şifreli")
                    continue
                ad = _zip_guvenli_ad(bilgi.filename)
                if ad is None:
                    atlanan.append(f"{bilgi.filename}: güvensiz yol")
                    continue
                uzanti = Path(ad).suffix.lower()
                if uzanti == ".zip":
                    atlanan.append(f"{ad}: iç içe ZIP açılmaz")
                    continue
                if uzanti not in UZANTILAR:
                    atlanan.append(f"{ad}: desteklenmeyen tür")
                    continue
                if len(sonuc) >= ayarlar["zip_icerik_limiti"]:
                    raise IstekHatasi(
                        "ZIP içinde çok fazla dosya var "
                        f"(en çok {ayarlar['zip_icerik_limiti']}).", 413)
                hedef = Path(gecici_klasor) / ("zip_" + uuid.uuid4().hex)
                yazilan = 0
                try:
                    with z.open(bilgi) as kaynak, open(hedef, "wb") as cikis:
                        while True:
                            parca = kaynak.read(65536)
                            if not parca:
                                break
                            yazilan += len(parca)
                            if yazilan > tek_sinir:
                                raise _ZipSiniri
                            cikis.write(parca)
                except _ZipSiniri:
                    hedef.unlink(missing_ok=True)
                    atlanan.append(f"{ad}: tek dosya sınırından büyük")
                    continue
                except Exception:
                    hedef.unlink(missing_ok=True)
                    atlanan.append(f"{ad}: okunamadı")
                    continue
                toplam += yazilan
                if toplam > toplam_sinir:
                    hedef.unlink(missing_ok=True)
                    raise IstekHatasi(
                        "ZIP açıldığında çok büyüyor; daha küçük ZIP "
                        "gönderin.", 413)
                tur, hata = icerik_dogrula_dosya(uzanti, hedef)
                if hata:
                    hedef.unlink(missing_ok=True)
                    atlanan.append(f"{ad}: {hata}")
                    continue
                sonuc.append((ad, hedef, yazilan))
    except zipfile.BadZipFile:
        raise IstekHatasi("ZIP dosyası bozuk.")
    return sonuc, atlanan


HIZMET_ADI = {
    "sb": "siyah-beyaz baskı", "renkli": "renkli baskı",
    "tek": "tek yüz baskı", "cift": "çift yüz baskı",
    "A4": "A4 kâğıt", "A3": "A3 kâğıt", "foto": "fotoğraf baskısı",
}


def hizmet_denetle(dukkan, ayar):
    """Dükkanda kapalı bir hizmet seçildiyse hata verir."""
    hizmetler = dukkan["hizmetler"]
    for secim in (ayar["renk"], ayar["baski"], ayar["kagit"]):
        if not hizmetler.get(secim, True):
            raise IstekHatasi(f"Bu dükkanda şu an {HIZMET_ADI[secim]} "
                              "yapılmıyor. Başka bir seçenek seçin.", 409)


def yuklemeyi_isle(depo, alanlar, dosyalar, ayarlar, gecici_klasor,
                   dukkan=None):
    """Doğrular, gerekiyorsa ZIP'i açar ve işleri dükkana kaydeder.

    `dosyalar`: (görünen ad, geçici_yol, boyut) üçlüleri. Dosyalar zaten
    diskte olduğu için hiçbiri bütünüyle belleğe alınmaz.
    """
    dukkan = dukkan or depo.varsayilan_dukkan()
    if not dosyalar:
        raise IstekHatasi("Hiç dosya gelmedi. 'Dosya Seç' ile dosya seçin.")

    ham_ayarlar = (alanlar.get("ayarlar") or "").strip()
    try:
        ayar_verisi = json.loads(ham_ayarlar) if ham_ayarlar else {}
    except Exception:
        ayar_verisi = {}

    def ham_indeks(i):
        if isinstance(ayar_verisi, list):
            return ayar_verisi[i] if i < len(ayar_verisi) else {}
        return ayar_verisi

    def ayar_indeks(i):
        """i. dosyanın ayarı; ZIP içindekiler ZIP'in ayarını alır."""
        return ayar_dogrula(ham_indeks(i))

    # Yüklenen parça sayısı (ZIP dosyasının kendisi bir parça).
    if len(dosyalar) > ayarlar["istek_basina_dosya_limiti"]:
        raise IstekHatasi(
            f"Bir gönderimde en çok "
            f"{ayarlar['istek_basina_dosya_limiti']} dosya olabilir; "
            f"{len(dosyalar)} dosya geldi.", 413)

    limit_bayt = ayarlar["dosya_limiti_mb"] * 1024 * 1024
    hazir = []       # (görünen ad, geçici yol, boyut, kaynak, ayar, ham)
    hatalar = []
    for i, (ad, yol, boyut) in enumerate(dosyalar):
        uzanti = Path(ad).suffix.lower()
        if uzanti == ".zip":
            continue  # aşağıdaki ZIP bölümünde işlenir
        if boyut > limit_bayt:
            hatalar.append(f"{dosya_adi_temizle(ad)}: "
                           f"{ayarlar['dosya_limiti_mb']} MB sınırından büyük")
            continue
        tur, hata = icerik_dogrula_dosya(uzanti, yol)
        if hata:
            hatalar.append(f"{dosya_adi_temizle(ad)}: {hata}")
            continue
        hazir.append((ad, yol, boyut, "yukleme", ayar_indeks(i),
                      ham_indeks(i)))

    zip_atlanan = []
    for i, (ad, yol, boyut) in enumerate(dosyalar):
        if Path(ad).suffix.lower() != ".zip":
            continue
        if boyut > limit_bayt:
            hatalar.append(f"{dosya_adi_temizle(ad)}: "
                           f"{ayarlar['dosya_limiti_mb']} MB sınırından büyük")
            continue
        try:
            with open(yol, "rb") as dosya:
                imza = dosya.read(4)
        except OSError:
            imza = b""
        if not imza.startswith(b"PK\x03\x04"):
            hatalar.append(f"{dosya_adi_temizle(ad)}: ZIP dosyası bozuk")
            continue
        icerikler, atlanan = zip_iceriklerini_ayir(
            yol, ayarlar, gecici_klasor)
        zip_atlanan.extend(atlanan)
        for ic_ad, ic_yol, ic_boyut in icerikler:
            # ZIP içindeki sayfaları tarayıcı göremez: sayfa bilgisi yok.
            hazir.append((ic_ad, ic_yol, ic_boyut,
                          f"zip:{dosya_adi_temizle(ad)}", ayar_indeks(i), {}))
        if not icerikler:
            hatalar.append(f"{dosya_adi_temizle(ad)}: ZIP içinde "
                           "yazdırılabilir dosya yok")

    if hatalar:
        raise IstekHatasi("Gönderilemeyen dosya var: " + " | ".join(hatalar))

    # Yazdırılabilir dosya sayısı (ZIP içindekiler dahil).
    if len(hazir) > ayarlar["zip_icerik_limiti"]:
        raise IstekHatasi(
            f"Bir gönderimde en çok {ayarlar['zip_icerik_limiti']} "
            f"yazdırılabilir dosya olabilir (ZIP içindekiler dahil); "
            f"{len(hazir)} dosya çıktı. ZIP'i bölüp gönderin.", 413)
    if not hazir:
        raise IstekHatasi("Gönderilecek yazdırılabilir dosya bulunamadı.")

    for h in hazir:
        hizmet_denetle(dukkan, h[4])

    # Depolama sınırları: toplam ve dükkan başına.
    yeni_toplam = sum(h[2] for h in hazir)
    depo_limiti = int(ayarlar.get("toplam_depolama_limiti_mb") or 0)
    if depo_limiti and (depo.toplam_boyut() + yeni_toplam
                        > depo_limiti * 1024 * 1024):
        raise IstekHatasi(
            "Sunucu deposu şu an dolu; dosyanızı görevliye verin.", 507)
    dukkan_limiti = int(ayarlar.get("dukkan_depolama_limiti_mb") or 0)
    if dukkan_limiti and (depo.toplam_boyut(dukkan["id"]) + yeni_toplam
                          > dukkan_limiti * 1024 * 1024):
        raise IstekHatasi(
            "Dükkanın deposu şu an dolu; dosyanızı görevliye verin.", 507)

    sira = depo.yeni_sira(dukkan["id"])
    isler = []
    for ad, yol, _boyut, kaynak, ayar, ham in hazir:
        sayfa, renkli = sayfa_bilgisi_dogrula(ham, Path(ad).suffix.lower())
        bilgi = {
            "sayfa": sayfa,
            "renkli_sayfalar": renkli,
            "tahmini_fiyat": fiyat_hesapla(
                dukkan["fiyatlar"], sayfa, renkli, ayar["renk"],
                ayar["baski"], ayar["kopya"], ayar["kagit"]),
        }
        isler.append(depo.is_ekle_dosya(sira, ad, yol, ayar, kaynak,
                                        dukkan["id"], bilgi))
    depo.gunluk_artir(dukkan["id"], len(isler))
    return sira, isler, zip_atlanan


def program_is_ozeti(kayit):
    """Dükkan programına giden iş kaydı (eski alanlar + yeni sözleşme)."""
    ayar = kayit["ayar"]
    return {
        "id": kayit["id"],
        "sira": kayit["sira"],
        "tarih": kayit["tarih"],
        "olusturma": kayit["olusturma"],
        "ad": kayit["dosya"],
        "dosya": kayit["dosya"],
        "boyut": kayit["boyut"],
        "kopya": ayar["kopya"],
        "baski": ayar["baski"],
        "renk_modu": ayar["renk"],
        "kagit": ayar["kagit"],
        "sayfa_tahmini": kayit["sayfa_tahmini"],
        "renkli_sayfalar": kayit["renkli_sayfalar"],
        "tahmini_fiyat": kayit["tahmini_fiyat"],
        "ayar": ayar,
        "kaynak": kayit["kaynak"],
        "durum": kayit["durum"],
        **({"durum_zamani": kayit["durum_zamani"]}
           if "durum_zamani" in kayit else {}),
    }


def dukkan_acik_bilgi(dukkan):
    """Müşteri sayfasının gördüğü dükkan bilgisi (gizli alan yok)."""
    return {
        "ad": dukkan["ad"],
        "acik": dukkan["acik"],
        "duyuru": dukkan["duyuru"],
        "hizmetler": dukkan["hizmetler"],
        "fiyatlar": dukkan["fiyatlar"],
    }


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class GirisSiniri:
    """Başarısız giriş denemelerini anahtar başına (IP, e-posta) sayar."""

    def __init__(self, limit, pencere_saniye=900):
        self.limit = limit
        self.pencere = pencere_saniye
        self.kayitlar = defaultdict(deque)
        self.kilit = threading.Lock()

    def _temizle(self, kuyruk, simdi):
        while kuyruk and simdi - kuyruk[0] > self.pencere:
            kuyruk.popleft()

    def engelli(self, *anahtarlar):
        simdi = time.monotonic()
        with self.kilit:
            for a in anahtarlar:
                kuyruk = self.kayitlar[a]
                self._temizle(kuyruk, simdi)
                if len(kuyruk) >= self.limit:
                    return True
            return False

    def basarisiz(self, *anahtarlar):
        simdi = time.monotonic()
        with self.kilit:
            for a in anahtarlar:
                self.kayitlar[a].append(simdi)


class UygulamaSunucusu(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, adres, port, depo, ayarlar):
        super().__init__((adres, port), IstekIsleyici)
        self.depo = depo
        self.ayarlar = ayarlar
        self.hiz = HizSiniri(ayarlar["saatlik_ip_limiti"])
        self.dukkan_hiz = HizSiniri(ayarlar["dukkan_saatlik_yukleme_limiti"])
        self.giris = GirisSiniri(ayarlar["giris_deneme_limiti"])
        self.kayit_hiz = HizSiniri(ayarlar["kayit_saatlik_limiti"])
        self.site = KOK / "site"
        self._temizlik_dur = True
        threading.Thread(target=self._temizlik_dongusu, daemon=True).start()

    def _temizlik_dongusu(self):
        aralik = max(60, int(self.ayarlar["temizlik_araligi_dakika"] * 60))
        while self._temizlik_dur:
            try:
                self.depo.eskileri_sil()
            except Exception:
                pass
            time.sleep(aralik)


HTML = "text/html; charset=utf-8"
JS = "application/javascript; charset=utf-8"
STATIK = {
    "/index.html": ("index.html", HTML),
    "/kayit": ("kayit.html", HTML),
    "/giris": ("giris.html", HTML),
    "/panel": ("panel.html", HTML),
    "/yonetim": ("yonetim.html", HTML),
    "/program": ("program.html", HTML),
    "/program.js": ("program.js", JS),
    "/stil.css": ("stil.css", "text/css; charset=utf-8"),
    "/vitrin.css": ("vitrin.css", "text/css; charset=utf-8"),
    "/vitrin.js": ("vitrin.js", JS),
    "/uygulama.js": ("uygulama.js", JS),
    "/fiyat.js": ("fiyat.js", JS),
    "/ortak.js": ("ortak.js", JS),
    "/hesap.js": ("hesap.js", JS),
    "/tanitim.js": ("tanitim.js", JS),
    "/panel.js": ("panel.js", JS),
    "/yonetim.js": ("yonetim.js", JS),
    "/diller.js": ("diller.js", JS),
    "/simge.svg": ("simge.svg", "image/svg+xml"),
}
VENDOR_TURLERI = {".mjs": JS, ".js": JS, ".wasm": "application/wasm",
                  ".bcmap": "application/octet-stream",
                  ".pfb": "application/octet-stream",
                  ".ttf": "font/ttf"}
GUVENLIK_BASLIKLARI = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
        "worker-src 'self' blob:; img-src 'self' data: blob:; "
        "style-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"),
}
DURUM_MESAJI = {
    "bekliyor": "Dükkan hesabı onay bekliyor.",
    "reddedildi": "Dükkan kaydı reddedildi.",
    "askida": "Dükkan askıya alındı.",
}
IS_ID = re.compile(r"[0-9a-f]{32}")
EPOSTA = re.compile(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}")
TELEFON = re.compile(r"[0-9+()\- ]{5,30}")


class IstekIsleyici(BaseHTTPRequestHandler):
    server_version = "FotokopiSunucu/4"

    def log_message(self, *_args):
        # Kişisel veri/istek gürültüsü kaydı tutmuyoruz.
        pass

    # -- yanıt yardımcıları ------------------------------------------------

    def _basliklar(self, ek=None):
        for ad, deger in GUVENLIK_BASLIKLARI.items():
            self.send_header(ad, deger)
        for ad, deger in (ek or {}).items():
            self.send_header(ad, deger)

    def _json(self, veri, kod=200, ek=None):
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self._basliklar(ek)
        self.end_headers()
        self.wfile.write(govde)

    def _hata(self, mesaj, kod=400):
        self._json({"basarili": False, "hata": mesaj}, kod)

    def _icerik(self, icerik, tur, kod=200, onbellek="no-cache"):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(icerik)))
        self.send_header("Cache-Control", onbellek)
        self._basliklar()
        self.end_headers()
        self.wfile.write(icerik)

    def _sayfa(self, dosya_adi, kod=200):
        try:
            icerik = (self.server.site / dosya_adi).read_bytes()
        except OSError:
            self._hata("Sayfa dosyası eksik.", 500)
            return
        self._icerik(icerik, HTML, kod)

    def _govdeyi_bosalt(self, uzunluk):
        """Gönderilen gövdeyi okuyup atar (istemci yanıtı görebilsin)."""
        kalan = uzunluk
        while kalan > 0:
            parca = self.rfile.read(min(65536, kalan))
            if not parca:
                break
            kalan -= len(parca)

    def _uzunluk(self):
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return 0

    def _json_govde(self, en_fazla=16384, json_zorunlu=True):
        """Küçük JSON gövdesini okur. Hata: IstekHatasi."""
        if json_zorunlu and "application/json" not in (
                self.headers.get("Content-Type") or "").lower():
            raise IstekHatasi("İstek JSON olmalı.", 415)
        uzunluk = self._uzunluk()
        if uzunluk <= 0 or uzunluk > en_fazla:
            self.close_connection = True
            raise IstekHatasi("İstek verisi geçersiz.")
        try:
            veri = json.loads(self.rfile.read(uzunluk).decode("utf-8"))
        except Exception:
            raise IstekHatasi("İstek verisi geçersiz.")
        if not isinstance(veri, dict):
            raise IstekHatasi("İstek verisi geçersiz.")
        return veri

    def _istemci_ip(self):
        """Gerçek müşteri adresi (Caddy arkasında X-Forwarded-For'un SON
        değeri; yalnız yerel bağlantılarda güvenilir)."""
        ip = self.client_address[0]
        if ip not in ("127.0.0.1", "::1"):
            return ip
        xff = self.headers.get("X-Forwarded-For", "")
        if xff:
            aday = xff.split(",")[-1].strip()
            if aday:
                return aday
        return ip

    def _sayfa_url(self):
        url = str(self.server.ayarlar.get("sayfa_url") or "").rstrip("/")
        if url:
            return url
        host = re.sub(r"[^A-Za-z0-9.:\-\[\]]", "",
                      self.headers.get("Host", "localhost"))
        return "https://" + host

    # -- kimlik: dükkan programı ------------------------------------------

    def _program_dukkani(self):
        """X-Anahtar başlığından dükkanı bulur; yoksa 401 yanıtı verir.

        Anahtar yalnız başlıkta taşınır; adrese yazılmaz. Eski tek anahtar
        (ayarlar.json gizli_anahtar) geçiş süresince varsayılan dükkandır.
        """
        gelen = self.headers.get("X-Anahtar", "")
        ayarlar = self.server.ayarlar
        eski = str(ayarlar.get("gizli_anahtar") or "")
        dukkan = None
        if gelen and ayarlar.get("eski_anahtar_gecerli") and eski and \
                secrets.compare_digest(gelen.encode("utf-8"),
                                       eski.encode("utf-8")):
            dukkan = self.server.depo.varsayilan_dukkan()
            if dukkan:
                dukkan["_ozet"] = None       # eski anahtar: hep iş alır
        elif gelen:
            dukkan = self.server.depo.dukkan_anahtarla(gelen)
            if dukkan:
                dukkan["_ozet"] = anahtar_ozeti(gelen)
        if not dukkan:
            self._hata("Anahtar geçersiz.", 401)
            return None
        if dukkan["durum"] != "onayli":
            self._json({"basarili": False, "durum": dukkan["durum"],
                        "hata": DURUM_MESAJI.get(dukkan["durum"],
                                                 "Dükkan etkin değil.")}, 403)
            return None
        return dukkan

    def _alici_mi(self, dukkan):
        return self.server.depo.alici_mi(dukkan["id"], dukkan.get("_ozet"))

    def _alici_bilgisi(self, dukkan):
        alici = self._alici_mi(dukkan)
        return {"is_alici": alici,
                "alici_cihaz": self.server.depo.alici_cihaz(dukkan["id"])}

    def _alici_degil(self, dukkan, ne):
        """İş alan olmayan bilgisayara 409 ve nedeni."""
        ad = self.server.depo.alici_cihaz(dukkan["id"]) or "başka bir bilgisayar"
        self._json({"basarili": False, "is_alici": False, "alici_cihaz": ad,
                    "hata": f"Bu bilgisayar siteden iş almıyor; {ne} yalnız "
                            f"iş alan bilgisayardan ({ad}) yapılır. Dükkân "
                            f"panelinden değiştirilebilir."}, 409)

    # -- kimlik: oturum (panel, yönetim) ------------------------------------

    def _cerez_jetonu(self):
        cerez = SimpleCookie()
        try:
            cerez.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        parca = cerez.get(OTURUM_CEREZI)
        return parca.value if parca else None

    def _oturum(self, tur, degistirir=False):
        """Oturumu denetler; değiştiren isteklerde CSRF jetonu da ister."""
        oturum = self.server.depo.oturum_bul(self._cerez_jetonu())
        if not oturum or oturum["tur"] != tur:
            self._hata("Oturum yok ya da süresi doldu. Yeniden giriş yapın.",
                       401)
            return None
        if degistirir:
            gelen = self.headers.get("X-CSRF", "")
            if not gelen or not secrets.compare_digest(
                    gelen.encode("utf-8"), oturum["csrf"].encode("utf-8")):
                self._hata("Güvenlik jetonu geçersiz; sayfayı yenileyin.",
                           403)
                return None
        return oturum

    def _cerez_baslik(self, jeton, sure_saniye):
        return {"Set-Cookie": (
            f"{OTURUM_CEREZI}={jeton}; Path=/; Max-Age={sure_saniye}; "
            "HttpOnly; Secure; SameSite=Lax")}

    # -- yönlendirme ---------------------------------------------------------

    def do_GET(self):
        parcalar = urlsplit(self.path)
        yol = parcalar.path
        try:
            self._get(yol, parcalar.query)
        except IstekHatasi as e:
            self._hata(e.mesaj, e.kod)

    def do_POST(self):
        yol = urlsplit(self.path).path
        try:
            self._post(yol)
        except IstekHatasi as e:
            self._hata(e.mesaj, e.kod)

    def do_PUT(self):
        yol = urlsplit(self.path).path
        try:
            self._put(yol)
        except IstekHatasi as e:
            self._hata(e.mesaj, e.kod)

    def do_DELETE(self):
        """DELETE /api/is/<id> — işi ve dosyasını sunucudan siler."""
        yol = urlsplit(self.path).path
        if not yol.startswith("/api/is/"):
            self._hata("Bulunamadı.", 404)
            return
        dukkan = self._program_dukkani()
        if not dukkan:
            return
        is_id = yol[len("/api/is/"):]
        if not IS_ID.fullmatch(is_id) or \
                self.server.depo.is_sil(is_id, dukkan["id"]) is None:
            self._hata("İş bulunamadı.", 404)
            return
        self._json({"basarili": True})

    # -- GET -----------------------------------------------------------------

    def _get(self, yol, sorgu):
        depo = self.server.depo
        if yol == "/api/saglik":
            self._json({"durum": "tamam"})
            return
        if yol == "/api/isler":
            dukkan = self._program_dukkani()
            if not dukkan:
                return
            durum = None
            for parca in sorgu.split("&"):
                ad, _, deger = parca.partition("=")
                if ad == "durum" and deger:
                    durum = deger
            rol = self._alici_bilgisi(dukkan)
            if not rol["is_alici"]:
                # Öteki bilgisayar işi görmez: aynı iş iki yere düşmesin
                self._json({"basarili": True, "isler": [], **rol})
                return
            isler = depo.isleri_listele(durum, dukkan["id"])
            self._json({"basarili": True,
                        "isler": [program_is_ozeti(k) for k in isler],
                        **rol})
            return
        if yol.startswith("/api/dosya/"):
            self._dosya_gonder(yol[len("/api/dosya/"):])
            return
        eslesme = re.fullmatch(r"/api/is/([^/]+)/dosya", yol)
        if eslesme:
            self._dosya_gonder(eslesme.group(1))
            return
        if yol == "/api/dukkan":
            dukkan = self._program_dukkani()
            if dukkan:
                self._json({"basarili": True,
                            "dukkan": {**self._program_dukkan_ozeti(dukkan),
                                       **self._alici_bilgisi(dukkan)}})
            return
        if yol == "/api/sayfa" or yol.startswith("/api/d/"):
            dukkan = self._musteri_dukkani(yol, "")
            if dukkan:
                self._json({"basarili": True,
                            "dukkan": dukkan_acik_bilgi(dukkan),
                            "dosya_limiti_mb":
                                self.server.ayarlar["dosya_limiti_mb"]})
            return
        if yol == "/api/panel":
            self._panel_bilgi()
            return
        if yol == "/api/program/surum":
            bilgi = self._program_paketi()
            self._json({"basarili": True, "hazir": bool(bilgi),
                        **({k: bilgi[k] for k in ("surum", "dosya", "sha256",
                                                  "boyut", "tarih")}
                           if bilgi else {})})
            return
        if yol == "/program/indir":
            self._program_indir()
            return
        if yol == "/api/panel/qr.svg":
            self._panel_qr()
            return
        if yol == "/api/yonetim/dukkanlar":
            oturum = self._oturum("yonetici")
            if oturum:
                self._json({"basarili": True, "csrf": oturum["csrf"],
                            "dukkanlar": [self._yonetim_ozeti(d) for d in
                                          depo.dukkan_listele()]})
            return
        # -- sayfalar ve statik dosyalar --
        if yol == "/":
            self._sayfa("index.html" if self.server.ayarlar.get(
                "ana_sayfa_varsayilan_dukkan") else "tanitim.html")
            return
        eslesme = re.fullmatch(r"/d/([A-Za-z0-9_\-]{8,40})/?", yol)
        if eslesme:
            dukkan = depo.dukkan_kodla(eslesme.group(1))
            ok = dukkan and dukkan["durum"] == "onayli" \
                and not dukkan["varsayilan"]
            self._sayfa("index.html", 200 if ok else 404)
            return
        eslesme = re.fullmatch(
            r"/vendor/pdfjs/((?:cmaps/|standard_fonts/|wasm/)?"
            r"[A-Za-z0-9_][A-Za-z0-9_.\-]*)", yol)
        if eslesme and ".." not in eslesme.group(1):
            ad = eslesme.group(1)
            tur = VENDOR_TURLERI.get(Path(ad).suffix.lower())
            dosya = self.server.site / "vendor" / "pdfjs" / ad
            if tur and dosya.is_file():
                self._icerik(dosya.read_bytes(), tur,
                             onbellek="public, max-age=86400")
                return
        hedef = STATIK.get(yol)
        if not hedef:
            self._hata("Bulunamadı.", 404)
            return
        try:
            icerik = (self.server.site / hedef[0]).read_bytes()
        except OSError:
            self._hata("Sayfa dosyası eksik.", 500)
            return
        self._icerik(icerik, hedef[1])

    def _dosya_gonder(self, is_id):
        dukkan = self._program_dukkani()
        if not dukkan:
            return
        if not IS_ID.fullmatch(is_id):
            self._hata("İş bulunamadı.", 404)
            return
        if not self._alici_mi(dukkan):
            self._alici_degil(dukkan, "dosya indirme")
            return
        kayit = self.server.depo.is_getir(is_id, dukkan["id"])
        dosya = self.server.depo.dosya_yolu(is_id, dukkan["id"])
        if not kayit or dosya is None:
            self._hata("Dosya bulunamadı (silinmiş olabilir).", 404)
            return
        try:
            boyut = dosya.stat().st_size
            kaynak = open(dosya, "rb")
        except OSError:
            self._hata("Dosya okunamadı.", 500)
            return
        with kaynak:
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(boyut))
            # Başlıklar latin-1'dir; ad yüzde-kodlanır (unquote ile çözülür).
            self.send_header("X-Dosya-Adi",
                             quote(dosya_adi_temizle(kayit["dosya"])))
            self.send_header("Cache-Control", "no-store")
            self._basliklar()
            self.end_headers()
            try:
                shutil.copyfileobj(kaynak, self.wfile, 65536)
            except OSError:
                pass  # istemci bağlantıyı kapatmış olabilir

    def _musteri_dukkani(self, yol, sonek):
        """/api/sayfa{sonek} → varsayılan; /api/d/<kod>{sonek} → o dükkan.

        Onaylı olmayan (bekleyen, reddedilen, askıdaki) dükkan 404'tür.
        """
        depo = self.server.depo
        if yol == "/api/sayfa" + sonek:
            if not self.server.ayarlar.get("ana_sayfa_varsayilan_dukkan"):
                self._hata("Bulunamadı.", 404)
                return None
            return depo.varsayilan_dukkan()
        eslesme = re.fullmatch(r"/api/d/([A-Za-z0-9_\-]{8,40})"
                               + re.escape(sonek), yol)
        dukkan = depo.dukkan_kodla(eslesme.group(1)) if eslesme else None
        if not dukkan or dukkan["durum"] != "onayli" or dukkan["varsayilan"]:
            self._hata("Bu dükkan sayfası etkin değil.", 404)
            return None
        return dukkan

    def _program_dukkan_ozeti(self, dukkan):
        return {
            "ad": dukkan["ad"],
            "kod": dukkan["kod"],
            "sayfa": self._dukkan_sayfa_adresi(dukkan),
            "acik": dukkan["acik"],
            "duyuru": dukkan["duyuru"],
            "hizmetler": dukkan["hizmetler"],
            "fiyatlar": dukkan["fiyatlar"],
            "fiyat_zamani": dukkan["fiyat_zamani"],
        }

    def _dukkan_sayfa_adresi(self, dukkan):
        if dukkan["varsayilan"]:
            return self._sayfa_url() + "/"
        return f"{self._sayfa_url()}/d/{dukkan['kod']}"

    def _panel_bilgi(self):
        oturum = self._oturum("dukkan")
        if not oturum:
            return
        depo = self.server.depo
        d = depo.dukkan_getir(oturum["sahip_id"])
        onayli = d["durum"] == "onayli"
        self._json({
            "basarili": True,
            "csrf": oturum["csrf"],
            "dukkan": {
                "ad": d["ad"], "eposta": d["eposta"],
                "telefon": d["telefon"], "adres": d["adres"],
                "durum": d["durum"], "acik": d["acik"],
                "duyuru": d["duyuru"], "hizmetler": d["hizmetler"],
                "fiyatlar": d["fiyatlar"], "fiyat_zamani": d["fiyat_zamani"],
                "anahtar_var": d["anahtar_var"],
                "sayfa": self._dukkan_sayfa_adresi(d) if onayli else None,
            },
            "cihazlar": depo.cihazlar(d["id"]),
            "bugun_is": depo.bugun_is_sayisi(d["id"]),
            "bekleyen_is": len(depo.isleri_listele(None, d["id"])),
        })

    def _panel_qr(self):
        oturum = self._oturum("dukkan")
        if not oturum:
            return
        d = self.server.depo.dukkan_getir(oturum["sahip_id"])
        if d["durum"] != "onayli":
            self._hata("Dükkan onaylanmadan QR verilmez.", 403)
            return
        svg = qrkod.qr_svg(self._dukkan_sayfa_adresi(d)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml")
        self.send_header("Content-Length", str(len(svg)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Disposition",
                         'inline; filename="copyg-qr.svg"')
        self._basliklar()
        self.end_headers()
        self.wfile.write(svg)

    @staticmethod
    def _yonetim_ozeti(d):
        return {k: d[k] for k in (
            "id", "ad", "eposta", "telefon", "adres", "durum", "olusturma",
            "acik", "varsayilan", "bugun_is", "bekleyen_is", "anahtar_var")}

    # -- POST ----------------------------------------------------------------

    def _post(self, yol):
        if yol.startswith("/api/durum/"):
            self._durum_guncelle(yol[len("/api/durum/"):])
            return
        eslesme = re.fullmatch(r"/api/is/([^/]+)/durum", yol)
        if eslesme:
            self._durum_guncelle(eslesme.group(1))
            return
        if yol == "/api/yukle" or (yol.startswith("/api/d/")
                                   and yol.endswith("/yukle")):
            self._yukle(yol)
            return
        if yol == "/api/hesap/kayit":
            self._kayit()
            return
        if yol == "/api/hesap/giris":
            self._giris()
            return
        if yol == "/api/hesap/cikis":
            self.server.depo.oturum_kapat(self._cerez_jetonu())
            self._json({"basarili": True}, ek=self._cerez_baslik("", 0))
            return
        if yol == "/api/panel/anahtar":
            oturum = self._oturum("dukkan", degistirir=True)
            if not oturum:
                return
            d = self.server.depo.dukkan_getir(oturum["sahip_id"])
            if d["durum"] != "onayli":
                self._hata("Dükkan onaylanmadan anahtar verilmez.", 403)
                return
            anahtar = self.server.depo.anahtar_yenile(d["id"], "Panel")
            self._json({"basarili": True, "anahtar": anahtar})
            return
        eslesme = re.fullmatch(r"/api/panel/cihaz/(\d+)/kes", yol)
        if eslesme:
            oturum = self._oturum("dukkan", degistirir=True)
            if not oturum:
                return
            if not self.server.depo.cihaz_sil(oturum["sahip_id"],
                                              int(eslesme.group(1))):
                self._hata("Cihaz bulunamadı.", 404)
                return
            self._json({"basarili": True})
            return
        eslesme = re.fullmatch(r"/api/panel/cihaz/(\d+)/alici", yol)
        if eslesme:
            oturum = self._oturum("dukkan", degistirir=True)
            if not oturum:
                return
            if not self.server.depo.alici_yap(oturum["sahip_id"],
                                              int(eslesme.group(1))):
                self._hata("Cihaz bulunamadı.", 404)
                return
            self._json({"basarili": True})
            return
        if yol == "/api/program/giris":
            self._program_giris()
            return
        if yol == "/api/program/cikis":
            gelen = self.headers.get("X-Anahtar", "")
            if not gelen or not self.server.depo.anahtar_sil(gelen):
                self._hata("Anahtar geçersiz.", 401)
                return
            self._json({"basarili": True})
            return
        eslesme = re.fullmatch(
            r"/api/yonetim/dukkan/(\d+)/(onayla|reddet|askiya)", yol)
        if eslesme:
            if not self._oturum("yonetici", degistirir=True):
                return
            durum = {"onayla": "onayli", "reddet": "reddedildi",
                     "askiya": "askida"}[eslesme.group(2)]
            d = self.server.depo.dukkan_getir(int(eslesme.group(1)))
            if not d:
                self._hata("Dükkan bulunamadı.", 404)
                return
            if d["varsayilan"]:
                self._hata("Varsayılan dükkan buradan değiştirilmez.", 400)
                return
            self.server.depo.dukkan_durum_ayarla(d["id"], durum)
            self._json({"basarili": True, "durum": durum})
            return
        self._hata("Bulunamadı.", 404)

    def _yukle(self, yol):
        if yol == "/api/yukle" and not self.server.ayarlar.get(
                "ana_sayfa_varsayilan_dukkan"):
            # Eski kodsuz yol yalnız varsayılan dükkân açıkken çalışır.
            self.close_connection = True
            self._hata("Bulunamadı.", 404)
            return
        dukkan = self._musteri_dukkani(yol, "/yukle") if yol != "/api/yukle" \
            else self.server.depo.varsayilan_dukkan()
        if not dukkan:
            self.close_connection = True
            return
        uzunluk = self._uzunluk()
        ayarlar = self.server.ayarlar
        ust = ayarlar["dosya_limiti_mb"] * 1024 * 1024 + 1024 * 1024

        def reddet(mesaj, kod):
            # İstemci yanıtı görebilsin diye gövdeyi (sınırlı ölçüde) boşalt.
            self.close_connection = True
            if 0 < uzunluk <= ust * 3:
                self._govdeyi_bosalt(uzunluk)
            self._hata(mesaj, kod)

        if not dukkan["acik"]:
            reddet("Dükkan şu an kapalı; dosya alınmıyor.", 409)
            return
        ip = self._istemci_ip()
        if not self.server.hiz.izin_var(ip, time.monotonic()):
            reddet("Çok fazla gönderim yapıldı. Biraz sonra tekrar deneyin "
                   "ya da dosyayı görevliye verin.", 429)
            return
        if not self.server.dukkan_hiz.izin_var(dukkan["id"],
                                               time.monotonic()):
            reddet("Bu dükkana çok fazla gönderim yapıldı. Biraz sonra "
                   "tekrar deneyin.", 429)
            return
        if uzunluk <= 0:
            self._hata("Boş gönderim.")
            return
        if uzunluk > ust:
            reddet(f"Gönderim çok büyük (en çok "
                   f"{ayarlar['dosya_limiti_mb']} MB).", 413)
            return
        depo = self.server.depo
        depo_limiti = int(ayarlar.get("toplam_depolama_limiti_mb") or 0)
        dukkan_limiti = int(ayarlar.get("dukkan_depolama_limiti_mb") or 0)
        if (depo_limiti and depo.toplam_boyut() + uzunluk
                > depo_limiti * 1024 * 1024):
            reddet("Sunucu deposu şu an dolu; dosyanızı görevliye verin.",
                   507)
            return
        if (dukkan_limiti and depo.toplam_boyut(dukkan["id"]) + uzunluk
                > dukkan_limiti * 1024 * 1024):
            reddet("Dükkanın deposu şu an dolu; dosyanızı görevliye verin.",
                   507)
            return
        # Gövde parça parça okunup diske yazılır; belleğe alınmaz.
        gecici_klasor = depo.yeni_gecici_klasor()
        try:
            alanlar, dosyalar = multipart_akitar(
                self.rfile, uzunluk, self.headers.get("Content-Type", ""),
                gecici_klasor, ayarlar["dosya_limiti_mb"] * 1024 * 1024)
            sira, isler, zip_atlanan = yuklemeyi_isle(
                depo, alanlar, dosyalar, ayarlar, gecici_klasor, dukkan)
        except IstekHatasi as e:
            self._hata(e.mesaj, e.kod)
            return
        except Exception:
            self._hata("Beklenmeyen bir sorun oldu; dosyayı görevliye verin.",
                       500)
            return
        finally:
            shutil.rmtree(gecici_klasor, ignore_errors=True)
            # Gövdenin sonundaki artık baytlar bir sonraki isteği kaydırmasın.
            self.close_connection = True
        self._json({
            "basarili": True,
            "sira": sira,
            "isler": [{"id": i["id"], "dosya": i["dosya"],
                       "boyut": i["boyut"], "kaynak": i["kaynak"],
                       "sayfa_tahmini": i["sayfa_tahmini"],
                       "tahmini_fiyat": i["tahmini_fiyat"]}
                      for i in isler],
            "atlanan": zip_atlanan,
        })

    def _durum_guncelle(self, is_id):
        """İşin durumunu değiştirir (dükkan programı)."""
        dukkan = self._program_dukkani()
        if not dukkan:
            return
        if not IS_ID.fullmatch(is_id):
            self._hata("İş bulunamadı.", 404)
            return
        try:
            veri = self._json_govde(4096, json_zorunlu=False)
        except IstekHatasi:
            self._hata("Durum verisi geçersiz.")
            return
        durum = veri.get("durum")
        if durum not in ("bekliyor", "basildi", "iptal"):
            self._hata("Bilinmeyen durum.")
            return
        kayit = self.server.depo.durum_guncelle(is_id, durum, dukkan["id"])
        if kayit is None:
            self._hata("İş bulunamadı.", 404)
            return
        self._json({"basarili": True, "is": program_is_ozeti(kayit)})

    def _kayit(self):
        ip = self._istemci_ip()
        veri = self._json_govde(8192)
        if not self.server.kayit_hiz.izin_var(ip, time.monotonic()):
            raise IstekHatasi("Çok fazla kayıt denemesi; sonra deneyin.", 429)

        def metin(ad, en_az, en_cok):
            deger = veri.get(ad)
            deger = " ".join(deger.split()) if isinstance(deger, str) else ""
            if not en_az <= len(deger) <= en_cok:
                raise IstekHatasi(f"Geçersiz alan: {ad}")
            return deger
        ad = metin("ad", 2, 80)
        eposta = metin("eposta", 5, 120).lower()
        telefon = metin("telefon", 5, 30)
        adres = metin("adres", 5, 300)
        sifre = veri.get("sifre")
        if not EPOSTA.fullmatch(eposta):
            raise IstekHatasi("Geçersiz alan: eposta")
        if not TELEFON.fullmatch(telefon):
            raise IstekHatasi("Geçersiz alan: telefon")
        if not isinstance(sifre, str) or not 10 <= len(sifre) <= 200:
            raise IstekHatasi("Şifre en az 10 karakter olmalı.")
        dukkan_id = self.server.depo.dukkan_kaydet(ad, eposta, sifre,
                                                   telefon, adres)
        jeton, _ = self.server.depo.oturum_ac("dukkan", dukkan_id)
        self._json({"basarili": True, "yonlendir": "/panel"},
                   ek=self._cerez_baslik(
                       jeton, self.server.ayarlar["oturum_saati"] * 3600))

    def _program_giris(self):
        """Dükkan programı e-posta + şifreyle girer; dükkan onaylıysa bu
        cihaza özel yeni anahtar alır (anahtar yalnız bu yanıtta görünür)."""
        veri = self._json_govde(4096, json_zorunlu=False)
        eposta = str(veri.get("eposta") or "").strip().lower()[:120]
        sifre = veri.get("sifre")
        sifre = sifre if isinstance(sifre, str) else ""
        cihaz = veri.get("cihaz")
        cihaz = " ".join(cihaz.split())[:60] if isinstance(cihaz, str) else ""
        anahtarlar = ("ip:" + self._istemci_ip(), "e:" + eposta)
        sinir = self.server.giris
        if sinir.engelli(*anahtarlar):
            raise IstekHatasi("Çok fazla hatalı deneme. 15 dakika sonra "
                              "tekrar deneyin.", 429)
        depo = self.server.depo
        bilgi = depo.dukkan_giris_bilgisi(eposta)
        yonetici = None if bilgi else depo.yonetici_giris_bilgisi(eposta)
        ozet = (bilgi or yonetici or {}).get("sifre_ozet")
        if not sifre_dogrula(sifre[:200], ozet):
            sinir.basarisiz(*anahtarlar)
            raise IstekHatasi("E-posta ya da şifre yanlış.", 401)
        if yonetici:
            # Şifre doğru ama bu yönetici hesabı: "şifre yanlış" demeyiz.
            self._json({"basarili": False, "durum": "yonetici",
                        "hata": "Bu bir yönetici hesabı; programa dükkân "
                                "hesabıyla girilir."}, 401)
            return
        d = depo.dukkan_getir(bilgi["id"])
        if d["durum"] != "onayli":
            self._json({"basarili": False, "durum": d["durum"],
                        "hata": DURUM_MESAJI.get(d["durum"],
                                                 "Dükkan etkin değil.")}, 403)
            return
        anahtar = depo.anahtar_yenile(d["id"], cihaz or "Program")
        d["_ozet"] = anahtar_ozeti(anahtar)
        self._json({"basarili": True, "anahtar": anahtar,
                    "dukkan": {**self._program_dukkan_ozeti(d),
                               **self._alici_bilgisi(d)}})

    # -- program paketi (indirme sayfası) ----------------------------------

    def _program_paketi(self):
        """program/surum.json + zip. Yoksa None ("yakında")."""
        klasor = KOK / str(self.server.ayarlar.get("program_klasoru")
                           or "program")
        try:
            bilgi = json.loads((klasor / "surum.json").read_text(
                encoding="utf-8"))
            dosya = str(bilgi["dosya"])
            surum = str(bilgi["surum"])[:40]
        except Exception:
            return None
        if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,100}\.zip", dosya):
            return None
        yol = klasor / dosya
        try:
            durum = yol.stat()
        except OSError:
            return None
        onbellek = getattr(self.server, "_paket_onbellek", None)
        anahtar = (str(yol), durum.st_size, durum.st_mtime_ns)
        if not onbellek or onbellek[0] != anahtar:
            ozet = hashlib.sha256()
            with open(yol, "rb") as f:
                for parca in iter(lambda: f.read(1 << 20), b""):
                    ozet.update(parca)
            onbellek = (anahtar, ozet.hexdigest())
            self.server._paket_onbellek = onbellek
        return {"surum": surum, "dosya": dosya, "yol": yol,
                "sha256": onbellek[1], "boyut": durum.st_size,
                "tarih": datetime.fromtimestamp(durum.st_mtime).date()
                .isoformat()}

    def _program_indir(self):
        bilgi = self._program_paketi()
        if not bilgi:
            self._hata("Program paketi henüz yüklenmedi.", 404)
            return
        with open(bilgi["yol"], "rb") as kaynak:
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(bilgi["boyut"]))
            self.send_header("Content-Disposition",
                             f'attachment; filename="{bilgi["dosya"]}"')
            self.send_header("Cache-Control", "no-cache")
            self._basliklar()
            self.end_headers()
            try:
                shutil.copyfileobj(kaynak, self.wfile, 65536)
            except OSError:
                pass

    def _giris(self):
        veri = self._json_govde(4096)
        eposta = str(veri.get("eposta") or "").strip().lower()[:120]
        sifre = veri.get("sifre")
        sifre = sifre if isinstance(sifre, str) else ""
        ip = self._istemci_ip()
        sinir = self.server.giris
        anahtarlar = ("ip:" + ip, "e:" + eposta)
        if sinir.engelli(*anahtarlar):
            raise IstekHatasi("Çok fazla hatalı deneme. 15 dakika sonra "
                              "tekrar deneyin.", 429)
        depo = self.server.depo
        tur, bilgi = "yonetici", depo.yonetici_giris_bilgisi(eposta)
        if not bilgi:
            tur, bilgi = "dukkan", depo.dukkan_giris_bilgisi(eposta)
        if not sifre_dogrula(sifre[:200],
                             bilgi["sifre_ozet"] if bilgi else None):
            sinir.basarisiz(*anahtarlar)
            raise IstekHatasi("E-posta ya da şifre yanlış.", 401)
        if tur == "yonetici" and bilgi.get("totp_gizli"):
            # İki adımlı doğrulama: şifre doğru, telefondaki kod da gerekli.
            kod = veri.get("kod")
            if kod is None or kod == "":
                self._json({"basarili": False, "hata": "Doğrulama kodu "
                            "gerekli.", "kod_gerekli": True,
                            "kod_yanlis": False}, 401)
                return
            if not depo.yonetici_totp_dogrula(bilgi["id"], kod):
                sinir.basarisiz(*anahtarlar)
                self._json({"basarili": False, "hata": "Doğrulama kodu "
                            "yanlış ya da kullanılmış.", "kod_gerekli": True,
                            "kod_yanlis": True}, 401)
                return
        jeton, _ = depo.oturum_ac(tur, bilgi["id"])
        self._json({"basarili": True, "tur": tur,
                    "yonlendir": "/yonetim" if tur == "yonetici"
                    else "/panel"},
                   ek=self._cerez_baslik(
                       jeton, self.server.ayarlar["oturum_saati"] * 3600))

    # -- PUT -----------------------------------------------------------------

    def _put(self, yol):
        depo = self.server.depo
        if yol == "/api/dukkan/fiyatlar":
            dukkan = self._program_dukkani()
            if not dukkan:
                return
            fiyatlar = fiyatlari_dogrula(self._json_govde(
                16384, json_zorunlu=False))
            if not self._alici_mi(dukkan):
                # Her bilgisayarın kendi fiyat dosyası var; site tek
                # kaynaktan (iş alan bilgisayar) beslenir.
                self._alici_degil(dukkan, "fiyat gönderme")
                return
            d = depo.fiyat_kaydet(dukkan["id"], fiyatlar)
            self._json({"basarili": True,
                        "dukkan": self._program_dukkan_ozeti(d)})
            return
        if yol == "/api/dukkan/hizmetler":
            dukkan = self._program_dukkani()
            if not dukkan:
                return
            d = self._durum_yaz(dukkan["id"], self._json_govde(
                8192, json_zorunlu=False))
            self._json({"basarili": True,
                        "dukkan": self._program_dukkan_ozeti(d)})
            return
        if yol == "/api/panel/durum":
            oturum = self._oturum("dukkan", degistirir=True)
            if not oturum:
                return
            veri = self._json_govde(8192)
            d = self._durum_yaz(oturum["sahip_id"], veri)
            self._json({"basarili": True, "acik": d["acik"],
                        "duyuru": d["duyuru"], "hizmetler": d["hizmetler"]})
            return
        self._hata("Bulunamadı.", 404)

    def _durum_yaz(self, dukkan_id, veri):
        """Açık/kapalı, duyuru ve hizmetleri doğrulayıp yazar (panel ve
        program aynı kuralı kullanır)."""
        acik = veri.get("acik")
        if acik is not None and not isinstance(acik, bool):
            raise IstekHatasi("acik true/false olmalı.")
        duyuru = veri.get("duyuru")
        if duyuru is not None:
            if not isinstance(duyuru, str):
                raise IstekHatasi("duyuru metin olmalı.")
            duyuru = " ".join(duyuru.split())
            if len(duyuru) > 200:
                raise IstekHatasi("Duyuru en çok 200 karakter.")
        hizmetler = veri.get("hizmetler")
        if hizmetler is not None:
            if not isinstance(hizmetler, dict) or any(
                    k not in HIZMETLER or not isinstance(v, bool)
                    for k, v in hizmetler.items()):
                raise IstekHatasi("hizmetler yalnız şu anahtarları alır "
                                  "(true/false): " + ", ".join(HIZMETLER))
        return self.server.depo.dukkan_guncelle(dukkan_id, acik, duyuru,
                                                hizmetler)


def sunucu_baslat(ayarlar=None):
    ayarlar = ayarlar or ayarlari_yukle()
    depo = Depo(ayarlar)
    return UygulamaSunucusu(ayarlar["dinleme_adresi"], int(ayarlar["port"]),
                            depo, ayarlar)


def yonetici_ekle_komutu(ayarlar):
    """Komut satırından yönetici açar/şifresini değiştirir. Şifre ekrana
    yazılmaz ve hiçbir yere kaydedilmez (yalnız scrypt özeti)."""
    eposta = input("Yönetici e-postası: ").strip().lower()
    if not EPOSTA.fullmatch(eposta):
        raise SystemExit("Geçersiz e-posta.")
    sifre = getpass.getpass("Şifre (en az 12 karakter): ")
    if len(sifre) < 12 or sifre != getpass.getpass("Şifre (tekrar): "):
        raise SystemExit("Şifre kısa ya da iki giriş uyuşmuyor.")
    try:
        Depo(ayarlar).yonetici_ekle(eposta, sifre)
    except IstekHatasi as e:
        raise SystemExit(e.mesaj)
    print("Yönetici hesabı hazır.")


def dukkan_sifre_komutu(ayarlar, argumanlar, depo=None):
    """`sunucu.py dukkan-sifre <eposta>`: şifresini unutan dükkânın şifresini
    sıfırlar. Yeni şifre iki kez sorulur, ekrana yazılmaz ve hiçbir yere
    kaydedilmez (yalnız scrypt özeti). Dükkânın açık oturumları kapanır;
    programdaki cihaz anahtarları geçerli kalır."""
    eposta = (argumanlar[0] if argumanlar
              else input("Dükkân e-postası: ")).strip().lower()
    if not EPOSTA.fullmatch(eposta):
        raise SystemExit("Geçersiz e-posta.")
    depo = depo or Depo(ayarlar)
    if not depo.dukkan_giris_bilgisi(eposta):
        raise SystemExit("Bu e-posta ile kayıtlı dükkân yok.")
    sifre = getpass.getpass("Yeni şifre (en az 10 karakter): ")
    if len(sifre) < 10 or sifre != getpass.getpass("Yeni şifre (tekrar): "):
        raise SystemExit("Şifre kısa ya da iki giriş uyuşmuyor.")
    try:
        kapanan = depo.dukkan_sifre_degistir(eposta, sifre)
    except IstekHatasi as e:
        raise SystemExit(e.mesaj)
    print(f"Şifre değişti; {kapanan} açık oturum kapatıldı. Programdaki "
          f"cihaz anahtarları geçerli kalır.")

def uc_birim_qr(metin):
    """QR kodu uç birimde yarım blok karakterlerle çizer. Renkler açıkça
    verilir (beyaz zemin, siyah kare); koyu temalı uç birimde de okunur."""
    kare = qrkod.QR(metin.encode("utf-8")).m
    kenar = 2
    boy = len(kare) + 2 * kenar

    def koyu(y, x):
        y, x = y - kenar, x - kenar
        return 0 <= y < len(kare) and 0 <= x < len(kare) and kare[y][x]

    satirlar = []
    for y in range(0, boy, 2):
        parca = []
        for x in range(boy):
            ust = "30" if koyu(y, x) else "97"
            alt = "40" if koyu(y + 1, x) else "107"
            parca.append(f"\x1b[{ust};{alt}m\u2580")
        satirlar.append("".join(parca) + "\x1b[0m")
    return "\n".join(satirlar)


def yonetici_2fa_komutu(ayarlar, argumanlar, depo=None):
    """`sunucu.py yonetici-2fa <eposta> [--kapat]`: yönetici girişine iki
    adımlı doğrulamayı açar ya da kapatır. Açarken telefon uygulamasıyla
    okutulacak QR ve gizli anahtar gösterilir; uygulamanın ürettiği kod
    doğru girilmeden hiçbir şey kaydedilmez."""
    kapat = "--kapat" in argumanlar
    kalan = [a for a in argumanlar if a != "--kapat"]
    eposta = (kalan[0] if kalan
              else input("Yönetici e-postası: ")).strip().lower()
    depo = depo or Depo(ayarlar)
    if not depo.yonetici_giris_bilgisi(eposta):
        raise SystemExit("Bu e-posta ile yönetici yok.")
    if kapat:
        depo.yonetici_totp_ayarla(eposta, None)
        print("İki adımlı doğrulama kapatıldı; giriş yalnız şifreyle.")
        return
    gizli = totp_gizli_uret()
    uri = (f"otpauth://totp/copyg.tech:{quote(eposta)}?secret={gizli}"
           f"&issuer=copyg.tech&algorithm=SHA1&digits=6&period=30")
    print("Telefondaki doğrulama uygulamasıyla (Google Authenticator, "
          "Microsoft Authenticator, Aegis...) bu kodu okutun:\n")
    print(uc_birim_qr(uri))
    print("\nOkutamazsanız anahtarı elle girin (kimseyle paylaşmayın):")
    print("  " + " ".join(gizli[i:i + 4] for i in range(0, len(gizli), 4)))
    print("  " + uri + "\n")
    kod = input("Uygulamanın gösterdiği 6 haneli kod: ")
    adim = totp_adimi_bul(gizli, kod.strip(), depo.totp_adimi(), None)
    if adim is None:
        raise SystemExit("Kod tutmadı; iki adımlı doğrulama AÇILMADI. "
                         "Telefonun saatini denetleyip yeniden deneyin.")
    depo.yonetici_totp_ayarla(eposta, gizli, adim)
    print("İki adımlı doğrulama açıldı. Yönetici girişi artık telefondaki "
          "kodu da ister. Telefon kaybolursa: sunucu.py yonetici-2fa "
          f"{eposta} --kapat")


def main():
    ayarlar = ayarlari_yukle()
    if len(sys.argv) > 1:
        if sys.argv[1] == "yonetici-ekle":
            yonetici_ekle_komutu(ayarlar)
            return
        if sys.argv[1] == "dukkan-sifre":
            dukkan_sifre_komutu(ayarlar, sys.argv[2:])
            return
        if sys.argv[1] == "yonetici-2fa":
            yonetici_2fa_komutu(ayarlar, sys.argv[2:])
            return
        raise SystemExit("Bilinmeyen komut. Kullanım: sunucu.py "
                         "[yonetici-ekle | dukkan-sifre <eposta> | "
                         "yonetici-2fa <eposta> [--kapat]]")
    sunucu = sunucu_baslat(ayarlar)
    adres = f"http://{ayarlar['dinleme_adresi']}:{ayarlar['port']}"
    print("Fotokopi yükleme sunucusu çalışıyor (sürüm 4).")
    print(f"Adres: {adres}")
    print("Kapatmak için Ctrl+C.")
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nKapatılıyor...")
    finally:
        sunucu._temizlik_dur = False
        sunucu.server_close()


if __name__ == "__main__":
    main()
