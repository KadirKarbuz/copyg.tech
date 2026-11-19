# -*- coding: utf-8 -*-
"""FOTOKOPİ YÜKLEME SUNUCUSU (yerel sürüm)
==========================================

Müşteri telefondan dosya yükler; sunucu yalnızca dosyayı SAKLAR ve dükkân
programına TESLİM eder. Dosya burada açılmaz, çevrilmez, yazdırılmaz.
Tek istisna ZIP'tir: güvenlik sınırları içinde açılır ve içindeki
yazdırılabilir dosyalar ayrı ayrı iş olarak listelenir (şart koşuldu).

Çalıştırma:
    python sunucu/sunucu.py

Bütün ayarlar `sunucu/ayarlar.json` dosyasındadır. Bağımlılık: yalnızca
Python standart kütüphanesi.
"""

import io
import json
import re
import secrets
import shutil
import threading
import time
import unicodedata
import uuid
import zipfile
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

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
}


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
# İŞ DEPOSU
# ---------------------------------------------------------------------------

class Depo:
    """İşleri ve dosyaları tutar. Tüm erişim kilit altındadır."""

    def __init__(self, ayarlar, kok=KOK, saat=None):
        self.ayarlar = ayarlar
        self.kok = Path(kok)
        self.veri = self.kok / ayarlar["veri_klasoru"]
        self.dosyalar = self.veri / "dosyalar"
        self.gecici = self.veri / "gecici"
        self.is_dosyasi = self.veri / "isler.json"
        self.sayac_dosyasi = self.veri / "sayac.json"
        self.kilit = threading.RLock()
        self._saat = saat or (lambda: datetime.now())
        self.dosyalar.mkdir(parents=True, exist_ok=True)
        self.gecici.mkdir(parents=True, exist_ok=True)
        self.isler = self._isleri_oku()

    # -- zaman / tarih --------------------------------------------------

    def simdi(self):
        return self._saat()

    def bugun(self):
        return self.simdi().date().isoformat()

    # -- kalıcılık -------------------------------------------------------

    def _isleri_oku(self):
        try:
            veri = json.loads(self.is_dosyasi.read_text(encoding="utf-8"))
            return veri if isinstance(veri, dict) else {}
        except Exception:
            return {}

    def _isleri_yaz(self):
        gecici = self.is_dosyasi.with_suffix(".tmp")
        gecici.write_text(json.dumps(self.isler, ensure_ascii=False,
                                     indent=1), encoding="utf-8")
        gecici.replace(self.is_dosyasi)

    def _sira_dosyasi_oku(self):
        try:
            return json.loads(self.sayac_dosyasi.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _sira_dosyasi_yaz(self, tarih, son):
        self.sayac_dosyasi.write_text(
            json.dumps({"tarih": tarih, "son": son}), encoding="utf-8")

    def yeni_sira(self):
        """Günün sıra numarasını verir; gün değişince 1'den başlar."""
        with self.kilit:
            bugun = self.bugun()
            veri = self._sira_dosyasi_oku()
            son = int(veri.get("son", 0)) if veri.get("tarih") == bugun else 0
            son += 1
            self._sira_dosyasi_yaz(bugun, son)
            return son

    # -- iş ekleme -------------------------------------------------------

    def is_ekle(self, sira, dosya_adi, veri, ayar, kaynak="yukleme"):
        """Dosyayı (bellekteki baytlardan) diske yazar, işi kaydeder."""
        with self.kilit:
            is_id = uuid.uuid4().hex
            klasor = self.dosyalar / is_id
            klasor.mkdir(parents=True, exist_ok=False)
            guvenli = dosya_adi_temizle(dosya_adi)
            yol = klasor / guvenli
            yol.write_bytes(veri)
            return self._is_kaydet(is_id, guvenli, len(veri), sira, ayar,
                                   kaynak)

    def is_ekle_dosya(self, sira, dosya_adi, kaynak_yol, ayar,
                      kaynak="yukleme"):
        """Geçici dosyayı yerine TAŞIYARAK işi kaydeder (belleğe almaz)."""
        with self.kilit:
            is_id = uuid.uuid4().hex
            klasor = self.dosyalar / is_id
            klasor.mkdir(parents=True, exist_ok=False)
            guvenli = dosya_adi_temizle(dosya_adi)
            yol = klasor / guvenli
            shutil.move(str(kaynak_yol), str(yol))
            return self._is_kaydet(is_id, guvenli, yol.stat().st_size,
                                   sira, ayar, kaynak)

    def _is_kaydet(self, is_id, guvenli, boyut, sira, ayar, kaynak):
        """İş kaydını oluşturup listeye yazar (kilidi çağıran tutar)."""
        kayit = {
            "id": is_id,
            "sira": sira,
            "tarih": self.bugun(),
            "olusturma": self.simdi().isoformat(timespec="seconds"),
            "dosya": guvenli,
            "boyut": boyut,
            "ayar": ayar,
            "kaynak": kaynak,
            "durum": "bekliyor",
        }
        self.isler[is_id] = kayit
        self._isleri_yaz()
        return kayit

    def dosya_yolu(self, is_id):
        kayit = self.isler.get(is_id)
        if not kayit:
            return None
        yol = self.dosyalar / is_id / kayit["dosya"]
        return yol if yol.is_file() else None

    def is_getir(self, is_id):
        with self.kilit:
            kayit = self.isler.get(is_id)
            return dict(kayit) if kayit else None

    def isleri_listele(self, durum=None):
        """İşleri sıra numarasına göre verir (en eski önce)."""
        with self.kilit:
            isler = [dict(k) for k in self.isler.values()
                     if durum is None or k.get("durum") == durum]
        isler.sort(key=lambda k: (k.get("tarih", ""), k.get("sira", 0),
                                  k.get("olusturma", "")))
        return isler

    def durum_guncelle(self, is_id, durum):
        with self.kilit:
            kayit = self.isler.get(is_id)
            if kayit is None:
                return None
            kayit["durum"] = durum
            kayit["durum_zamani"] = self.simdi().isoformat(timespec="seconds")
            self._isleri_yaz()
            return dict(kayit)

    def is_sil(self, is_id):
        with self.kilit:
            kayit = self.isler.pop(is_id, None)
            if kayit is not None:
                self._isleri_yaz()
                shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)
            return kayit

    def eskileri_sil(self):
        """silme_saati'nden eski işleri ve dosyalarını siler."""
        with self.kilit:
            sinir = self.simdi() - timedelta(hours=self.ayarlar["silme_saati"])
            silinen = []
            for is_id, kayit in list(self.isler.items()):
                try:
                    olus = datetime.fromisoformat(kayit["olusturma"])
                except Exception:
                    olus = sinir - timedelta(seconds=1)
                if olus < sinir:
                    self.isler.pop(is_id, None)
                    shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)
                    silinen.append(is_id)
            self._gecici_temizle()
            if silinen:
                self._isleri_yaz()
            return silinen

    # -- yükleme sırasında geçici dosyalar --------------------------------

    def yeni_gecici_klasor(self):
        """Bir yükleme isteğinin parçaları için geçici klasör açar.

        Aynı diskte (veri/gecici) olduğu için dosya son yerine taşınırken
        kopyalanmaz; istek bitince klasör tamamen silinir.
        """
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

    def toplam_boyut(self):
        """Depodaki iş dosyalarının toplam baytı (disk dolmasın diye)."""
        with self.kilit:
            return sum(int(k.get("boyut") or 0) for k in self.isler.values())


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


def yuklemeyi_isle(depo, alanlar, dosyalar, ayarlar, gecici_klasor):
    """Doğrular, gerekiyorsa ZIP'i açar ve işleri oluşturur.

    `dosyalar`: (görünen ad, geçici_yol, boyut) üçlüleri. Dosyalar zaten
    diskte olduğu için hiçbiri bütünüyle belleğe alınmaz.
    """
    if not dosyalar:
        raise IstekHatasi("Hiç dosya gelmedi. 'Dosya Seç' ile dosya seçin.")

    ham_ayarlar = (alanlar.get("ayarlar") or "").strip()
    try:
        ayar_verisi = json.loads(ham_ayarlar) if ham_ayarlar else {}
    except Exception:
        ayar_verisi = {}

    def ayar_indeks(i):
        """i. dosyanın ayarı; ZIP içindekiler ZIP'in ayarını alır."""
        if isinstance(ayar_verisi, list):
            return ayar_dogrula(ayar_verisi[i] if i < len(ayar_verisi) else {})
        return ayar_dogrula(ayar_verisi)

    limit_bayt = ayarlar["dosya_limiti_mb"] * 1024 * 1024
    hazir = []       # (görünen ad, geçici yol, boyut, kaynak, ayar)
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
        hazir.append((ad, yol, boyut, "yukleme", ayar_indeks(i)))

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
            hazir.append((ic_ad, ic_yol, ic_boyut,
                          f"zip:{dosya_adi_temizle(ad)}", ayar_indeks(i)))
        if not icerikler:
            hatalar.append(f"{dosya_adi_temizle(ad)}: ZIP içinde "
                           "yazdırılabilir dosya yok")

    if hatalar:
        raise IstekHatasi("Gönderilemeyen dosya var: " + " | ".join(hatalar))

    if len(hazir) > ayarlar["istek_basina_dosya_limiti"]:
        raise IstekHatasi(
            f"Bir gönderimde en çok "
            f"{ayarlar['istek_basina_dosya_limiti']} dosya olabilir; "
            f"{len(hazir)} dosya geldi.", 413)
    if not hazir:
        raise IstekHatasi("Gönderilecek yazdırılabilir dosya bulunamadı.")

    # Toplam depolama sınırı: kötü niyetli yüklemeler diski doldurmasın.
    depo_limiti = int(ayarlar.get("toplam_depolama_limiti_mb") or 0)
    if depo_limiti:
        yeni_toplam = sum(h[2] for h in hazir)
        if depo.toplam_boyut() + yeni_toplam > depo_limiti * 1024 * 1024:
            raise IstekHatasi(
                "Sunucu deposu şu an dolu; dosyanızı görevliye verin.", 507)

    sira = depo.yeni_sira()
    isler = [depo.is_ekle_dosya(sira, ad, yol, ayar, kaynak)
             for ad, yol, _boyut, kaynak, ayar in hazir]
    return sira, isler, zip_atlanan


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class UygulamaSunucusu(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, adres, port, depo, ayarlar):
        super().__init__((adres, port), IstekIsleyici)
        self.depo = depo
        self.ayarlar = ayarlar
        self.hiz = HizSiniri(ayarlar["saatlik_ip_limiti"])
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


STATIK = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/stil.css": ("stil.css", "text/css; charset=utf-8"),
    "/uygulama.js": ("uygulama.js", "application/javascript; charset=utf-8"),
    "/diller.js": ("diller.js", "application/javascript; charset=utf-8"),
}


class IstekIsleyici(BaseHTTPRequestHandler):
    server_version = "FotokopiSunucu/1.0"

    def log_message(self, *_args):
        # Kişisel veri/istek gürültüsü kaydı tutmuyoruz.
        pass

    # -- yardımcılar -----------------------------------------------------

    def _json(self, veri, kod=200):
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _hata(self, mesaj, kod=400):
        self._json({"basarili": False, "hata": mesaj}, kod)

    def _govdeyi_bosalt(self, uzunluk):
        """Gönderilen gövdeyi okuyup atar.

        Erken yanıt verip bağlantıyı kapatırsak istemci yanıtı göremeden
        bağlantı hatası alır. Bu yüzden (makul sınır içindeyse) gövdeyi
        belleğe almadan parça parça boşaltıyoruz.
        """
        kalan = uzunluk
        while kalan > 0:
            parca = self.rfile.read(min(65536, kalan))
            if not parca:
                break
            kalan -= len(parca)

    def _anahtar_dogru(self):
        """Dükkan programının gönderdiği anahtar doğru mu?

        Anahtar yalnız başlıkta taşınır; adrese/sorguya yazılmaz ki
        sunucu kayıtlarına düşmesin. Karşılaştırma sabit sürelidir.
        """
        gelen = self.headers.get("X-Anahtar", "")
        beklenen = str(self.server.ayarlar.get("gizli_anahtar") or "")
        return bool(beklenen) and secrets.compare_digest(
            gelen.encode("utf-8"), beklenen.encode("utf-8"))

    def _yetki_kontrol(self):
        if self._anahtar_dogru():
            return True
        self._hata("Anahtar geçersiz.", 401)
        return False

    def _istemci_ip(self):
        """Müşterinin gerçek IP adresini verir.

        Sunucu Caddy'nin arkasında çalıştığı için doğrudan bağlantı hep
        127.0.0.1 görünür. Yerel bağlantıdan gelen isteklerde Caddy'nin
        eklediği X-Forwarded-For başlığının SON değeri kullanılır (Caddy
        istemcinin kendi gönderdiği değerin arkasına gerçek adresi ekler).
        """
        ip = self.client_address[0]
        if ip not in ("127.0.0.1", "::1"):
            return ip
        xff = self.headers.get("X-Forwarded-For", "")
        if xff:
            aday = xff.split(",")[-1].strip()
            if aday:
                return aday
        return ip

    # -- GET -------------------------------------------------------------

    def do_GET(self):
        parcalar = urlsplit(self.path)
        yol = parcalar.path
        if yol == "/api/saglik":
            self._json({"durum": "tamam"})
            return
        if yol == "/api/isler":
            if not self._yetki_kontrol():
                return
            durum = None
            for parca in parcalar.query.split("&"):
                ad, _, deger = parca.partition("=")
                if ad == "durum" and deger:
                    durum = deger
            isler = self.server.depo.isleri_listele(durum)
            self._json({"basarili": True, "isler": isler})
            return
        # Yeni yol /api/is/<id>/dosya; eski /api/dosya/<id> de çalışır.
        if yol.startswith("/api/dosya/"):
            dosya_id = yol[len("/api/dosya/"):]
        elif yol.startswith("/api/is/") and yol.endswith("/dosya"):
            dosya_id = yol[len("/api/is/"):-len("/dosya")]
        else:
            dosya_id = None
        if dosya_id is not None:
            if not self._yetki_kontrol():
                return
            is_id = dosya_id
            if not re.fullmatch(r"[0-9a-f]{32}", is_id):
                self._hata("İş bulunamadı.", 404)
                return
            kayit = self.server.depo.is_getir(is_id)
            dosya = self.server.depo.dosya_yolu(is_id)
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
                self.send_header("X-Dosya-Adi",
                                 quote(dosya_adi_temizle(kayit["dosya"])))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    shutil.copyfileobj(kaynak, self.wfile, 65536)
                except OSError:
                    pass  # istemci bağlantıyı kapatmış olabilir
            return
        hedef = STATIK.get(yol)
        if not hedef:
            self._hata("Bulunamadı.", 404)
            return
        dosya = self.server.site / hedef[0]
        try:
            icerik = dosya.read_bytes()
        except OSError:
            self._hata("Sayfa dosyası eksik.", 500)
            return
        self.send_response(200)
        self.send_header("Content-Type", hedef[1])
        self.send_header("Content-Length", str(len(icerik)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(icerik)

    # -- POST ------------------------------------------------------------

    def do_POST(self):
        yol = urlsplit(self.path).path
        # Yeni yol /api/is/<id>/durum; eski /api/durum/<id> de çalışır.
        if yol.startswith("/api/durum/"):
            self._durum_guncelle(yol[len("/api/durum/"):])
            return
        if yol.startswith("/api/is/") and yol.endswith("/durum"):
            self._durum_guncelle(yol[len("/api/is/"):-len("/durum")])
            return
        if yol != "/api/yukle":
            self._hata("Bulunamadı.", 404)
            return
        ip = self._istemci_ip()
        if not self.server.hiz.izin_var(ip, time.monotonic()):
            self._hata("Çok fazla gönderim yapıldı. Biraz sonra tekrar "
                       "deneyin ya da dosyayı görevliye verin.", 429)
            return
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            uzunluk = 0
        ust = (self.server.ayarlar["dosya_limiti_mb"] * 1024 * 1024
               + 1024 * 1024)
        if uzunluk <= 0:
            self._hata("Boş gönderim.")
            return
        if uzunluk > ust:
            # İstemci yanıtı görebilsin diye gövdeyi (sınırlı ölçüde) boşalt.
            self.close_connection = True
            if uzunluk <= ust * 3:
                self._govdeyi_bosalt(uzunluk)
            self._hata(f"Gönderim çok büyük (en çok "
                       f"{self.server.ayarlar['dosya_limiti_mb']} MB).", 413)
            return
        # Depoda yer var mı? (Kötü niyetli yüklemeler diski doldurmasın.)
        depo_limiti = int(self.server.ayarlar.get(
            "toplam_depolama_limiti_mb") or 0)
        if (depo_limiti and self.server.depo.toplam_boyut() + uzunluk
                > depo_limiti * 1024 * 1024):
            self.close_connection = True
            if uzunluk <= ust * 3:
                self._govdeyi_bosalt(uzunluk)
            self._hata("Sunucu deposu şu an dolu; dosyanızı görevliye verin.",
                       507)
            return
        # Gövde artık parça parça okunup diske yazılır; belleğe alınmaz.
        gecici_klasor = self.server.depo.yeni_gecici_klasor()
        try:
            alanlar, dosyalar = multipart_akitar(
                self.rfile, uzunluk, self.headers.get("Content-Type", ""),
                gecici_klasor,
                self.server.ayarlar["dosya_limiti_mb"] * 1024 * 1024)
            sira, isler, zip_atlanan = yuklemeyi_isle(
                self.server.depo, alanlar, dosyalar, self.server.ayarlar,
                gecici_klasor)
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
                       "boyut": i["boyut"], "kaynak": i["kaynak"]}
                      for i in isler],
            "atlanan": zip_atlanan,
        })

    def _durum_guncelle(self, is_id):
        """POST /api/durum/<id> — işin durumunu değiştirir (dükkan programı)."""
        if not self._yetki_kontrol():
            return
        if not re.fullmatch(r"[0-9a-f]{32}", is_id):
            self._hata("İş bulunamadı.", 404)
            return
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            uzunluk = 0
        if uzunluk <= 0 or uzunluk > 4096:
            self._hata("Durum verisi geçersiz.")
            return
        govde = self.rfile.read(uzunluk)
        try:
            veri = json.loads(govde.decode("utf-8"))
        except Exception:
            self._hata("Durum verisi geçersiz.")
            return
        durum = veri.get("durum") if isinstance(veri, dict) else None
        if durum not in ("bekliyor", "basildi", "iptal"):
            self._hata("Bilinmeyen durum.")
            return
        kayit = self.server.depo.durum_guncelle(is_id, durum)
        if kayit is None:
            self._hata("İş bulunamadı.", 404)
            return
        self._json({"basarili": True, "is": kayit})

    # -- DELETE ----------------------------------------------------------

    def do_DELETE(self):
        """DELETE /api/is/<id> — işi ve dosyasını sunucudan siler."""
        yol = urlsplit(self.path).path
        if not yol.startswith("/api/is/"):
            self._hata("Bulunamadı.", 404)
            return
        if not self._yetki_kontrol():
            return
        is_id = yol[len("/api/is/"):]
        if not re.fullmatch(r"[0-9a-f]{32}", is_id):
            self._hata("İş bulunamadı.", 404)
            return
        kayit = self.server.depo.is_sil(is_id)
        if kayit is None:
            self._hata("İş bulunamadı.", 404)
            return
        self._json({"basarili": True})


def sunucu_baslat(ayarlar=None):
    ayarlar = ayarlar or ayarlari_yukle()
    depo = Depo(ayarlar)
    return UygulamaSunucusu(ayarlar["dinleme_adresi"], int(ayarlar["port"]),
                            depo, ayarlar)


def main():
    ayarlar = ayarlari_yukle()
    sunucu = sunucu_baslat(ayarlar)
    adres = f"http://{ayarlar['dinleme_adresi']}:{ayarlar['port']}"
    print("Fotokopi yükleme sunucusu çalışıyor.")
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
