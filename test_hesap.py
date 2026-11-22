# -*- coding: utf-8 -*-
"""Para, sayfa ve sütun hesabının otomatik testleri.

Çalıştırma:
    python test_hesap.py
    python -m unittest test_hesap -v

Kural (PLAN.md): para ve baskı ayarı hesaplayan kod testsiz değiştirilmez.
Bu dosya pencere açmaz, dosya okumaz; hızlıdır.
"""

import csv
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sayac
import sayac_gui as sg


FIYATLAR = {
    "tek_yuz": 5.0,
    "cift_yuz": 7.5,
    "tek_yuz_renkli": 30.0,
    "cift_yuz_renkli": 50.0,
    "dosya_tamami_renkli": False,
    "a3_carpani": 2.0,
}

# Sözleşmedeki örnek: 25 sayfa çift yüz, tekler S/B, çiftler renkli.
FIYATLAR_A3 = {
    "tek_yuz": 2.0,
    "tek_yuz_renkli": 10.0,
    "cift_yuz": 3.0,
    "cift_yuz_renkli": 16.0,
    "dosya_tamami_renkli": False,
    "a3_carpani": 2.0,
}


def satir_olustur(sayfa=None, renkli=0, kopya=1, baski="Tek Yüz",
                  notu="", uyari="", renk_modu="", kagit="A4",
                  **ekstra):
    satir = {
        "dosya": "ornek.pdf", "tur": "PDF", "sayfa": sayfa,
        "renkli": renkli, "kopya": kopya, "baski": baski,
        "renk_modu": renk_modu, "kagit": kagit, "kagit_tahmini": False,
        "yuz": 0, "renkli_yuz": 0, "yaprak": 0, "fiyat": 0.0,
        "yontem": "PDF bilgisi", "not": notu, "uyari": uyari,
    }
    satir.update(ekstra)
    return satir


class HesapTestleri(unittest.TestCase):
    """hesapla(): yüz, yaprak ve fiyat."""

    def test_tek_yuz_siyah_beyaz(self):
        s = satir_olustur(sayfa=5, kopya=2)
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["yuz"], 10)
        self.assertEqual(s["yaprak"], 10)
        self.assertAlmostEqual(s["fiyat"], 50.0)

    def test_cift_yuz_yaprak_basina(self):
        # 22 sayfa = 11 yaprak; 11 × 7,50 = 82,50 TL
        s = satir_olustur(sayfa=22, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["yuz"], 22)
        self.assertEqual(s["yaprak"], 11)
        self.assertAlmostEqual(s["fiyat"], 82.5)

    def test_cift_yuz_tek_sayfa(self):
        # Son yaprağın boş yüzü ücretlendirilmez: 1 yüz × 7,50/2
        s = satir_olustur(sayfa=1, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["yaprak"], 1)
        self.assertAlmostEqual(s["fiyat"], 3.75)

    def test_cift_yuz_tek_sayfa_kopyali(self):
        # 3 sayfa, 2 kopya = 4 yaprak; 6 yüz × 3,75 = 22,50 TL
        s = satir_olustur(sayfa=3, kopya=2, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["yaprak"], 4)
        self.assertAlmostEqual(s["fiyat"], 22.5)

    def test_cift_yuz_renkli(self):
        # 22 renkli sayfa çift yüz = 11 yaprak × 50 = 550 TL
        s = satir_olustur(sayfa=22, renkli=22, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["renkli_yuz"], 22)
        self.assertAlmostEqual(s["fiyat"], 550.0)

    def test_cift_yuz_karisik_sayfalar(self):
        # 10 sayfa, 4 renkli: 4×25 + 6×3,75 = 122,50 TL
        s = satir_olustur(sayfa=10, renkli=4, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["yaprak"], 5)
        self.assertAlmostEqual(s["fiyat"], 122.5)

    def test_tek_yuz_karisik_sayfalar(self):
        # 10 sayfa, 4 renkli: 4×30 + 6×5 = 150 TL
        s = satir_olustur(sayfa=10, renkli=4)
        sayac.hesapla(s, FIYATLAR)
        self.assertAlmostEqual(s["fiyat"], 150.0)

    def test_hatali_satir_sifirlanir(self):
        s = satir_olustur(sayfa=None, notu="HATA: örnek")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual((s["yuz"], s["yaprak"], s["fiyat"]), (0, 0, 0))


class A3FiyatTestleri(unittest.TestCase):
    """A3 çarpanı, kopya ve kuruşa yuvarlama (2026-11-17 sözleşmesi)."""

    def _satir(self, **ekstra):
        # 25 sayfa, çift yüz; 2,4,...,24 renkli (12), tekler S/B (13).
        veri = dict(sayfa=25, renkli=12, renk_modu="Renkli",
                    baski="Çift Yüz")
        veri.update(ekstra)
        return satir_olustur(**veri)

    def test_ornek_a4_115_5_a3_231(self):
        a4 = self._satir(kagit="A4")
        a3 = self._satir(kagit="A3")
        sayac.hesapla(a4, FIYATLAR_A3)
        sayac.hesapla(a3, FIYATLAR_A3)
        self.assertAlmostEqual(a4["fiyat"], 115.5)
        self.assertAlmostEqual(a3["fiyat"], 231.0)

    def test_kopya_sayisiyla_carpilir(self):
        s = self._satir(kagit="A3", kopya=2)
        sayac.hesapla(s, FIYATLAR_A3)
        self.assertEqual(s["yuz"], 50)
        self.assertEqual(s["yaprak"], 26)
        self.assertAlmostEqual(s["fiyat"], 462.0)

    def test_yoksa_carpan_iki(self):
        fiyatlar = {k: v for k, v in FIYATLAR_A3.items()
                    if k != "a3_carpani"}
        s = self._satir(kagit="A3")
        sayac.hesapla(s, fiyatlar)
        self.assertAlmostEqual(s["fiyat"], 231.0)

    def test_kurusa_yarim_yukari_yuvarlanir(self):
        fiyatlar = dict(FIYATLAR_A3, tek_yuz=0.005, cift_yuz=0.005,
                        tek_yuz_renkli=0.005, cift_yuz_renkli=0.005)
        s = satir_olustur(sayfa=1, baski="Tek Yüz", kagit="A4")
        sayac.hesapla(s, fiyatlar)
        self.assertEqual(s["fiyat"], 0.01)
        s["kagit"] = "A3"
        sayac.hesapla(s, fiyatlar)
        self.assertEqual(s["fiyat"], 0.01)  # 0,005 × 2 = 0,010

    def test_kasiyer_ozeti_a3_tutarini_gosterir(self):
        s = self._satir(kagit="A3")
        sayac.hesapla(s, FIYATLAR_A3)
        gruplar = sayac.baski_satirlari([s], FIYATLAR_A3)
        metinler = [sayac.baski_satiri_metni(g) for g in gruplar]
        self.assertTrue(all("TL" in m for m in metinler), metinler)
        self.assertAlmostEqual(sum(g["fiyat"] for g in gruplar), 231.0)

    def test_csv_a3_tutarini_gosterir(self):
        s = self._satir(kagit="A3")
        sayac.hesapla(s, FIYATLAR_A3)
        satir = sayac.satir_listeye_cevir(s)
        self.assertEqual(satir[sayac.SUTUNLAR.index("Fiyat")], "231,00")


class RenkModuTestleri(unittest.TestCase):
    """Kullanıcının seçtiği baskı rengi hesaba yansımalı."""

    def test_siyah_beyaz_secimi_renkli_yuzu_sifirlar(self):
        s = satir_olustur(sayfa=10, renkli=4, renk_modu="Siyah-Beyaz")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["renkli_yuz"], 0)
        self.assertAlmostEqual(s["fiyat"], 50.0)  # 10 yüz × 5

    def test_renkli_secimi_karisik_dosyada_yalniz_renkli_sayfalar(self):
        # Varsayılan davranış: yalnızca gerçekten renkli sayfalar renkli
        s = satir_olustur(sayfa=10, renkli=4, renk_modu="Renkli")
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(s["renkli_yuz"], 4)
        self.assertAlmostEqual(s["fiyat"], 4 * 30 + 6 * 5)

    def test_tamami_renkli_ayari_acikken_tum_yuzler_renkli(self):
        fiyatlar = dict(FIYATLAR, dosya_tamami_renkli=True)
        s = satir_olustur(sayfa=10, renkli=4, renk_modu="Renkli")
        sayac.hesapla(s, fiyatlar)
        self.assertEqual(s["renkli_yuz"], 10)
        self.assertAlmostEqual(s["fiyat"], 300.0)  # 10 yüz × 30

    def test_tamami_renkli_ayari_siyah_beyazi_etkilemez(self):
        fiyatlar = dict(FIYATLAR, dosya_tamami_renkli=True)
        s = satir_olustur(sayfa=10, renkli=4, renk_modu="Siyah-Beyaz")
        sayac.hesapla(s, fiyatlar)
        self.assertEqual(s["renkli_yuz"], 0)
        self.assertAlmostEqual(s["fiyat"], 50.0)


class RenkUyarisiTestleri(unittest.TestCase):
    """Renkli seçilip renkli sayfa yoksa kasiyer uyarılmalı."""

    def test_renkli_secili_ama_renkli_sayfa_yok(self):
        s = satir_olustur(sayfa=10, renkli=0, renk_modu="Renkli")
        self.assertIn("renkli sayfa bulunamadı", sayac.renk_uyarisi(s))

    def test_renkli_sayfa_varsa_uyari_yok(self):
        s = satir_olustur(sayfa=10, renkli=3, renk_modu="Renkli")
        self.assertEqual(sayac.renk_uyarisi(s), "")

    def test_siyah_beyazda_uyari_yok(self):
        s = satir_olustur(sayfa=10, renkli=0, renk_modu="Siyah-Beyaz")
        self.assertEqual(sayac.renk_uyarisi(s), "")


class OlcuTestleri(unittest.TestCase):
    """A4/A3 tanıma: yön fark etmez, tanınmayan ölçü None."""

    def test_a4_dikey_ve_yatay(self):
        self.assertEqual(sayac.olcu_siniflandir(595, 842), "A4")
        self.assertEqual(sayac.olcu_siniflandir(842, 595), "A4")

    def test_a3(self):
        self.assertEqual(sayac.olcu_siniflandir(842, 1191), "A3")
        self.assertEqual(sayac.olcu_siniflandir(1191, 842), "A3")

    def test_bilinmeyen_olcu_tahmin_etmez(self):
        self.assertIsNone(sayac.olcu_siniflandir(612, 792))  # Letter
        self.assertIsNone(sayac.olcu_siniflandir(None, 842))


class OlcuKarariTestleri(unittest.TestCase):
    """olcu_karari: sessiz A4 / uyarılı bilinmeyen ölçü."""

    def test_a4_ve_a3_sessiz(self):
        self.assertEqual(sayac.olcu_karari(595, 842), ("A4", False))
        self.assertEqual(sayac.olcu_karari(842, 1191), ("A3", False))

    def test_letter_sessizce_a4(self):
        # 612 × 792 pt (Letter): A4'ten büyük değil, sessizce A4
        self.assertEqual(sayac.olcu_karari(612, 792), ("A4", False))

    def test_16_9_slayt_sessizce_a4(self):
        # 720 × 405 pt (16:9 slayt): A4'ten büyük değil, sessizce A4
        self.assertEqual(sayac.olcu_karari(720, 405), ("A4", False))

    def test_a4ten_belirgin_buyuk_uyarir(self):
        kagit, uyari = sayac.olcu_karari(900, 1300)  # SRA3 benzeri
        self.assertIsNone(kagit)
        self.assertTrue(uyari)


class KagitKarariTestleri(unittest.TestCase):
    """kagit_karari: dosyadan ölçü okuma ve uyarı kararı."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = Path(self.gecici.name)

    def tearDown(self):
        self.gecici.cleanup()

    def _pdf(self, ad, genislik, yukseklik):
        from pypdf import PdfWriter
        yazici = PdfWriter()
        yazici.add_blank_page(width=genislik, height=yukseklik)
        yol = self.klasor / ad
        with open(yol, "wb") as dosya:
            yazici.write(dosya)
        return yol

    def test_letter_pdf_sessizce_a4(self):
        kagit, uyari, _kaynak = sayac.kagit_karari(
            self._pdf("letter.pdf", 612, 792), "PDF")
        self.assertEqual((kagit, uyari), ("A4", False))

    def test_a3_pdf_taninir(self):
        self.assertEqual(sayac.kagit_karari(
            self._pdf("a3.pdf", 842, 1191), "PDF")[0], "A3")

    def test_buyuk_olcu_uyarir(self):
        kagit, uyari, _kaynak = sayac.kagit_karari(
            self._pdf("buyuk.pdf", 900, 1300), "PDF")
        self.assertEqual((kagit, uyari), (None, True))

    def test_bozuk_pdf_sessiz(self):
        bozuk = self.klasor / "bozuk.pdf"
        bozuk.write_bytes(b"PDF degil")
        self.assertEqual(sayac.kagit_karari(bozuk, "PDF")[:2],
                         (None, False))

    def test_word_icin_olcu_okunmaz(self):
        self.assertEqual(
            sayac.kagit_karari(Path("ornek.docx"), "Word")[:2], (None, False))


class KuyrukTestleri(unittest.TestCase):
    """C4: arka plandan gelen tek bir bozuk mesaj pencereyi dondurmamalı."""

    def _sahte_pencere(self, after_hatasi=None):
        import queue
        import tkinter as tk
        import types
        sahte = types.SimpleNamespace(islenen=[], zamanlanan=[], durumlar=[])
        sahte.sonuc_kuyrugu = queue.Queue()

        def after(ms, _geri_cagir):
            if after_hatasi:
                raise tk.TclError("pencere kapandı")
            sahte.zamanlanan.append(ms)

        sahte.kok = types.SimpleNamespace(after=after)
        sahte.durum_degiskeni = types.SimpleNamespace(set=sahte.durumlar.append)

        def isle(tur, veri):
            if tur == "bozuk":
                raise ValueError("bozuk mesaj")
            sahte.islenen.append((tur, veri))

        sahte._mesaji_isle = isle
        sahte._kuyruk_isle = lambda: None
        sahte._kuyruk_hatasi = types.MethodType(
            sg.Uygulama._kuyruk_hatasi, sahte)
        return sahte

    def test_bozuk_mesaj_sonrakileri_durdurmaz(self):
        sahte = self._sahte_pencere()
        sahte.sonuc_kuyrugu.put(("bozuk", None))
        sahte.sonuc_kuyrugu.put(("durum", "merhaba"))
        sg.Uygulama._kuyruk_isle(sahte)
        self.assertEqual(sahte.islenen, [("durum", "merhaba")])
        self.assertTrue(any("bozuk mesaj" in d for d in sahte.durumlar),
                        sahte.durumlar)

    def test_hata_olsa_da_dongu_yeniden_kurulur(self):
        sahte = self._sahte_pencere()
        sahte.sonuc_kuyrugu.put(("bozuk", None))
        sg.Uygulama._kuyruk_isle(sahte)
        self.assertEqual(sahte.zamanlanan, [100])

    def test_pencere_kapandiysa_yeniden_kurma_hatasi_yutulur(self):
        sahte = self._sahte_pencere(after_hatasi=True)
        sahte.sonuc_kuyrugu.put(("durum", "son"))
        sg.Uygulama._kuyruk_isle(sahte)  # hata fırlatmamalı
        self.assertEqual(sahte.islenen, [("durum", "son")])


class QrEngeliTestleri(unittest.TestCase):
    """C1: QR yalnız dükkânın kendi sayfa adresi biliniyorsa basılır."""

    def test_adres_varsa_engel_yok(self):
        self.assertEqual(
            sg.qr_engeli("https://copyg.tech/d/abcd1234", True), "")

    def test_giris_yoksa_giris_istenir(self):
        metin = sg.qr_engeli(None, False)
        self.assertIn("giriş", metin.lower())

    def test_giris_var_adres_yoksa_panel_onerilir(self):
        metin = sg.qr_engeli(None, True)
        self.assertIn("panel", metin.lower())
        self.assertNotIn("giriş yapın", metin.lower())


class SilmeUyarisiTestleri(unittest.TestCase):
    """C5: basılmamış site işi silinmeden önce ayrıca sorulur."""

    def _satir(self, **alanlar):
        satir = {"sira": "", "dosya": "a.pdf", "sunucu_id": "",
                 "basildi": False, "durum": ""}
        satir.update(alanlar)
        return satir

    def test_basilmamis_site_isi_uyarilir(self):
        satirlar = [
            self._satir(sira=4, sunucu_id="x" * 32, durum="Yeni"),
            self._satir(sira=5, sunucu_id="y" * 32, durum="Basıldı",
                        basildi=True),
            self._satir(dosya="elle.pdf"),
            self._satir(sira=6, sunucu_id="z" * 32,
                        durum="Sunucudan alınamadı"),
        ]
        metin = sg.silme_uyarisi(satirlar)
        self.assertIn("1 iş", metin)
        self.assertIn("4", metin)
        self.assertIn("silinenler", metin)

    def test_uyari_gerekmiyorsa_bos(self):
        satirlar = [self._satir(dosya="elle.pdf"),
                    self._satir(sira=5, sunucu_id="y" * 32, basildi=True)]
        self.assertEqual(sg.silme_uyarisi(satirlar), "")


class EtiketTestleri(unittest.TestCase):
    """satir_etiketleri: 'basildi' rengi Uygula/Yenile sonrası korunur."""

    def test_basildi_etiketi_korunur(self):
        s = satir_olustur(sayfa=2, basildi=True)
        self.assertIn("basildi", sg.satir_etiketleri(s))

    def test_hata_basildidan_once_gelir(self):
        s = satir_olustur(sayfa=None, notu="HATA: bozuk", basildi=True)
        self.assertEqual(sg.satir_etiketleri(s), ["basildi", "hata"])

    def test_normal_satir_etiketsiz(self):
        s = satir_olustur(sayfa=2)
        self.assertEqual(sg.satir_etiketleri(s), [])


class SaydamlikTestleri(unittest.TestCase):
    """Saydam PNG siyah değil, beyaz kâğıt sayılmalı (baskı ve renk)."""

    def test_saydam_png_beyaz_zeminde(self):
        from PIL import Image
        resim = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        rgb = sayac.beyaz_zemine_oturt(resim)
        self.assertEqual(rgb.mode, "RGB")
        self.assertEqual(rgb.getpixel((0, 0)), (255, 255, 255))

    def test_saydam_png_siyah_beyaz_sayilir(self):
        from PIL import Image
        resim = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        self.assertFalse(sayac.resim_renkli_mi(resim))

    def test_saydam_kirmizi_nokta_renkli_sayilir(self):
        from PIL import Image
        resim = Image.new("RGBA", (10, 10), (255, 0, 0, 255))
        self.assertTrue(sayac.resim_renkli_mi(resim))


NODE = os.environ.get("COPYG_NODE") or shutil.which("node")
FIYAT_JS = Path(__file__).resolve().parent / "sunucu" / "site" / "fiyat.js"


class KucukRenkKuraliTestleri(unittest.TestCase):
    """Karar S2: renkli piksellerin oranı binde 5'i (%0,5) geçmeyen sayfa
    siyah-beyaz sayılır (ör. kırmızı sayfa numarası, bir iki renkli harf).
    Program (sayac) ve müşteri sayfası (site/fiyat.js) aynı kuralı kullanır.
    """

    @staticmethod
    def _resim(genislik, yukseklik, renkli_piksel, renk=(220, 0, 0)):
        from PIL import Image
        resim = Image.new("RGB", (genislik, yukseklik), (255, 255, 255))
        for i in range(renkli_piksel):
            resim.putpixel((i % genislik, i // genislik), renk)
        return resim

    def test_sinir_binde_bes(self):
        # 200x100 = 20000 piksel; binde 5 = 100 piksel. Tam sınır renkli değil.
        self.assertFalse(sayac.resim_renkli_mi(self._resim(200, 100, 0)))
        self.assertFalse(sayac.resim_renkli_mi(self._resim(200, 100, 100)))
        self.assertTrue(sayac.resim_renkli_mi(self._resim(200, 100, 101)))

    def _metin_sayfasi(self):
        """A4 sayfa, programın tarama ölçeğinde (36 dpi): 298x421, siyah metin."""
        from PIL import Image, ImageDraw
        sayfa = Image.new("RGB", (298, 421), "white")
        ciz = ImageDraw.Draw(sayfa)
        for satir in range(30):
            ciz.rectangle((20, 20 + satir * 12, 270, 25 + satir * 12),
                          fill="black")
        return sayfa, ciz

    def test_kirmizi_sayfa_numarasi_siyah_beyaz(self):
        sayfa, ciz = self._metin_sayfasi()
        ciz.rectangle((140, 400, 159, 409), fill=(200, 0, 0))  # 200 piksel
        self.assertFalse(sayac.resim_renkli_mi(sayfa))

    def test_renkli_baslik_renkli(self):
        sayfa, ciz = self._metin_sayfasi()
        ciz.rectangle((20, 4, 269, 15), fill=(0, 60, 200))   # 3000 piksel
        self.assertTrue(sayac.resim_renkli_mi(sayfa))

    def test_soluk_renk_ve_gri_sayilmaz(self):
        from PIL import Image
        soluk = Image.new("RGB", (50, 50), (230, 245, 255))  # en büyük fark 13
        self.assertFalse(sayac.resim_renkli_mi(soluk))
        gri = Image.new("RGB", (256, 4))
        gri.putdata([(v, v, v) for v in range(256)] * 4)
        self.assertFalse(sayac.resim_renkli_mi(gri))

    @unittest.skipUnless(importlib.util.find_spec("pypdfium2"),
                         "pypdfium2 yok")
    def test_pdf_sayfalari_ayni_kuralla(self):
        from PIL import Image, ImageDraw
        # 595x842 nokta, 72 dpi = A4. 1. sayfa: küçük kırmızı numara;
        # 2. sayfa: büyük renkli alan; 3. sayfa: yalnız siyah.
        sayfalar = []
        for kare in ((280, 800, 299, 815), (100, 100, 400, 400), None):
            sayfa = Image.new("RGB", (595, 842), "white")
            ciz = ImageDraw.Draw(sayfa)
            ciz.rectangle((50, 50, 545, 60), fill="black")
            if kare:
                ciz.rectangle(kare, fill=(210, 0, 0))
            sayfalar.append(sayfa)
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "uc_sayfa.pdf"
            sayfalar[0].save(yol, "PDF", resolution=72, save_all=True,
                             append_images=sayfalar[1:])
            self.assertEqual(sayac.pdf_renkli_say(yol), (1, None))

    @unittest.skipUnless(NODE, "node yok: JS eşitliği denetlenemedi")
    def test_site_ile_ayni_karar(self):
        """site/fiyat.js pikselRenkliMi = sayac.resim_renkli_mi (sınır çevresi)."""
        from PIL import Image
        rastgele = random.Random(11)
        olcular = [(40, 25, 5), (40, 25, 6), (40, 25, 4), (200, 100, 100),
                   (200, 100, 101)]
        for _ in range(60):
            g, y = rastgele.randrange(8, 70), rastgele.randrange(8, 70)
            olcular.append((g, y, max(0, g * y * 5 // 1000
                                      + rastgele.randrange(-2, 3))))
        resimler, beklenen = [], []
        for g, y, guclu in olcular:
            pikseller = []
            for _ in range(g * y):
                v = rastgele.randrange(256)
                if rastgele.random() < 0.05:   # eşik çevresi: 19..22 fark
                    d = rastgele.choice((19, 20, 21, 22))
                    pikseller.append((min(255, v + d), v, v))
                else:
                    pikseller.append((v, v, v))
            for i in rastgele.sample(range(g * y), min(guclu, g * y)):
                pikseller[i] = (220, rastgele.randrange(60), 30)
            resim = Image.new("RGB", (g, y))
            resim.putdata(pikseller)
            beklenen.append(sayac.resim_renkli_mi(resim))
            resimler.append([k for p in pikseller for k in (*p, 255)])
        betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                 "require('fs').readFileSync(0,'utf8'));console.log("
                 "JSON.stringify(d.map((v)=>F.pikselRenkliMi(v))));")
        cikti = subprocess.run([NODE, "-e", betik, str(FIYAT_JS)],
                               input=json.dumps(resimler),
                               capture_output=True, text=True,
                               check=True).stdout
        self.assertEqual(json.loads(cikti), beklenen)
        self.assertTrue(any(beklenen) and not all(beklenen))


class SeciliToplamTestleri(unittest.TestCase):
    """D2: kasaya gidecek seçili işlerin toplamı."""

    def _iki_satir(self):
        a = satir_olustur(sayfa=10)                          # 10 yüz, 50 TL
        b = satir_olustur(sayfa=4, baski="Çift Yüz", kopya=2)  # 8 yüz, 4 yaprak
        for s in (a, b):
            sayac.hesapla(s, FIYATLAR)
        return a, b

    def test_iki_normal_satir(self):
        a, b = self._iki_satir()
        toplam = sayac.secili_toplam([a, b])
        self.assertEqual(toplam, {
            "dosya": 2, "yuz": 18, "yaprak": 14, "fiyat": 80.0})
        self.assertEqual(a["fiyat"] + b["fiyat"], 80.0)

    def test_katilmayan_satirlar(self):
        a, b = self._iki_satir()
        disarida = [
            dict(b, basilamaz="Word çevirici yok"),
            dict(b, **{"not": "HATA: bozuk"}),
            dict(b, **{"not": "desteklenmiyor"}),
            dict(b, sayfa=None),
        ]
        for satir in disarida:
            with self.subTest(satir=satir.get("not") or satir.get("basilamaz")
                              or "sayılıyor"):
                self.assertEqual(sayac.secili_toplam([a, satir]), {
                    "dosya": 1, "yuz": 10, "yaprak": 10, "fiyat": 50.0})

    def test_bos_liste(self):
        self.assertEqual(sayac.secili_toplam([]), {
            "dosya": 0, "yuz": 0, "yaprak": 0, "fiyat": 0.0})

    def test_kurusa_yuvarlanir(self):
        a, b = self._iki_satir()
        a["fiyat"], b["fiyat"] = 0.1, 0.2
        self.assertEqual(sayac.secili_toplam([a, b])["fiyat"], 0.3)

class KapanisTestleri(unittest.TestCase):
    """D6: yazdırma sürerken pencere kapatılırsa sorulur."""

    def test_yazdirma_surerken_sorulur(self):
        soru = sg.kapanis_uyarisi(True)
        self.assertTrue(soru)
        self.assertIn("yazdırma", soru.lower())

    def test_yazdirma_yokken_sorulmaz(self):
        self.assertEqual(sg.kapanis_uyarisi(False), "")

class BaskiSatirlariTestleri(unittest.TestCase):
    """Kasiyer özeti: seçenek seçenek yüz/yaprak sayısı."""

    def test_tek_yuz_yuz_basina(self):
        s = satir_olustur(sayfa=10, renkli=4)
        sayac.hesapla(s, FIYATLAR)
        gruplar = sayac.baski_satirlari([s])
        metinler = [sayac.baski_satiri_metni(g) for g in gruplar]
        self.assertEqual(metinler, [
            "A4 · siyah-beyaz · tek yüz — 6 yüz",
            "A4 · renkli · tek yüz — 4 yüz",
        ])

    def test_cift_yuz_yaprak_basina_ve_yarim(self):
        s = satir_olustur(sayfa=21, renkli=21, baski="Çift Yüz")
        sayac.hesapla(s, FIYATLAR)
        gruplar = sayac.baski_satirlari([s])
        self.assertEqual(len(gruplar), 1)
        self.assertEqual(gruplar[0]["birim"], "yaprak")
        self.assertEqual(sayac.sayi_metni(gruplar[0]["sayi"]), "10,5")

    def test_basildi_ve_hatali_katilmaz(self):
        hatali = satir_olustur(sayfa=None, notu="HATA: bozuk")
        basilamaz = satir_olustur(sayfa=5, basilamaz="dönüştürücü yok")
        sayac.hesapla(basilamaz, FIYATLAR)
        self.assertEqual(sayac.baski_satirlari([hatali, basilamaz]), [])

    def test_basildi_satir_ozetten_dusmez(self):
        s = satir_olustur(sayfa=3, basildi=True)
        sayac.hesapla(s, FIYATLAR)
        self.assertEqual(len(sayac.baski_satirlari([s])), 1)


class AyarlarTestleri(unittest.TestCase):
    """ayarlar_yukle(): eksik dosya oluşturur, bozuk değerde varsayılan."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.eski_yol = sayac.AYAR_DOSYASI
        sayac.AYAR_DOSYASI = Path(self.gecici.name) / "ayarlar.json"

    def tearDown(self):
        sayac.AYAR_DOSYASI = self.eski_yol
        self.gecici.cleanup()

    def test_dosya_yoksa_olusturur(self):
        uyarilar = []
        ayarlar = sayac.ayarlar_yukle(uyarilar)
        self.assertTrue(sayac.AYAR_DOSYASI.exists())
        self.assertEqual(ayarlar["sunucu_adresi"],
                         sayac.VARSAYILAN_SUNUCU_ADRESI)
        self.assertTrue(uyarilar)

    def test_gecerli_dosya(self):
        sayac.AYAR_DOSYASI.write_text(json.dumps({
            "renkli_yazici": "Renkli Yazıcı",
            "siyah_beyaz_yazici": "Siyah Yazıcı",
            "sunucu_adresi": "http://127.0.0.1:9000",
            "sunucu_anahtari": "abc",
        }), encoding="utf-8")
        uyarilar = []
        ayarlar = sayac.ayarlar_yukle(uyarilar)
        self.assertEqual(uyarilar, [])
        self.assertEqual(ayarlar["renkli_yazici"], "Renkli Yazıcı")
        self.assertEqual(ayarlar["sunucu_anahtari"], "abc")

    def test_eski_hizmet_anahtarlari_yeni_adlara_tasinir(self):
        sayac.AYAR_DOSYASI.write_text(json.dumps({
            "hizmetler": {"renkli": True, "siyah_beyaz": True,
                          "cift_yuz": True, "a3": True},
        }), encoding="utf-8")
        uyarilar = []
        hizmetler = sayac.ayarlar_yukle(uyarilar)["hizmetler"]
        self.assertTrue(hizmetler["sb"])
        self.assertTrue(hizmetler["cift"])
        self.assertTrue(hizmetler["A3"])
        self.assertTrue(hizmetler["renkli"])
        self.assertTrue(hizmetler["tek"])
        self.assertTrue(hizmetler["foto"])
        self.assertEqual(set(hizmetler), set(sayac.HIZMET_ANAHTARLARI))

    def test_bozuk_json_varsayilana_doner(self):
        sayac.AYAR_DOSYASI.write_text("{bozuk", encoding="utf-8")
        uyarilar = []
        ayarlar = sayac.ayarlar_yukle(uyarilar)
        self.assertTrue(uyarilar)
        self.assertEqual(ayarlar, sayac.varsayilan_ayarlar())

    def test_metin_olmayan_deger_uyarir(self):
        sayac.AYAR_DOSYASI.write_text(json.dumps({
            "renkli_yazici": 5, "siyah_beyaz_yazici": "",
            "sunucu_adresi": "", "sunucu_anahtari": "",
        }), encoding="utf-8")
        uyarilar = []
        ayarlar = sayac.ayarlar_yukle(uyarilar)
        self.assertEqual(ayarlar["renkli_yazici"], "")
        self.assertTrue(any("renkli_yazici" in u for u in uyarilar))

    def test_yoklama_suresi_denetlenir(self):
        sayac.AYAR_DOSYASI.write_text(json.dumps({
            "sunucu_yoklama_saniye": 10}), encoding="utf-8")
        self.assertEqual(sayac.ayarlar_yukle([])["sunucu_yoklama_saniye"], 10)

        for bozuk in (0, 61, "çok", True, 2.5):
            sayac.AYAR_DOSYASI.write_text(json.dumps({
                "sunucu_yoklama_saniye": bozuk}), encoding="utf-8")
            uyarilar = []
            ayarlar = sayac.ayarlar_yukle(uyarilar)
            self.assertEqual(ayarlar["sunucu_yoklama_saniye"],
                             sayac.VARSAYILAN_YOKLAMA_SANIYE, bozuk)
            self.assertTrue(any("sunucu_yoklama_saniye" in u
                                for u in uyarilar), bozuk)


class OzetTestleri(unittest.TestCase):
    """baski_ozeti: kasiyer için yüz/yaprak/A4-A3 sayıları."""

    def test_ozet(self):
        s1 = satir_olustur(sayfa=10, renkli=4, renk_modu="Renkli", kagit="A4")
        s2 = satir_olustur(sayfa=21, baski="Çift Yüz",
                           renk_modu="Siyah-Beyaz", kagit="A3")
        for s in (s1, s2):
            sayac.hesapla(s, FIYATLAR)
        ozet = sayac.baski_ozeti([s1, s2])
        self.assertEqual(ozet["dosya"], 2)
        self.assertEqual(ozet["yuz"], 31)
        self.assertEqual(ozet["renkli_yuz"], 4)
        self.assertEqual(ozet["siyah_yuz"], 27)
        self.assertEqual(ozet["yaprak"], 10 + 11)
        self.assertEqual((ozet["a4"], ozet["a3"]), (1, 1))

    def test_hatali_ve_desteklenmeyen_katilmaz(self):
        hatali = satir_olustur(sayfa=None, notu="HATA: bozuk")
        destek = sg.yeni_satir(Path("olmayan.xyz"))
        ozet = sayac.baski_ozeti([hatali, destek])
        self.assertEqual(ozet["dosya"], 0)
        self.assertEqual(ozet["yuz"], 0)


class TabloTestleri(unittest.TestCase):
    """Tablo/CSV satırlarında sütun sayısı ve not birleştirme."""

    def test_her_durumda_onbes_sutun(self):
        haller = [
            satir_olustur(sayfa=3),
            satir_olustur(sayfa=None, notu="HATA: bozuk"),
            satir_olustur(sayfa=None, notu="TAHMİNİ"),
            satir_olustur(sayfa=None, notu="desteklenmiyor"),
            sg.yeni_satir(Path("olmayan.xyz")),
            sg.yeni_satir(Path("olmayan.pdf")),
        ]
        for s in haller:
            with self.subTest(not_=s["not"], sayfa=s["sayfa"]):
                degerler = sg.satir_degerleri(s)
                self.assertEqual(len(degerler), len(sayac.SUTUNLAR))

    def test_desteklenmiyor_sutunlari_kaymaz(self):
        s = sg.yeni_satir(Path("olmayan.xyz"))
        degerler = sg.satir_degerleri(s)
        self.assertEqual(degerler[0], "-")       # Sıra (yerel dosya)
        self.assertEqual(degerler[1], "-")       # Durum (yerel dosya)
        self.assertEqual(degerler[2], "olmayan.xyz")
        self.assertEqual(degerler[3], "-")       # Tür
        self.assertEqual(degerler[12], "0,00")   # Fiyat
        self.assertEqual(degerler[14], "desteklenmiyor")  # Not

    def test_not_ve_uyari_birlikte(self):
        s = satir_olustur(sayfa=2, notu="TAHMİNİ", uyari="renk kontrolü yok")
        metin = sayac.not_metni(s)
        self.assertIn("TAHMİNİ", metin)
        self.assertIn("UYARI: renk kontrolü yok", metin)
        self.assertEqual(len(sg.satir_degerleri(s)), len(sayac.SUTUNLAR))

    def test_basildi_notta_gorunur(self):
        s = satir_olustur(sayfa=2, basildi=True)
        self.assertIn("BASILDI", sayac.not_metni(s))

    def test_basilamaz_notta_gorunur(self):
        s = satir_olustur(sayfa=2, basilamaz="çevirici yok")
        self.assertIn("BASILAMAZ: çevirici yok", sayac.not_metni(s))

    def test_para_bicimi(self):
        self.assertEqual(sayac.para(1234.5), "1.234,50")
        self.assertEqual(sayac.para(0), "0,00")


class FiyatDosyasiTestleri(unittest.TestCase):
    """fiyatlar_yukle(): bozuk/eksik dosya sessiz kalmamalı."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.eski_yol = sayac.FIYAT_DOSYASI
        sayac.FIYAT_DOSYASI = Path(self.gecici.name) / "fiyatlar.json"

    def tearDown(self):
        sayac.FIYAT_DOSYASI = self.eski_yol
        self.gecici.cleanup()

    def _yaz(self, icerik):
        if isinstance(icerik, dict):
            icerik = json.dumps(icerik)
        sayac.FIYAT_DOSYASI.write_text(icerik, encoding="utf-8")

    def test_gecerli_dosya(self):
        self._yaz(FIYATLAR)
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertEqual(uyarilar, [])
        self.assertEqual(fiyatlar, FIYATLAR)

    def test_bozuk_json_uyari_verir(self):
        self._yaz("{bozuk")
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertTrue(uyarilar)
        self.assertEqual(fiyatlar, sayac.sifir_fiyatlar())

    def test_eksik_anahtar_uyari_verir(self):
        self._yaz({"tek_yuz": 5})
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertEqual(fiyatlar["tek_yuz"], 5.0)
        self.assertEqual(fiyatlar["cift_yuz"], 0.0)
        self.assertTrue(any("cift_yuz" in u for u in uyarilar))

    def test_virgullu_sayi_uyari_verir(self):
        self._yaz({"tek_yuz": "5,00", "cift_yuz": 7.5,
                   "tek_yuz_renkli": 30, "cift_yuz_renkli": 50})
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertEqual(fiyatlar["tek_yuz"], 0.0)
        self.assertTrue(any("tek_yuz" in u for u in uyarilar))

    def test_a3_carpani_yoksa_iki(self):
        self._yaz({k: v for k, v in FIYATLAR.items()
                   if k != "a3_carpani"})
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertEqual(fiyatlar["a3_carpani"],
                         sayac.VARSAYILAN_A3_CARPANI)
        self.assertFalse(any("a3_carpani" in u for u in uyarilar))

    def test_a3_carpani_sifir_veya_negatif_reddedilir(self):
        for bozuk in (0, -1, -2.5, "iki", True, float("nan")):
            veri = dict(FIYATLAR)
            veri["a3_carpani"] = bozuk
            self._yaz(veri)
            uyarilar = []
            fiyatlar = sayac.fiyatlar_yukle(uyarilar)
            self.assertEqual(fiyatlar["a3_carpani"],
                             sayac.VARSAYILAN_A3_CARPANI, bozuk)
            self.assertTrue(any("a3_carpani" in u for u in uyarilar), bozuk)

    def test_dosya_yoksa_olusturur_ve_uyarir(self):
        uyarilar = []
        fiyatlar = sayac.fiyatlar_yukle(uyarilar)
        self.assertTrue(sayac.FIYAT_DOSYASI.exists())
        self.assertEqual(fiyatlar, sayac.sifir_fiyatlar())
        self.assertTrue(uyarilar)


class CsvTestleri(unittest.TestCase):
    """csv_kaydet(): başarı ve hata yolu."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = Path(self.gecici.name)

    def tearDown(self):
        self.gecici.cleanup()

    def test_csv_yazilir(self):
        satirlar = [satir_olustur(sayfa=2), sg.yeni_satir(Path("x.xyz"))]
        yol = self.klasor / "sonuc.csv"
        self.assertTrue(sayac.csv_kaydet(satirlar, yol))
        with open(yol, encoding="utf-8-sig", newline="") as dosya:
            satirlar_csv = list(csv.reader(dosya, delimiter=";"))
        self.assertEqual(satirlar_csv[0], sayac.SUTUNLAR)
        for satir in satirlar_csv[1:]:
            self.assertEqual(len(satir), len(sayac.SUTUNLAR))

    def test_yazilamayan_csv_false_doner(self):
        # Klasörü dosya gibi açmaya çalışmak OSError üretir
        self.assertFalse(sayac.csv_kaydet([], self.klasor))


if __name__ == "__main__":
    unittest.main(verbosity=2)
