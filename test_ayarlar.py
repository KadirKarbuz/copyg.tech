# -*- coding: utf-8 -*-
"""Ayarların doğrulanması, atomik yazılması ve araç sırası testleri."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import ayar_yonetimi
import sayac
import yazdir


class GeciciDosyaTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = Path(self.gecici.name)
        self.ayar_yolu = self.klasor / "ayarlar.json"
        self.fiyat_yolu = self.klasor / "fiyatlar.json"
        self.depo = ayar_yonetimi.AyarlarDeposu(self.ayar_yolu, self.fiyat_yolu)

    def tearDown(self):
        self.gecici.cleanup()


class SayiCozmeTestleri(unittest.TestCase):
    def test_turkce_ve_noktali_ondalik(self):
        self.assertEqual(ayar_yonetimi.fiyat_coz("1,50"), 1.5)
        self.assertEqual(ayar_yonetimi.fiyat_coz(" 2.25 "), 2.25)
        self.assertEqual(ayar_yonetimi.fiyat_coz("3"), 3.0)

    def test_bos_ve_negatif_reddedilir(self):
        for metin in ("", "   ", "-0,01", "-5"):
            with self.assertRaises(ValueError, msg=metin):
                ayar_yonetimi.fiyat_coz(metin)

    def test_sayi_olmayan_ve_sonsuz_reddedilir(self):
        for metin in ("abc", "nan", "inf", "1e999"):
            with self.assertRaises(ValueError, msg=metin):
                ayar_yonetimi.fiyat_coz(metin)

    def test_ornek_hesap(self):
        fiyatlar = {"cift_yuz": 2.0, "cift_yuz_renkli": 5.0,
                    "tek_yuz": 1.0, "tek_yuz_renkli": 3.0}
        # 12 renkli yüz × 5/2 + 13 siyah yüz × 2/2 = 30 + 13
        self.assertAlmostEqual(ayar_yonetimi.ornek_fiyat(fiyatlar), 43.0)


class FiyatKaydetmeTestleri(GeciciDosyaTesti):
    def test_yazar_ve_bilinmeyen_anahtari_korur(self):
        self.fiyat_yolu.write_text(json.dumps({
            "_aciklama": "elle yazılmış not",
            "ileri_surum_anahtari": 7,
            "tek_yuz": 1.0,
        }), encoding="utf-8")
        kayitli = self.depo.fiyatlari_kaydet({
            "tek_yuz": 1.5, "tek_yuz_renkli": 3.0,
            "cift_yuz": 2.0, "cift_yuz_renkli": 4.0,
            sayac.TAMAMI_RENKLI_ANAHTARI: False,
        })
        self.assertEqual(kayitli["tek_yuz"], 1.5)
        ham = json.loads(self.fiyat_yolu.read_text(encoding="utf-8"))
        self.assertEqual(ham["ileri_surum_anahtari"], 7)
        self.assertEqual(ham["_aciklama"], "elle yazılmış not")
        self.assertEqual(ham["cift_yuz_renkli"], 4.0)

    def test_negatif_fiyat_yazilmaz(self):
        onceki = json.dumps({"tek_yuz": 2.0})
        self.fiyat_yolu.write_text(onceki, encoding="utf-8")
        with self.assertRaises(ayar_yonetimi.AyarHatasi):
            self.depo.fiyatlari_kaydet({
                "tek_yuz": -1, "tek_yuz_renkli": 3,
                "cift_yuz": 2, "cift_yuz_renkli": 4,
                sayac.TAMAMI_RENKLI_ANAHTARI: False,
            })
        self.assertEqual(self.fiyat_yolu.read_text(encoding="utf-8"), onceki)

    def test_a3_carpani_sifir_ve_negatif_reddedilir(self):
        for bozuk in (0, -1, True, "2"):
            with self.assertRaises(ayar_yonetimi.AyarHatasi, msg=bozuk):
                self.depo.fiyatlari_kaydet({
                    "tek_yuz": 1, "tek_yuz_renkli": 2,
                    "cift_yuz": 3, "cift_yuz_renkli": 4,
                    sayac.TAMAMI_RENKLI_ANAHTARI: False,
                    sayac.A3_CARPANI_ANAHTARI: bozuk,
                })

    def test_a3_carpani_yoksa_iki_olarak_yazilir(self):
        kayitli = self.depo.fiyatlari_kaydet({
            "tek_yuz": 1, "tek_yuz_renkli": 2,
            "cift_yuz": 3, "cift_yuz_renkli": 4,
            sayac.TAMAMI_RENKLI_ANAHTARI: False,
        })
        self.assertEqual(kayitli[sayac.A3_CARPANI_ANAHTARI],
                         sayac.VARSAYILAN_A3_CARPANI)

    def test_gecici_dosya_kalmaz(self):
        self.depo.fiyatlari_kaydet({
            "tek_yuz": 1, "tek_yuz_renkli": 2,
            "cift_yuz": 3, "cift_yuz_renkli": 4,
            sayac.TAMAMI_RENKLI_ANAHTARI: False,
        })
        self.assertEqual(
            sorted(p.name for p in self.klasor.iterdir()), ["fiyatlar.json"])


class AyarKaydetmeTestleri(GeciciDosyaTesti):
    def test_bilinmeyen_anahtar_korunur(self):
        self.ayar_yolu.write_text(json.dumps({
            "gelecek_anahtari": {"x": 1},
            "sunucu_adresi": "http://eski",
        }), encoding="utf-8")
        sonuc = self.depo.ayarlari_kaydet({
            "tema": "koyu", "yazi_boyutu": 14,
            "gorunen_sutunlar": ["Dosya", "Fiyat"],
        })
        self.assertEqual(sonuc["tema"], "koyu")
        self.assertEqual(sonuc["gorunen_sutunlar"], ["Dosya", "Fiyat"])
        ham = json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
        self.assertEqual(ham["gelecek_anahtari"], {"x": 1})
        self.assertEqual(ham["sunucu_adresi"], "http://eski")

    def test_eski_surum_dosyasi_okunur(self):
        self.ayar_yolu.write_text(json.dumps({
            "renkli_yazici": "Renkli", "siyah_beyaz_yazici": "Siyah",
            "sunucu_adresi": "http://127.0.0.1:9000", "sunucu_anahtari": "",
            "sunucu_yoklama_saniye": 5,
        }), encoding="utf-8")
        uyarilar = []
        ayarlar = self.depo.ayarlari_oku(uyarilar)
        self.assertEqual(uyarilar, [])
        self.assertEqual(ayarlar["tema"], "acik")
        self.assertEqual(ayarlar["gorunen_sutunlar"], sayac.SUTUNLAR)
        self.assertEqual(ayarlar["renk_esigi"], sayac.RENK_ESIGI)

    def test_gecersiz_deger_dosyaya_yazilmaz(self):
        self.ayar_yolu.write_text(json.dumps({"tema": "acik"}),
                                  encoding="utf-8")
        for anahtar, deger in (
                ("tema", "mavi"), ("yazi_boyutu", 30),
                ("sunucu_yoklama_saniye", 0), ("renk_esigi", 101),
                ("gorunen_sutunlar", []), ("gorunen_sutunlar", ["Yok"]),
                ("hizmetler", {"renkli": "evet"}),
                ("dukkan_acik", 1), ("bilinmeyen", True)):
            with self.assertRaises(ayar_yonetimi.AyarHatasi, msg=anahtar):
                self.depo.ayarlari_kaydet({anahtar: deger})
        ham = json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
        self.assertEqual(ham, {"tema": "acik"})

    def test_sunucu_anahtari_yalniz_ayar_dosyasina_gider(self):
        self.depo.ayarlari_kaydet({"sunucu_anahtari": "gizli-deger"})
        self.assertEqual(
            json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
            ["sunucu_anahtari"], "gizli-deger")
        gonderi = ayar_yonetimi.hizmet_gonderisi(self.depo.ayarlari_oku())
        self.assertNotIn("gizli-deger", json.dumps(gonderi))
        fiyat_gonderi = ayar_yonetimi.fiyat_gonderisi({
            "tek_yuz": 1, "tek_yuz_renkli": 2,
            "cift_yuz": 3, "cift_yuz_renkli": 4,
            sayac.TAMAMI_RENKLI_ANAHTARI: False,
            sayac.A3_CARPANI_ANAHTARI: 2})
        self.assertNotIn("gizli-deger", json.dumps(fiyat_gonderi))

    def test_hizmet_gonderisi_bicimi(self):
        ayarlar = sayac.varsayilan_ayarlar()
        ayarlar["hizmetler"] = {"sb": True, "renkli": False,
                                "tek": True, "cift": False,
                                "A4": True, "A3": False, "foto": True}
        ayarlar["dukkan_acik"] = False
        ayarlar["duyuru"] = "Yarın kapalıyız"
        self.assertEqual(ayar_yonetimi.hizmet_gonderisi(ayarlar), {
            "hizmetler": {"sb": True, "renkli": False,
                          "tek": True, "cift": False,
                          "A4": True, "A3": False, "foto": True},
            "acik": False, "duyuru": "Yarın kapalıyız",
        })


class SiteFiyatiTestleri(unittest.TestCase):
    def test_farkli_fiyat_notta_gosterilir(self):
        satir = {"not": "", "fiyat": 10.0, "site_fiyati": 12.5}
        ayar_yonetimi.site_fiyati_notu(satir)
        self.assertIn("Site tahmini", satir["not"])
        self.assertIn("12,5", satir["not"])
        self.assertIn("10", satir["not"])

    def test_ayni_fiyat_not_degistirmez(self):
        satir = {"not": "TAHMİNİ", "fiyat": 10.0, "site_fiyati": 10.0}
        ayar_yonetimi.site_fiyati_notu(satir)
        self.assertEqual(satir["not"], "TAHMİNİ")

    def test_yeniden_hesapta_not_birikmez(self):
        satir = {"not": "TAHMİNİ", "fiyat": 10.0, "site_fiyati": 12.5}
        ayar_yonetimi.site_fiyati_notu(satir)
        ilk = satir["not"]
        satir["fiyat"] = 12.5
        ayar_yonetimi.site_fiyati_notu(satir)
        self.assertEqual(satir["not"], "TAHMİNİ")
        satir["fiyat"] = 9.0
        ayar_yonetimi.site_fiyati_notu(satir)
        self.assertEqual(satir["not"].count("Site tahmini"), 1)
        self.assertNotEqual(satir["not"], ilk)

    def test_bos_ve_metin_fiyat_yok_sayilir(self):
        for deger in (None, "", "abc", True):
            satir = {"not": "", "fiyat": 10.0, "site_fiyati": deger}
            ayar_yonetimi.site_fiyati_notu(satir)
            self.assertEqual(satir["not"], "", deger)

    def _sonradan_yazilan(self, yeni_not):
        satir = {"not": "", "fiyat": 0.0, "site_fiyati": 12.5}
        ayar_yonetimi.site_fiyati_notu(satir)      # sayım bitmeden "Uygula"
        satir["not"] = yeni_not                     # sayıcı üzerine yazar
        ayar_yonetimi.site_fiyati_notu(satir)
        return satir["not"]

    def test_sayim_sonradan_hata_yazarsa_korunur(self):
        notu = self._sonradan_yazilan("HATA: bozuk dosya")
        self.assertTrue(notu.startswith("HATA"), notu)
        self.assertEqual(notu.count("Site tahmini"), 1)

    def test_sayim_sonradan_tahmini_yazarsa_korunur(self):
        notu = self._sonradan_yazilan("TAHMİNİ")
        self.assertTrue(notu.startswith("TAHMİNİ"), notu)
        self.assertEqual(notu.count("Site tahmini"), 1)

    def test_basarili_sayimda_ek_tekrarlanmaz(self):
        satir = {"not": "", "fiyat": 10.0, "site_fiyati": 12.5}
        ayar_yonetimi.site_fiyati_notu(satir)
        for fiyat in (11.0, 9.0, 8.0):
            satir["fiyat"] = fiyat
            ayar_yonetimi.site_fiyati_notu(satir)
        self.assertEqual(satir["not"].count("Site tahmini"), 1)
        self.assertIn("burada 8", satir["not"])

    def test_metin_sayi_kabul_edilir(self):
        self.assertEqual(ayar_yonetimi.site_fiyati_coz("12,5"), 12.5)
        self.assertIsNone(ayar_yonetimi.site_fiyati_coz("nan"))


class HizmetBirlestirmeTestleri(unittest.TestCase):
    """D8: arayüzde görünmeyen hizmet (foto) kaydederken kaybolmaz."""

    def test_gorunmeyen_hizmet_korunur(self):
        sonuc = ayar_yonetimi.hizmetleri_birlestir(
            {"foto": True, "sb": True}, {"sb": False})
        self.assertTrue(sonuc["foto"])
        self.assertFalse(sonuc["sb"])
        self.assertEqual(set(sonuc), set(sayac.HIZMET_ANAHTARLARI))
        self.assertTrue(all(sonuc[a] for a in sonuc if a != "sb"))

    def test_kapali_foto_kapali_kalir(self):
        sonuc = ayar_yonetimi.hizmetleri_birlestir({"foto": False},
                                                   {"sb": True})
        self.assertFalse(sonuc["foto"])

    def test_bilinmeyen_anahtar_ve_bos_mevcut(self):
        sonuc = ayar_yonetimi.hizmetleri_birlestir(None, {"xyz": True,
                                                          "A3": False})
        self.assertNotIn("xyz", sonuc)
        self.assertFalse(sonuc["A3"])
        self.assertTrue(sonuc["foto"])


class SiteFiyatlariTestleri(unittest.TestCase):
    """C3: iş almayan bilgisayar fiyatları iş alan bilgisayardan (site) alır."""

    YEREL = {"tek_yuz": 2.0, "tek_yuz_renkli": 10.0, "cift_yuz": 3.0,
             "cift_yuz_renkli": 16.0, "dosya_tamami_renkli": False,
             "a3_carpani": 2.0}

    def test_farkli_site_fiyati_alinir(self):
        site = dict(self.YEREL, tek_yuz=2.5, a3_carpani=1.5)
        sonuc = ayar_yonetimi.site_fiyatlari({"fiyatlar": site}, self.YEREL)
        self.assertEqual(sonuc["tek_yuz"], 2.5)
        self.assertEqual(sonuc["a3_carpani"], 1.5)
        self.assertEqual(set(sonuc), set(self.YEREL))

    def test_ayni_fiyat_icin_degisiklik_yok(self):
        site = {k: (int(v) if isinstance(v, float) and v.is_integer() else v)
                for k, v in self.YEREL.items()}
        self.assertIsNone(
            ayar_yonetimi.site_fiyatlari({"fiyatlar": site}, self.YEREL))

    def test_eksik_ya_da_bozuk_site_fiyati_kullanilmaz(self):
        for fiyatlar in (None, "metin", {}, dict(self.YEREL, tek_yuz=-1),
                         dict(self.YEREL, cift_yuz="3")):
            with self.subTest(fiyatlar=fiyatlar):
                self.assertIsNone(ayar_yonetimi.site_fiyatlari(
                    {"fiyatlar": fiyatlar}, self.YEREL))
        self.assertIsNone(ayar_yonetimi.site_fiyatlari(None, self.YEREL))


class RenkEsigiTestleri(unittest.TestCase):
    def test_esik_denetlenir(self):
        eski = sayac.RENK_ESIGI
        try:
            for bozuk in (0, 101, "20", True, 2.5):
                with self.assertRaises(ValueError, msg=repr(bozuk)):
                    sayac.renk_esigi_ayarla(bozuk)
            sayac.renk_esigi_ayarla(35)
            self.assertEqual(sayac.RENK_ESIGI, 35)
        finally:
            sayac.RENK_ESIGI = eski

    def test_esik_algilamayi_degistirir(self):
        from PIL import Image
        resim = Image.new("RGB", (4, 4), (230, 245, 255))  # soluk mavi
        eski = sayac.RENK_ESIGI
        try:
            sayac.renk_esigi_ayarla(100)
            self.assertFalse(sayac.resim_renkli_mi(resim))
            sayac.renk_esigi_ayarla(1)
            self.assertTrue(sayac.resim_renkli_mi(resim))
        finally:
            sayac.RENK_ESIGI = eski


class AracYoluTestleri(unittest.TestCase):
    def test_elle_secen_yol_once_denenir(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "arac.exe"
            yol.write_bytes(b"x")
            self.assertEqual(yazdir.sumatra_bul(str(yol)), str(yol))
            self.assertEqual(sayac.libreoffice_bul(str(yol)), str(yol))
            with mock.patch.object(sayac.shutil, "which", return_value=None), \
                 mock.patch.object(sayac.os.path, "exists", return_value=False):
                self.assertIsNone(
                    sayac.libreoffice_bul(str(Path(klasor) / "yok.exe")))


class OfisSirasiTestleri(unittest.TestCase):
    def test_once_office_denenir(self):
        with mock.patch.object(yazdir, "_ofis_kullanilabilir",
                               return_value=True), \
             mock.patch.object(yazdir, "_office_ile_pdf",
                               return_value="pdf") as ofis, \
             mock.patch.object(yazdir, "_libreoffice_ile_pdf") as libre:
            self.assertEqual(
                yazdir.ofisi_pdfe_cevir("a.docx", "cikti.pdf", "soffice.exe"),
                "pdf")
            ofis.assert_called_once()
            libre.assert_not_called()

    def test_office_basaramazsa_libreoffice_denenir(self):
        with mock.patch.object(yazdir, "_ofis_kullanilabilir",
                               return_value=True), \
             mock.patch.object(yazdir, "_office_ile_pdf",
                               side_effect=yazdir.YazdirmaHatasi("office yok")), \
             mock.patch.object(yazdir, "_libreoffice_ile_pdf",
                               return_value="pdf") as libre:
            self.assertEqual(
                yazdir.ofisi_pdfe_cevir("a.docx", "cikti.pdf", "soffice.exe"),
                "pdf")
            libre.assert_called_once()

    def test_cevirici_adi_office_once(self):
        with mock.patch.object(yazdir, "_ofis_kullanilabilir",
                               return_value=True):
            self.assertEqual(yazdir.ofis_cevirici_adi("soffice.exe"),
                             "Microsoft Office")
        with mock.patch.object(yazdir, "_ofis_kullanilabilir",
                               return_value=False):
            self.assertEqual(yazdir.ofis_cevirici_adi("soffice.exe"),
                             "LibreOffice")
            with mock.patch.object(sayac, "libreoffice_bul",
                                   return_value=None):
                self.assertIsNone(yazdir.ofis_cevirici_adi())


if __name__ == "__main__":
    unittest.main()


class GirisHataMetniTestleri(unittest.TestCase):
    """Programın giriş hatası metinleri (Ayarlar → Sunucu)."""

    def test_metinler(self):
        import ayarlar_penceresi as ap
        self.assertEqual(ap.giris_hata_metni(401, None, ""),
                         "E-posta ya da şifre yanlış.")
        self.assertIn("onay", ap.giris_hata_metni(403, "bekliyor", ""))
        yonetici = ap.giris_hata_metni(401, "yonetici", "")
        self.assertIn("dükkân hesabıyla", yonetici)
        self.assertIn("copyg.tech/kayit", yonetici)
        self.assertIn("xyz", ap.giris_hata_metni(403, None, "xyz"))
