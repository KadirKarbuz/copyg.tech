# -*- coding: utf-8 -*-
"""Dükkan programının kendi küçük veri deposu.

İki işi var:

1. **Gelen işler:** Sunucudan indirilen işler burada tutulur. Program
   kapanıp açılınca bekleyen işler kaybolmaz; sunucuya ulaşılamasa bile
   çalışan işi görmeye devam eder.
2. **Baskı kaydı:** Her baskı denemesi tarih, sıra numarası, dosya, ayar,
   yazıcı ve sonuçla birlikte `baski_kayitlari.log` dosyasına bir satır
   olarak yazılır (JSON satırı; elle de okunabilir).

Klasör: programın yanındaki `program_verisi/` (EXE'de EXE'nin yanında).
"""

import json
import shutil
import sys
import threading
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

VERI_KLASORU = "program_verisi"
# Tablodan silinen basılmamış site işlerinin dosyaları bu kadar gün saklanır
SILINENLER_GUN = 7
# Basılmış işlerin yerel kaydı bu kadar gün tutulur (D3).
BUDAMA_GUN = 30


def veri_klasoru(taban=None):
    """Verinin tutulacağı klasör (yoksa oluşturulmaz; depo oluşturur)."""
    if taban:
        return Path(taban)
    if getattr(sys, "frozen", False):
        # PyInstaller EXE: __file__ geçici klasörü gösterir, EXE'nin yanı kullanılır
        return Path(sys.executable).resolve().parent / VERI_KLASORU
    return Path(__file__).resolve().parent / VERI_KLASORU


class YerelKayit:
    """Gelen işler ve baskı kayıtları. Tüm yazmalar atomiktir."""

    def __init__(self, kok=None):
        self.klasor = veri_klasoru(kok)
        self.dosyalar = self.klasor / "dosyalar"
        self.silinenler = self.klasor / "silinenler"
        self.is_dosyasi = self.klasor / "gelen_isler.json"
        self.log_dosyasi = self.klasor / "baski_kayitlari.log"
        # Sunucu yoklama iş parçacığı ile pencere aynı anda yazar
        self.kilit = threading.RLock()
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.dosyalar.mkdir(parents=True, exist_ok=True)
        self.isler = self._oku()

    # -- kalıcılık -------------------------------------------------------

    def _oku(self):
        try:
            veri = json.loads(self.is_dosyasi.read_text(encoding="utf-8"))
            return veri if isinstance(veri, dict) else {}
        except Exception:
            return {}

    def _yaz(self):
        gecici = self.is_dosyasi.with_suffix(".tmp")
        gecici.write_text(json.dumps(self.isler, ensure_ascii=False,
                                     indent=1), encoding="utf-8")
        gecici.replace(self.is_dosyasi)

    # -- gelen işler -----------------------------------------------------

    def ekle(self, kayit, indirilen):
        """Sunucudan gelen işi kaydeder; zaten varsa False döner.

        Sunucudaki silinme durumu `sunucudan_silindi` alanında tutulur:
        indirme bittikten sonra sunucudan silinemezse False kalır ve bir
        sonraki yoklamada yeniden denenir.
        """
        is_id = kayit.get("id")
        with self.kilit:
            if not is_id or is_id in self.isler:
                return False
            kayit = dict(kayit)
            kayit["durum"] = kayit.get("durum") or "bekliyor"
            kayit["indirilen"] = str(indirilen)
            kayit["eklendi"] = datetime.now().isoformat(timespec="seconds")
            kayit["sunucudan_silindi"] = False
            self.isler[is_id] = kayit
            self._yaz()
            return True

    def var_mi(self, is_id):
        """Bu sunucu işi daha önce indirildi mi? (aynı iş iki kez düşmesin)"""
        with self.kilit:
            return is_id in self.isler

    def kayit(self, is_id):
        with self.kilit:
            kayit = self.isler.get(is_id)
            return dict(kayit) if kayit else None

    def sunucudan_silindi(self, is_id):
        """İşin sunucudan silindiğini işaretler (dosya yerelde kalır)."""
        with self.kilit:
            kayit = self.isler.get(is_id)
            if kayit is None:
                return None
            kayit["sunucudan_silindi"] = True
            self._yaz()
            return kayit

    def silinmemisler(self):
        """Sunucudan hâlâ silinmemiş işlerin kimlikleri."""
        with self.kilit:
            return [k for k, v in self.isler.items()
                    if not v.get("sunucudan_silindi")]

    def guncelle(self, is_id, **alanlar):
        with self.kilit:
            kayit = self.isler.get(is_id)
            if kayit is None:
                return None
            kayit.update(alanlar)
            self._yaz()
            return kayit

    def bekleyenler(self):
        """Yeniden açılışta tabloya konacak işler (basılmamış olanlar)."""
        with self.kilit:
            return sorted((k for k in self.isler.values()
                           if k.get("durum") == "bekliyor"),
                          key=lambda k: (k.get("sira", 0),
                                         k.get("eklendi", "")))

    def arsivle(self, is_id):
        """Basılan işi 'basildi' yapar, yerel dosyasını siler.

        Kayıt kalır (baskı geçmişi); dosya yer kaplamasın diye silinir.
        """
        kayit = self.guncelle(is_id, durum="basildi")
        shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)
        return kayit

    def basilan_dosyalari_temizle(self):
        """Basılmış işlerin yerel dosyalarını siler (kayıt geçmişi kalır)."""
        with self.kilit:
            for is_id, kayit in self.isler.items():
                if kayit.get("durum") != "bekliyor":
                    shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)

    def eskileri_buda(self, gun=BUDAMA_GUN, simdi=None):
        """Basılmış (ya da silinenlere taşınmış) ve sunucudan silinmiş,
        `gun`den eski kayıtları siler; sayısını döndürür.

        `gelen_isler.json` böylece sonsuza dek büyümez. Baskı geçmişi
        `baski_kayitlari.log` dosyasında kalır. Tarihi okunamayan kayıt
        silinmez (tahmin edilmez).
        """
        sinir = (simdi or datetime.now()) - timedelta(days=gun)
        with self.kilit:
            silinecek = []
            for is_id, kayit in self.isler.items():
                if (kayit.get("durum") not in ("basildi", "silindi")
                        or not kayit.get("sunucudan_silindi")):
                    continue
                try:
                    eklendi = datetime.fromisoformat(str(kayit.get("eklendi")))
                except ValueError:
                    continue
                if eklendi < sinir:
                    silinecek.append(is_id)
            for is_id in silinecek:
                del self.isler[is_id]
                shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)
            if silinecek:
                self._yaz()
        return len(silinecek)

    def elle_sira_al(self, bugun=None):
        """Elle eklenen iş için günün sıradaki numarası: "E-1", "E-2"…

        Siteden gelen sıra numaralarıyla karışmasın diye "E-" ile başlar;
        her gün 1'den başlar, program kapanıp açılınca kaldığı yerden sürer.
        Dosya okunamazsa 1'den başlanır.
        """
        bugun = (bugun or date.today()).isoformat()
        yol = self.klasor / "elle_sira.json"
        with self.kilit:
            son = 0
            try:
                veri = json.loads(yol.read_text(encoding="utf-8"))
                if (isinstance(veri, dict) and veri.get("tarih") == bugun
                        and isinstance(veri.get("son"), int)):
                    son = veri["son"]
            except (OSError, ValueError):
                pass
            son += 1
            gecici = yol.with_suffix(".tmp")
            gecici.write_text(json.dumps({"tarih": bugun, "son": son}),
                              encoding="utf-8")
            gecici.replace(yol)
        return f"E-{son}"

    def hata_kaydet(self, yer, hata, en_cok_bayt=1_000_000):
        """Beklenmeyen bir hatayı `hata.log` dosyasına bir JSON satırı olarak
        yazar (uzaktan destek için). Dosya `en_cok_bayt`ı geçince
        `hata.log.1` olur. Yalnız verilen hata yazılır (ayar, anahtar, şifre
        asla). Bu yöntem hiçbir zaman hata fırlatmaz.
        """
        try:
            iz = "".join(traceback.format_exception(
                type(hata), hata, hata.__traceback__))
            satir = json.dumps({
                "tarih": datetime.now().isoformat(timespec="seconds"),
                "yer": str(yer),
                "tur": type(hata).__name__,
                "mesaj": str(hata)[:500],
                "iz": iz[-4000:],
            }, ensure_ascii=False)
            yol = self.klasor / "hata.log"
            with self.kilit:
                try:
                    if yol.stat().st_size > en_cok_bayt:
                        yol.replace(yol.with_name("hata.log.1"))
                except FileNotFoundError:
                    pass
                with open(yol, "a", encoding="utf-8") as dosya:
                    dosya.write(satir + "\n")
        except Exception:
            pass  # günlük yazılamadı diye program durmaz

    def silinenlere_tasi(self, is_id, simdi=None):
        """Basılmamış site işini tablodan kaldırırken dosyasını saklar.

        Sunucudaki kopya zaten silinmiş olduğu için dosya kaybolmasın diye
        `silinenler/<tarih>_sira<N>_<id>` klasörüne taşınır (yanında
        `bilgi.json`); `silinenleri_temizle` 7 gün sonra siler. Kayıt
        silinmez, durumu "silindi" olur: aynı iş yeniden indirilmez,
        açılışta tabloya gelmez ve sunucudan silme gerekiyorsa sürer.
        Dönüş: taşınan klasör ya da (iş/dosya yoksa) None.
        """
        simdi = simdi or datetime.now()
        with self.kilit:
            kayit = self.isler.get(is_id)
            if kayit is None:
                return None
            kayit["durum"] = "silindi"
            kayit["silinme"] = simdi.isoformat(timespec="seconds")
            self._yaz()
            kaynak = self.dosyalar / is_id
            if not kaynak.is_dir():
                return None
            self.silinenler.mkdir(parents=True, exist_ok=True)
            ad = (f"{simdi:%Y%m%d-%H%M%S}_sira{kayit.get('sira') or '-'}_"
                  f"{is_id[:8]}")
            hedef = self.silinenler / ad
            sayi = 1
            while hedef.exists():
                sayi += 1
                hedef = self.silinenler / f"{ad}_{sayi}"
            shutil.move(str(kaynak), str(hedef))
            bilgi = {
                "sira": kayit.get("sira"),
                "dosya": kayit.get("dosya"),
                "ayar": kayit.get("ayar"),
                "tarih": kayit.get("tarih"),
                "silinme": kayit["silinme"],
            }
            (hedef / "bilgi.json").write_text(
                json.dumps(bilgi, ensure_ascii=False, indent=1),
                encoding="utf-8")
            return hedef

    def silinenleri_temizle(self, gun=SILINENLER_GUN, simdi=None):
        """`silinenler` içinde `gun`den eski klasörleri siler; sayısını döndürür.

        Yaş klasör adındaki tarihten okunur; okunamazsa değişme zamanı.
        """
        simdi = simdi or datetime.now()
        sinir = simdi - timedelta(days=gun)
        silinen = 0
        with self.kilit:
            try:
                klasorler = [k for k in self.silinenler.iterdir() if k.is_dir()]
            except OSError:
                return 0
            for klasor in klasorler:
                try:
                    zaman = datetime.strptime(klasor.name[:15], "%Y%m%d-%H%M%S")
                except ValueError:
                    try:
                        zaman = datetime.fromtimestamp(klasor.stat().st_mtime)
                    except OSError:
                        continue
                if zaman < sinir:
                    shutil.rmtree(klasor, ignore_errors=True)
                    silinen += 1
        return silinen

    def sil(self, is_id):
        """İşi ve yerel dosyasını tamamen siler."""
        with self.kilit:
            kayit = self.isler.pop(is_id, None)
            if kayit is not None:
                self._yaz()
            shutil.rmtree(self.dosyalar / is_id, ignore_errors=True)
        return kayit

    def is_dosyasi_yolu(self, kayit):
        yol = kayit.get("indirilen")
        return Path(yol) if yol else None

    # -- baskı kaydı -----------------------------------------------------

    def baski_kaydet(self, kayit):
        """Bir baskı satırını log dosyasına ekler (JSON satırı)."""
        satir = {"tarih": datetime.now().isoformat(timespec="seconds")}
        satir.update(kayit)
        with self.kilit, open(self.log_dosyasi, "a",
                              encoding="utf-8") as dosya:
            dosya.write(json.dumps(satir, ensure_ascii=False) + "\n")
        return satir


def baski_kaydi(satir, yazici, basarili, mesaj=""):
    """Tablodaki bir satırdan yazılabilir baskı kaydı üretir."""
    return {
        "sira": satir.get("sira") or "",
        "dosya": satir.get("dosya", ""),
        "ayar": {
            "renk": satir.get("renk_modu", ""),
            "baski": satir.get("baski", ""),
            "kagit": satir.get("kagit", ""),
            "kopya": satir.get("kopya", 1),
        },
        "yuz": satir.get("yuz", 0),
        "yaprak": satir.get("yaprak", 0),
        "fiyat": satir.get("fiyat", 0),
        "yazici": yazici,
        "sonuc": "basarili" if basarili else "hata",
        "mesaj": mesaj or "",
        "sunucu_id": satir.get("sunucu_id") or "",
    }
