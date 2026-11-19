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
from datetime import datetime
from pathlib import Path

VERI_KLASORU = "program_verisi"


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
