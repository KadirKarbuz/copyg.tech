# -*- coding: utf-8 -*-
"""Sunucu işlerini dükkan programına aktarma akışı (pencere açmaz).

Kural (2026-11-16): dosyalar sunucuda durmaz.

    1. Sunucudaki bekleyen işler sorulur.
    2. Dosya yerel diske indirilir.
    3. İndirme doğrulanır (dosya var mı, boyutu sunucunun bildirdiğiyle aynı mı).
    4. Doğrulanır doğrulanmaz iş sunucudan DELETE /api/is/<id> ile silinir.
    5. Silme başarısız olursa bir sonraki yoklamada yeniden denenir.

Aynı iş iki kez tabloya düşmez: yerel kayıtta `id` varsa indirilmez.
"""

import shutil
import time
from pathlib import Path

from sunucu_istemci import BaglantiHatasi, SunucuHatasi

# Aynı iş üst üste kaç kez indirilemezse tabloda gösterilip seyreltilsin?
BASARISIZ_ESIGI = 3
ILK_BEKLEME_SANIYE = 60      # eşik aşılınca ilk bekleme
MAKS_BEKLEME_SANIYE = 600    # bekleme en fazla bu kadar uzar


class IsSenkronu:
    def __init__(self, istemci, yerel, saat=None):
        self.istemci = istemci
        self.yerel = yerel
        self._saat = saat or time.monotonic
        # is_id -> {"sayi", "dosya", "sira", "mesaj", "sonra"}
        # Yalnızca bellekte tutulur; program yeniden açılınca sıfırlanır.
        self.hatalar = {}

    # -- silinmeyi tamamlama --------------------------------------------

    def silme_tekrarla(self):
        """Daha önce sunucudan silinemeyen işleri silmeyi dener.

        Dönüş: (silinen_sayi, hata_mesaji_ya_da_None)
        """
        silinen = 0
        for is_id in self.yerel.silinmemisler():
            try:
                self.istemci.is_sil(is_id)
            except SunucuHatasi as e:
                if e.kod == 404:
                    # Sunucuda zaten yok (24 saat temizliği vb.) — tamam.
                    self.yerel.sunucudan_silindi(is_id)
                    continue
                return silinen, f"Sunucudan silinemedi: {e.mesaj}"
            except BaglantiHatasi as e:
                return silinen, str(e)
            self.yerel.sunucudan_silindi(is_id)
            silinen += 1
        return silinen, None

    # -- yinelenen hatalar ----------------------------------------------

    def _hata_kaydet(self, kayit, mesaj):
        """Bir işin indirilememe sayacını artırır; eşikte bekleme koyar."""
        is_id = kayit.get("id")
        bilgi = self.hatalar.setdefault(is_id, {
            "sayi": 0, "dosya": "", "sira": None, "mesaj": "", "sonra": 0.0,
        })
        bilgi["sayi"] += 1
        bilgi["dosya"] = kayit.get("dosya") or bilgi["dosya"]
        if kayit.get("sira") is not None:
            bilgi["sira"] = kayit.get("sira")
        bilgi["mesaj"] = mesaj
        if bilgi["sayi"] >= BASARISIZ_ESIGI:
            # İlk bekleme 60 sn; her ek hatada ikiye katlanır, 10 dk'da durur.
            bekleme = min(MAKS_BEKLEME_SANIYE,
                          ILK_BEKLEME_SANIYE
                          * 2 ** (bilgi["sayi"] - BASARISIZ_ESIGI))
            bilgi["sonra"] = self._saat() + bekleme
        return bilgi

    def _beklemede_mi(self, is_id):
        bilgi = self.hatalar.get(is_id)
        return bool(bilgi and bilgi.get("sonra", 0) > self._saat())

    # -- yoklama ---------------------------------------------------------

    def yokla(self):
        """Yeni işleri indirir, doğrular ve sunucudan siler.

        Dönüş: {"yeni": [yerel kayıtlar], "silinen": sayı,
                "sorun": metin|None, "alinamayan": [iş bilgileri]}
        "alinamayan", eşiği (3) aşan ve şu an seyrek denenen işlerdir.
        Sunucuya hiç ulaşılamazsa BaglantiHatasi yükselir.
        """
        _, silme_hatasi = self.silme_tekrarla()
        isler = self.istemci.isleri_listele("bekliyor")
        yeni = []
        sorunlar = []
        if silme_hatasi:
            sorunlar.append(silme_hatasi)

        def sirala(kayit):
            return (kayit.get("tarih") or "", kayit.get("sira") or 0,
                    kayit.get("olusturma") or "")

        for kayit in sorted(isler, key=sirala):
            is_id = kayit.get("id")
            if not is_id or self.yerel.var_mi(is_id):
                continue  # bu iş daha önce indirildi
            if self._beklemede_mi(is_id):
                continue  # üst üste hata: henüz yeniden deneme zamanı değil
            klasor = Path(self.yerel.dosyalar) / is_id
            try:
                yol = self.istemci.dosya_indir(kayit, klasor)
            except BaglantiHatasi as e:
                self._hata_kaydet(kayit, str(e))
                sorunlar.append(f"{kayit.get('dosya')}: {e}")
                break
            except SunucuHatasi as e:
                self._hata_kaydet(kayit, e.mesaj)
                sorunlar.append(f"{kayit.get('dosya')}: {e.mesaj}")
                continue

            beklenen = kayit.get("boyut")
            if (not yol.is_file()
                    or (isinstance(beklenen, int)
                        and yol.stat().st_size != beklenen)):
                # Yarım/bozuk indirme: yerel kayıt açma, sonraki yoklamada
                # yeniden denensin. Sunucudaki iş silinmez.
                shutil.rmtree(klasor, ignore_errors=True)
                self._hata_kaydet(kayit, "indirme doğrulanamadı")
                sorunlar.append(f"{kayit.get('dosya')}: indirme doğrulanamadı")
                continue

            if not self.yerel.ekle(kayit, yol):
                continue  # arada başka yoklama eklemiş olabilir
            self.hatalar.pop(is_id, None)  # indirme başarılı: sayaç sıfır

            # Diske kaydedildiği doğrulandı: hemen sunucudan sil.
            try:
                self.istemci.is_sil(is_id)
            except SunucuHatasi as e:
                if e.kod == 404:
                    self.yerel.sunucudan_silindi(is_id)
                else:
                    sorunlar.append(
                        f"{kayit.get('dosya')}: sunucudan silinemedi "
                        f"({e.mesaj}); sonraki yoklamada yeniden denenecek")
            except BaglantiHatasi as e:
                sorunlar.append(
                    f"{kayit.get('dosya')}: sunucudan silinemedi ({e}); "
                    f"sonraki yoklamada yeniden denenecek")
            else:
                self.yerel.sunucudan_silindi(is_id)
            kayit = self.yerel.kayit(is_id)
            if kayit:
                yeni.append(kayit)

        # Sunucuda artık görünmeyen işlerin hata sayaçlarını unut.
        sunucudakiler = {k.get("id") for k in isler}
        for is_id in list(self.hatalar):
            if is_id not in sunucudakiler and not self.yerel.var_mi(is_id):
                self.hatalar.pop(is_id, None)

        alinamayan = sorted(
            (dict(bilgi, id=is_id) for is_id, bilgi in self.hatalar.items()
             if bilgi["sayi"] >= BASARISIZ_ESIGI),
            key=lambda k: (k.get("sira") or 0, k.get("dosya") or ""))

        return {
            "yeni": yeni,
            "silinen": len(yeni),
            "sorun": "; ".join(sorunlar) if sorunlar else None,
            "alinamayan": alinamayan,
            # Bu bilgisayar dükkânın iş alan bilgisayarı mı (sunucu söyler;
            # eski sunucuda None). İş almayan bilgisayara liste boş gelir.
            "alici": getattr(self.istemci, "alici", None),
            "alici_cihaz": getattr(self.istemci, "alici_cihaz", None),
        }
