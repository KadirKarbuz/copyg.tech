# -*- coding: utf-8 -*-
"""Yazdırma hazırlığının otomatik testleri.

Yazıcıya gerçekten göndermez; yalnızca ayar metni, yazıcı listesi ve
PDF'e çevirme gibi test edilebilir parçaları dener.

Çalıştırma:
    python -m unittest test_yazdir -v
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yazdir


class AyarMetniTestleri(unittest.TestCase):
    """Satır ayarları SumatraPDF'in -print-settings metnine doğru çevrilmeli."""

    def test_tek_yuz_siyah_beyaz_a4(self):
        satir = {"baski": "Tek Yüz", "renk_modu": "Siyah-Beyaz",
                 "kagit": "A4", "kopya": 1}
        # 1 kopya da açıkça gider (C2): "1x"
        self.assertEqual(yazdir.sumatra_ayarlari(satir),
                         "simplex,fit,monochrome,paper=A4,1x")

    def test_cift_yuz_renkli_a3_uc_kopya(self):
        satir = {"baski": "Çift Yüz", "renk_modu": "Renkli",
                 "kagit": "A3", "kopya": 3}
        self.assertEqual(yazdir.sumatra_ayarlari(satir),
                         "duplexlong,fit,color,paper=A3,3x,collate")

    def test_tek_kopyada_collate_yok(self):
        satir = {"baski": "Çift Yüz", "renk_modu": "Siyah-Beyaz",
                 "kagit": "A4", "kopya": 1}
        self.assertNotIn("collate", yazdir.sumatra_ayarlari(satir))

    def test_tek_kopyada_da_kopya_sayisi_gider(self):
        # SumatraPDF, komutta kopya yoksa PDF'in kendi baskı tercihindeki
        # (/ViewerPreferences NumCopies) ya da sürücünün varsayılan kopya
        # sayısını kullanır. 1 kopya da açıkça "1x" olarak gitmeli.
        satir = {"baski": "Tek Yüz", "renk_modu": "Siyah-Beyaz",
                 "kagit": "A4", "kopya": 1}
        parcalar = yazdir.sumatra_ayarlari(satir).split(",")
        self.assertIn("1x", parcalar)

    def test_gecersiz_kopya_bir_sayilir(self):
        for kopya in (0, -3, None, "abc", ""):
            with self.subTest(kopya=kopya):
                satir = {"baski": "Tek Yüz", "renk_modu": "Siyah-Beyaz",
                         "kagit": "A4", "kopya": kopya}
                parcalar = yazdir.sumatra_ayarlari(satir).split(",")
                self.assertIn("1x", parcalar)
                self.assertNotIn("collate", parcalar)

    def test_yatay_cift_yuz_kisa_kenardan(self):
        # Yatay sayfada arka yüz baş aşağı çıkmasın: duplexshort
        satir = {"baski": "Çift Yüz", "renk_modu": "Siyah-Beyaz",
                 "kagit": "A4", "kopya": 1}
        ayar = yazdir.sumatra_ayarlari(satir, yatay=True)
        self.assertTrue(ayar.startswith("duplexshort,fit,"))

    def test_eksik_kagit_a4_varsayilir(self):
        satir = {"baski": "Tek Yüz", "renk_modu": "Renkli", "kopya": 1}
        self.assertIn("paper=A4", yazdir.sumatra_ayarlari(satir))


class SanalYaziciTestleri(unittest.TestCase):
    """Kâğıda basmayan (dosyaya kaydeden) yazıcılar baştan söylenir."""

    def test_sanal_yazicilar(self):
        for ad in ("Microsoft Print to PDF", "Microsoft XPS Document Writer",
                   "OneNote (Desktop)", "OneNote for Windows 10", "Fax",
                   "Adobe PDF", "PDF24"):
            self.assertTrue(yazdir.sanal_yazici_mi(ad), ad)
        for ad in ("KONICA MINOLTA bizhub C750i PCL", "Konica BW",
                   "HP LaserJet", "", None):
            self.assertFalse(yazdir.sanal_yazici_mi(ad), ad)

    def test_sumatra_ic_kayitlari_hata_metnine_girmez(self):
        cikti = ("ParseFlags: argName: '-print-to', arg: 33\n"
                 "ParseFlags: argName: '-silent', arg: 1\n")
        self.assertEqual(yazdir.sumatra_hata_metni(cikti), "")
        self.assertEqual(yazdir.sumatra_hata_metni(
            cikti + "printer not found"), "printer not found")


class BaskiReddiTestleri(unittest.TestCase):
    """SumatraPDF yoksa baskı yapılmamalı (ayarlar garanti edilemez)."""

    def test_sumatra_yoksa_basmaz(self):
        satir = {"baski": "Tek Yüz", "renk_modu": "Siyah-Beyaz",
                 "kagit": "A4", "kopya": 1}
        basarili, mesaj, zorlandi = yazdir.pdf_yazdir(
            "olmayan.pdf", "Microsoft Print to PDF", satir,
            sumatra_yolu="")
        self.assertFalse(basarili)
        self.assertIn("SumatraPDF bulunamadı", mesaj)
        self.assertFalse(zorlandi)


class YaziciListesiTestleri(unittest.TestCase):
    def test_baslik_ve_bosluklar_temizlenir(self):
        metin = "Name\n\nMicrosoft Print to PDF\n  OneNote   \n"
        self.assertEqual(yazdir.yazicilari_ayikla(metin),
                         ["Microsoft Print to PDF", "OneNote"])

    def test_tekrarlar_atilir(self):
        self.assertEqual(yazdir.yazicilari_ayikla("A\nA\nB"),
                         ["A", "B"])

    def test_bos_cikti(self):
        self.assertEqual(yazdir.yazicilari_ayikla(None), [])


class CevirmeTestleri(unittest.TestCase):
    """Baskı hep PDF'ten yapılır: PDF aynen döner, resim PDF'e çevrilir."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = Path(self.gecici.name)

    # D5: LibreOffice'in geçici çıktı klasörü her durumda silinir.
    def _libreoffice_dene(self, basarili):
        gecici = self.klasor / "sayac_cevir_deneme"
        gecici.mkdir()
        docx = self.klasor / "odev.docx"
        docx.write_bytes(b"PK\x03\x04")
        hedef = self.klasor / "odev.pdf"

        def sahte_run(komut, **_):
            if basarili:
                cikis = Path(komut[komut.index("--outdir") + 1])
                (cikis / (Path(komut[-1]).stem + ".pdf")).write_bytes(
                    b"%PDF-1.4\n")
            return subprocess.CompletedProcess(komut, 0 if basarili else 1,
                                               b"", b"")

        with mock.patch.object(yazdir.tempfile, "mkdtemp",
                               return_value=str(gecici)), \
                mock.patch.object(yazdir.subprocess, "run", sahte_run):
            if basarili:
                yazdir._libreoffice_ile_pdf(docx, hedef, "soffice")
            else:
                with self.assertRaises(yazdir.YazdirmaHatasi):
                    yazdir._libreoffice_ile_pdf(docx, hedef, "soffice")
        return gecici, hedef

    def test_libreoffice_gecici_klasor_silinir(self):
        gecici, hedef = self._libreoffice_dene(True)
        self.assertTrue(hedef.is_file())
        self.assertFalse(gecici.exists())

    def test_libreoffice_basarisizsa_da_gecici_klasor_silinir(self):
        gecici, hedef = self._libreoffice_dene(False)
        self.assertFalse(hedef.exists())
        self.assertFalse(gecici.exists())

    def tearDown(self):
        self.gecici.cleanup()

    def test_pdf_aynen_doner(self):
        pdf = self.klasor / "ornek.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        self.assertEqual(yazdir.pdfe_cevir(pdf, self.klasor), pdf)

    def test_resim_pdfe_cevrilir(self):
        from PIL import Image
        from pypdf import PdfReader

        resim = self.klasor / "sayfa.png"
        Image.new("RGB", (40, 30), "white").save(resim)
        cikan = yazdir.pdfe_cevir(resim, self.klasor)
        self.assertEqual(cikan.suffix.lower(), ".pdf")
        self.assertEqual(len(PdfReader(str(cikan)).pages), 1)

    def _bos_pdf(self, ad, genislik, yukseklik):
        from pypdf import PdfWriter
        yazici = PdfWriter()
        yazici.add_blank_page(width=genislik, height=yukseklik)
        yol = self.klasor / ad
        with open(yol, "wb") as dosya:
            yazici.write(dosya)
        return yol

    def test_yatay_pdf_taninir(self):
        self.assertTrue(yazdir.sayfa_yonu(
            self._bos_pdf("yatay.pdf", 842, 595)))

    def test_dikey_pdf_yatay_sayilmaz(self):
        self.assertFalse(yazdir.sayfa_yonu(
            self._bos_pdf("dikey.pdf", 595, 842)))

    def test_rotate_90_yonu_degistirir(self):
        # Dikey sayfa /Rotate 90 ile yatay basılır; yön kararı bunu bilmeli
        from pypdf import PdfReader, PdfWriter
        pdf = self._bos_pdf("dondurulmus.pdf", 595, 842)
        okuyucu = PdfReader(str(pdf))
        okuyucu.pages[0].rotate(90)
        yazici = PdfWriter()
        yazici.append(okuyucu)
        with open(pdf, "wb") as dosya:
            yazici.write(dosya)
        self.assertTrue(yazdir.sayfa_yonu(pdf))

    def test_saydam_png_beyaz_basilir(self):
        # Saydam alan siyaha dönmemeli
        from PIL import Image
        import pypdfium2 as pdfium

        resim = self.klasor / "saydam.png"
        Image.new("RGBA", (60, 60), (0, 0, 0, 0)).save(resim)
        cikan = yazdir.pdfe_cevir(resim, self.klasor)
        belge = pdfium.PdfDocument(str(cikan))
        kare = belge[0].render(scale=1).to_pil()
        self.assertGreaterEqual(min(kare.getpixel((1, 1))), 240)
        belge.close()

    def test_bozuk_pdf_yon_tahmin_etmez(self):
        bozuk = self.klasor / "bozuk.pdf"
        bozuk.write_bytes(b"PDF degil")
        self.assertFalse(yazdir.sayfa_yonu(bozuk))

    def test_cok_sayfali_tiff_tum_kareler(self):
        from PIL import Image
        from pypdf import PdfReader

        kareler = [Image.new("RGB", (20, 20), renk)
                   for renk in ("white", "black", "red")]
        tif = self.klasor / "cok.tif"
        kareler[0].save(tif, save_all=True, append_images=kareler[1:])
        cikan = yazdir.pdfe_cevir(tif, self.klasor)
        self.assertEqual(len(PdfReader(str(cikan)).pages), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
