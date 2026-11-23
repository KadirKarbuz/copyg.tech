# -*- coding: utf-8 -*-
"""Yükleme sunucusunun otomatik testleri (ağ dışına çıkmaz).

Çalıştırma (proje kökünde):
    python -m unittest sunucu.test_sunucu -v
"""

import http.client
import io
import json
import os
import sys
import tempfile
import unittest
import uuid
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import unquote

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK.parent))

from sunucu import sunucu  # noqa: E402

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def pdf_icerik(boyut=len(PDF)):
    veri = PDF + b"%" * max(0, boyut - len(PDF))
    return veri


def zip_yap(icerkler):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, veri in icerkler:
            z.writestr(ad, veri)
    return tampon.getvalue()


def govde_olustur(dosyalar, ayarlar):
    """multipart/form-data gövdesi: [(ad, veri)] + ayarlar listesi."""
    sinir = "----test" + uuid.uuid4().hex
    parcalar = []
    for ad, veri in dosyalar:
        parcalar.append(
            f"--{sinir}\r\nContent-Disposition: form-data; "
            f'name="dosya"; filename="{ad}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode("utf-8"))
        parcalar.append(veri)
        parcalar.append(b"\r\n")
    parcalar.append(
        f"--{sinir}\r\nContent-Disposition: form-data; name=\"ayarlar\""
        f"\r\n\r\n{json.dumps(ayarlar, ensure_ascii=False)}".encode("utf-8"))
    parcalar.append(f"\r\n--{sinir}--\r\n".encode("utf-8"))
    return b"".join(parcalar), f"multipart/form-data; boundary={sinir}"


class SunucuTestTemeli(unittest.TestCase):
    """Her testte temiz sunucu + geçici veri klasörü."""

    ayar_degisiklikleri = {}

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name)
        self.ayarlar = dict(sunucu.VARSAYILAN_AYARLAR)
        self.ayarlar.update({
            "veri_klasoru": "veri",
            "saatlik_ip_limiti": 100,
        })
        self.ayarlar.update(self.ayar_degisiklikleri)
        self.an = [datetime(2026, 11, 15, 10, 0, 0)]
        self.depo = sunucu.Depo(self.ayarlar, kok=self.kok,
                                saat=lambda: self.an[0])
        self.sunucu = sunucu.UygulamaSunucusu(
            "127.0.0.1", 0, self.depo, self.ayarlar)
        self.port = self.sunucu.server_address[1]
        import threading
        self.is_parcacigi = threading.Thread(
            target=self.sunucu.serve_forever, daemon=True)
        self.is_parcacigi.start()

    def tearDown(self):
        self.sunucu._temizlik_dur = False
        self.sunucu.shutdown()
        self.sunucu.server_close()
        self.depo.kapat()  # Windows açık veritabanı dosyasını silmez
        self.gecici.cleanup()

    # -- istek yardımcıları ---------------------------------------------

    def istek(self, yol, govde=None, content_type=None, basliklar=None,
              yontem=None):
        baglanti = http.client.HTTPConnection("127.0.0.1", self.port,
                                              timeout=10)
        gonderilecek = dict(basliklar or {})
        if content_type:
            gonderilecek["Content-Type"] = content_type
        baglanti.request(yontem or ("GET" if govde is None else "POST"), yol,
                         body=govde, headers=gonderilecek)
        cevap = baglanti.getresponse()
        ham = cevap.read()
        self.son_basliklar = dict(cevap.getheaders())
        baglanti.close()
        try:
            return cevap.status, json.loads(ham.decode("utf-8"))
        except Exception:
            if self.son_basliklar.get("Content-Type", "").startswith(
                    "application/octet-stream"):
                return cevap.status, ham
            return cevap.status, ham.decode("utf-8", "replace")

    def yukle(self, dosyalar, ayarlar=None):
        if ayarlar is None:
            ayarlar = [{} for _ in dosyalar]
        govde, tur = govde_olustur(dosyalar, ayarlar)
        return self.istek("/api/yukle", govde, tur)


class SayfaTestleri(SunucuTestTemeli):
    def test_saglik(self):
        kod, veri = self.istek("/api/saglik")
        self.assertEqual((kod, veri), (200, {"durum": "tamam"}))

    def test_ana_sayfa_ve_gerekli_metin(self):
        kod, metin = self.istek("/")
        self.assertEqual(kod, 200)
        self.assertIn("Dosyanız dükkana ulaşınca sunucudan silinir; "
                      "yalnızca baskı için kullanılır.", metin)
        self.assertIn("dosya-sec", metin)

    def test_diller_24_saat_yazisi_kalmadi(self):
        kod, metin = self.istek("/diller.js")
        self.assertEqual(kod, 200)
        self.assertNotIn("24 saat", metin)
        self.assertNotIn("24 hours", metin)
        self.assertNotIn("24 часов", metin)
        self.assertEqual(metin.count("gizlilik:"), 5)
        for kod_dil in ("tr", "en", "ru", "fa", "ar"):
            self.assertIn(f"\n  {kod_dil}: {{", metin)

    def test_stil_ve_js_yuklenir(self):
        for yol in ("/stil.css", "/uygulama.js", "/diller.js"):
            kod, metin = self.istek(yol)
            self.assertEqual(kod, 200, yol)
            self.assertTrue(metin)

    def test_bilinmeyen_yol_404(self):
        kod, _ = self.istek("/bilinmeyen")
        self.assertEqual(kod, 404)


class YuklemeTestleri(SunucuTestTemeli):
    def test_gecerli_pdf_ve_ayarlar(self):
        kod, veri = self.yukle(
            [("rapor.pdf", PDF)],
            [{"renk": "renkli", "baski": "cift", "kagit": "A3", "kopya": 3}])
        self.assertEqual(kod, 200, veri)
        self.assertTrue(veri["basarili"])
        self.assertEqual(veri["sira"], 1)
        self.assertEqual(len(veri["isler"]), 1)
        is_id = veri["isler"][0]["id"]
        kayit = self.depo.isler[is_id]
        self.assertEqual(kayit["ayar"], {"renk": "renkli", "baski": "cift",
                                         "kagit": "A3", "kopya": 3})
        self.assertEqual(kayit["durum"], "bekliyor")
        self.assertTrue((self.depo.dosyalar / is_id / "rapor.pdf").is_file())

    def test_varsayilan_ayarlar(self):
        kod, veri = self.yukle([("a.pdf", PDF)])
        self.assertEqual(kod, 200)
        self.assertEqual(self.depo.isler[veri["isler"][0]["id"]]["ayar"],
                         {"renk": "sb", "baski": "tek", "kagit": "A4",
                          "kopya": 1})

    def test_dosya_basina_ayar(self):
        kod, veri = self.yukle(
            [("a.pdf", PDF), ("b.pdf", PDF)],
            [{"renk": "sb"}, {"renk": "renkli", "kagit": "A3", "kopya": 2}])
        self.assertEqual(kod, 200)
        ayarlar = [self.depo.isler[i["id"]]["ayar"] for i in veri["isler"]]
        self.assertEqual(ayarlar[0]["renk"], "sb")
        self.assertEqual(ayarlar[1], {"renk": "renkli", "baski": "tek",
                                      "kagit": "A3", "kopya": 2})
        self.assertEqual(len({self.depo.isler[i["id"]]["sira"]
                              for i in veri["isler"]}), 1)

    def test_ayni_gonderim_ayni_sira(self):
        _, veri = self.yukle([("a.pdf", PDF), ("b.pdf", PDF)])
        self.assertEqual(len({self.depo.isler[i["id"]]["sira"]
                              for i in veri["isler"]}), 1)

    def test_sira_gun_degince_sifirlanir(self):
        _, ilk = self.yukle([("a.pdf", PDF)])
        _, ikinci = self.yukle([("b.pdf", PDF)])
        self.assertEqual((ilk["sira"], ikinci["sira"]), (1, 2))
        self.an[0] += timedelta(days=1)
        _, ucuncu = self.yukle([("c.pdf", PDF)])
        self.assertEqual(ucuncu["sira"], 1)

    def test_bilinmeyen_uzanti_reddedilir(self):
        kod, veri = self.yukle([("virus.exe", b"MZ\x90\x00")])
        self.assertEqual(kod, 400)
        self.assertIn("desteklenmiyor", veri["hata"])
        self.assertEqual(self.depo.isler, {})

    def test_icerik_uzantiya_uymazsa_reddedilir(self):
        kod, veri = self.yukle([("sahte.pdf", b"bu pdf degil")])
        self.assertEqual(kod, 400)
        self.assertIn("uyuşmuyor", veri["hata"])

    def test_sifreli_pdf_reddedilir(self):
        sifreli = PDF + b"\n/Encrypt 5 0 R\n"
        kod, veri = self.yukle([("kilitli.pdf", sifreli)])
        self.assertEqual(kod, 400)
        self.assertIn("şifreli", veri["hata"].lower())

    def test_dosya_adi_temizlenir(self):
        _, veri = self.yukle([("../../kotu ad.pdf", PDF)])
        kayit = self.depo.isler[veri["isler"][0]["id"]]
        self.assertEqual(kayit["dosya"], "kotu ad.pdf")

    def test_karisik_gonderim_atomik(self):
        kod, veri = self.yukle([("iyi.pdf", PDF), ("kotu.exe", b"MZ")])
        self.assertEqual(kod, 400)
        self.assertEqual(self.depo.isler, {})

    def test_dosya_sayisi_siniri(self):
        self.depo.ayarlar["istek_basina_dosya_limiti"] = 2
        kod, veri = self.yukle([(f"{i}.pdf", PDF) for i in range(3)])
        self.assertEqual(kod, 413)
        self.assertIn("en çok", veri["hata"])

    def test_zip_icinde_12_dosya_kabul(self):
        """D1: gönderim başına dosya sınırı ZIP içindekileri saymaz."""
        zip_veri = zip_yap([(f"ders{i}.pdf", PDF) for i in range(12)])
        kod, veri = self.yukle([("dersler.zip", zip_veri)])
        self.assertEqual(kod, 200, veri)
        self.assertEqual(len(veri["isler"]), 12)

    def test_parca_sayisi_siniri_zip_dahil(self):
        self.depo.ayarlar["istek_basina_dosya_limiti"] = 2
        kod, veri = self.yukle([(f"{i}.zip", zip_yap([("a.pdf", PDF)]))
                                for i in range(3)])
        self.assertEqual(kod, 413)
        self.assertIn("en çok", veri["hata"])

    def test_toplam_yazdirilabilir_siniri(self):
        self.depo.ayarlar["zip_icerik_limiti"] = 5
        zip_veri = zip_yap([(f"{i}.pdf", PDF) for i in range(3)])
        kod, veri = self.yukle([("a.zip", zip_veri), ("b.zip", zip_veri)])
        self.assertEqual(kod, 413, veri)
        self.assertIn("ZIP", veri["hata"])
        self.assertEqual(self.depo.isler, {})

    def test_bos_gonderim(self):
        kod, veri = self.yukle([])
        self.assertEqual(kod, 400)

    def test_zip_icerigi_ayri_isler(self):
        zip_veri = zip_yap([
            ("rapor.pdf", PDF),
            ("not.txt", b"merhaba"),
            ("../kacis.pdf", PDF),
        ])
        kod, veri = self.yukle([("paket.zip", zip_veri)])
        self.assertEqual(kod, 200, veri)
        self.assertEqual(len(veri["isler"]), 1)
        self.assertEqual(veri["isler"][0]["dosya"], "rapor.pdf")
        kayit = self.depo.isler[veri["isler"][0]["id"]]
        self.assertTrue(kayit["kaynak"].startswith("zip:"))
        atlanan = " ".join(veri["atlanan"])
        self.assertIn("not.txt", atlanan)
        self.assertIn("güvensiz", atlanan)

    def test_zip_icinde_yazdirilabilir_yoksa_hata(self):
        kod, veri = self.yukle([("bos.zip", zip_yap([("a.txt", b"x")]))])
        self.assertEqual(kod, 400)
        self.assertIn("yazdırılabilir dosya yok", veri["hata"])

    def test_bozuk_zip(self):
        kod, veri = self.yukle([("bozuk.zip", b"PK\x03\x04bozuk")])
        self.assertEqual(kod, 400)

    def test_zip_bomba_siniri(self):
        self.depo.ayarlar["zip_acilmis_limiti_mb"] = 1
        buyuk = pdf_icerik(1_500_000)
        kod, veri = self.yukle([("bomba.zip", zip_yap([("buyuk.pdf", buyuk)]))])
        self.assertEqual(kod, 413)
        self.assertIn("büyüyor", veri["hata"])

    def test_cok_buyuk_gonderim(self):
        self.depo.ayarlar["dosya_limiti_mb"] = 1
        kod, veri = self.yukle([("buyuk.pdf", pdf_icerik(3 * 1024 * 1024))])
        self.assertEqual(kod, 413)

    def test_saatlik_ip_limiti(self):
        self.sunucu.hiz.limit = 2
        kodlar = [self.yukle([("a.pdf", PDF)])[0] for _ in range(3)]
        self.assertEqual(kodlar[:2], [200, 200])
        self.assertEqual(kodlar[2], 429)


class AkisveSinirTestleri(SunucuTestTemeli):
    """Büyük dosyalar, gerçek istemci adresi ve depolama tavanı."""

    def _yukle_baslikli(self, dosyalar, basliklar):
        govde, tur = govde_olustur(dosyalar, [{} for _ in dosyalar])
        return self.istek("/api/yukle", govde, tur, basliklar=basliklar)

    def test_buyuk_dosya_aynen_yuklenip_indirilir(self):
        # Belleğe almadan parça parça yazıldığı için 8 MB sorunsuz geçmeli
        # ve indirilen baytlar yüklenenle birebir aynı olmalı.
        veri = pdf_icerik(8 * 1024 * 1024)
        kod, cevap = self.yukle([("buyuk.pdf", veri)])
        self.assertEqual(kod, 200, cevap)
        is_id = cevap["isler"][0]["id"]
        kod, inen = self.istek(
            f"/api/dosya/{is_id}",
            basliklar={"X-Anahtar": sunucu.VARSAYILAN_AYARLAR[
                "gizli_anahtar"]})
        self.assertEqual(kod, 200)
        self.assertEqual(len(inen), len(veri))
        self.assertEqual(inen, veri)

    def test_silik_dosya_sonrasi_gecici_klasor_bos(self):
        self.yukle([("a.pdf", PDF)])
        gecici = self.depo.veri / "gecici"
        kalinti = list(gecici.iterdir()) if gecici.exists() else []
        self.assertEqual(kalinti, [])

    def test_x_forwarded_for_ayri_sayilir(self):
        # Caddy arkasında herkes 127.0.0.1 görünür; gerçek adres başlıktan
        # okunmazsa limit bütün müşterileri tek kişi sayar.
        self.sunucu.hiz.limit = 2
        birinci = {"X-Forwarded-For": "10.0.0.1"}
        ikinci = {"X-Forwarded-For": "10.0.0.2"}
        self.assertEqual(self._yukle_baslikli([("a.pdf", PDF)],
                                              birinci)[0], 200)
        self.assertEqual(self._yukle_baslikli([("a.pdf", PDF)],
                                              birinci)[0], 200)
        self.assertEqual(self._yukle_baslikli([("a.pdf", PDF)],
                                              ikinci)[0], 200)
        self.assertEqual(self._yukle_baslikli([("a.pdf", PDF)],
                                              birinci)[0], 429)

    def test_toplam_depolama_limiti_govde_okunmadan_507(self):
        self.depo.ayarlar["toplam_depolama_limiti_mb"] = 1
        kod, cevap = self.yukle([("buyuk.pdf", pdf_icerik(2 * 1024 * 1024))])
        self.assertEqual(kod, 507)
        self.assertIn("dolu", cevap["hata"])

    def test_toplam_depolama_limiti_zip_acilinca_507(self):
        self.depo.ayarlar["toplam_depolama_limiti_mb"] = 1
        parca = pdf_icerik(700 * 1024)
        kod, cevap = self.yukle([("paket.zip", zip_yap([
            ("a.pdf", parca), ("b.pdf", parca)]))])
        self.assertEqual(kod, 507)
        self.assertEqual(self.depo.isler, {})


class YonetimTestleri(SunucuTestTemeli):
    """Dükkan programının kullandığı anahtarlı uçlar."""

    ANAHTAR = "test-anahtari"

    def setUp(self):
        self.ayar_degisiklikleri = {"gizli_anahtar": self.ANAHTAR}
        super().setUp()
        self.baslik = {"X-Anahtar": self.ANAHTAR}

    def _is_olustur(self):
        kod, veri = self.yukle([("rapor.pdf", PDF)],
                               [{"renk": "renkli", "kopya": 2}])
        self.assertEqual(kod, 200, veri)
        return veri["isler"][0]["id"]

    def test_anahtarsiz_liste_401(self):
        kod, veri = self.istek("/api/isler")
        self.assertEqual(kod, 401)
        self.assertIn("Anahtar", veri["hata"])

    def test_yanlis_anahtar_401(self):
        kod, _ = self.istek("/api/isler",
                            basliklar={"X-Anahtar": "yanlis"})
        self.assertEqual(kod, 401)

    def test_isleri_listeler(self):
        is_id = self._is_olustur()
        kod, veri = self.istek("/api/isler", basliklar=self.baslik)
        self.assertEqual(kod, 200, veri)
        self.assertEqual(len(veri["isler"]), 1)
        kayit = veri["isler"][0]
        self.assertEqual(kayit["id"], is_id)
        self.assertEqual(kayit["sira"], 1)
        self.assertEqual(kayit["dosya"], "rapor.pdf")
        self.assertEqual(kayit["ayar"]["kopya"], 2)
        self.assertEqual(kayit["durum"], "bekliyor")

    def test_durum_suzgeci(self):
        is_id = self._is_olustur()
        self.istek(f"/api/durum/{is_id}", b'{"durum": "basildi"}',
                   "application/json", basliklar=self.baslik)
        _, bekleyen = self.istek("/api/isler?durum=bekliyor",
                                 basliklar=self.baslik)
        _, basilan = self.istek("/api/isler?durum=basildi",
                                basliklar=self.baslik)
        self.assertEqual(bekleyen["isler"], [])
        self.assertEqual([i["id"] for i in basilan["isler"]], [is_id])

    def test_dosya_indirilir(self):
        is_id = self._is_olustur()
        kod, veri = self.istek(f"/api/dosya/{is_id}", basliklar=self.baslik)
        self.assertEqual(kod, 200)
        self.assertEqual(veri, PDF)
        self.assertEqual(self.son_basliklar.get("X-Dosya-Adi"), "rapor.pdf")

    def test_yabanci_harfli_adlar_yuklenip_indirilir(self):
        """Türkçe, Arapça, Rusça ve Farsça adlar bozulmadan geri gelir."""
        adlar = [
            "İstanbul Şubat Çalışma.pdf",
            "وثيقة للطباعة.pdf",
            "Документ для печати.pdf",
            "صورت حساب.pdf",
        ]
        for ad in adlar:
            with self.subTest(ad=ad):
                kod, veri = self.yukle([(ad, PDF)])
                self.assertEqual(kod, 200, veri)
                kayit = veri["isler"][0]
                self.assertEqual(kayit["dosya"], ad)
                kod, indirilen = self.istek(f"/api/dosya/{kayit['id']}",
                                            basliklar=self.baslik)
                self.assertEqual(kod, 200)
                self.assertEqual(indirilen, PDF)
                baslik = self.son_basliklar.get("X-Dosya-Adi")
                # Başlık HTTP kuralı gereği yalnızca ASCII olabilir; ad
                # yüzde kodlamasıyla taşınır (quote) ve çözülünce aynıdır.
                self.assertTrue(baslik.isascii(), baslik)
                self.assertEqual(unquote(baslik), ad)

    def test_dosya_anahtarsiz_inmez(self):
        is_id = self._is_olustur()
        kod, _ = self.istek(f"/api/dosya/{is_id}")
        self.assertEqual(kod, 401)

    def test_olmayan_dosya_404(self):
        kod, _ = self.istek("/api/dosya/" + "0" * 32, basliklar=self.baslik)
        self.assertEqual(kod, 404)
        kod, _ = self.istek("/api/dosya/kotu-id", basliklar=self.baslik)
        self.assertEqual(kod, 404)

    def test_durum_guncellenir(self):
        is_id = self._is_olustur()
        kod, veri = self.istek(f"/api/durum/{is_id}",
                               '{"durum": "basildi"}', "application/json",
                               basliklar=self.baslik)
        self.assertEqual(kod, 200, veri)
        self.assertEqual(self.depo.isler[is_id]["durum"], "basildi")
        self.assertIn("durum_zamani", self.depo.isler[is_id])

    def test_bilinmeyen_durum_reddedilir(self):
        is_id = self._is_olustur()
        kod, veri = self.istek(f"/api/durum/{is_id}",
                               '{"durum": "silindi"}', "application/json",
                               basliklar=self.baslik)
        self.assertEqual(kod, 400)
        self.assertIn("Bilinmeyen", veri["hata"])

    def test_durum_anahtarsiz_401(self):
        is_id = self._is_olustur()
        kod, _ = self.istek(f"/api/durum/{is_id}", '{"durum": "basildi"}',
                            "application/json")
        self.assertEqual(kod, 401)

    def test_is_silinir(self):
        is_id = self._is_olustur()
        yol = self.depo.dosyalar / is_id
        self.assertTrue(yol.exists())
        kod, veri = self.istek(f"/api/is/{is_id}", yontem="DELETE",
                               basliklar=self.baslik)
        self.assertEqual(kod, 200, veri)
        self.assertNotIn(is_id, self.depo.isler)
        self.assertFalse(yol.exists())

    def test_silme_anahtarsiz_401(self):
        is_id = self._is_olustur()
        kod, _ = self.istek(f"/api/is/{is_id}", yontem="DELETE")
        self.assertEqual(kod, 401)
        self.assertIn(is_id, self.depo.isler)

    def test_olmayan_is_silinince_404(self):
        kod, _ = self.istek("/api/is/" + "0" * 32, yontem="DELETE",
                            basliklar=self.baslik)
        self.assertEqual(kod, 404)


class DepoTestleri(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.ayarlar = dict(sunucu.VARSAYILAN_AYARLAR)
        self.an = [datetime(2026, 11, 15, 10, 0)]
        self.depo = sunucu.Depo(self.ayarlar, kok=Path(self.gecici.name),
                                saat=lambda: self.an[0])

    def tearDown(self):
        self.depo.kapat()
        self.gecici.cleanup()

    def test_24_saat_sonra_silinir(self):
        kayit = self.depo.is_ekle(1, "a.pdf", PDF, {})
        yol = self.depo.dosyalar / kayit["id"]
        self.assertTrue(yol.exists())
        self.an[0] += timedelta(hours=24, seconds=1)
        self.assertEqual(self.depo.eskileri_sil(), [kayit["id"]])
        self.assertEqual(self.depo.isler, {})
        self.assertFalse(yol.exists())

    def test_taze_kayit_silinmez(self):
        kayit = self.depo.is_ekle(1, "a.pdf", PDF, {})
        self.an[0] += timedelta(hours=23)
        self.assertEqual(self.depo.eskileri_sil(), [])
        self.assertIn(kayit["id"], self.depo.isler)

    def test_isler_yeniden_baslayinca_kalir(self):
        kayit = self.depo.is_ekle(1, "a.pdf", PDF, {})
        yeni = sunucu.Depo(self.ayarlar, kok=Path(self.gecici.name),
                           saat=lambda: self.an[0])
        self.assertIn(kayit["id"], yeni.isler)
        yeni.kapat()


class DegerlendirmeTestleri(unittest.TestCase):
    def test_ayar_sinirlari(self):
        ayar = sunucu.ayar_dogrula({"renk": "mor", "baski": "x",
                                    "kagit": "A5", "kopya": 5000})
        self.assertEqual(ayar, {"renk": "sb", "baski": "tek", "kagit": "A4",
                                "kopya": 999})
        self.assertEqual(sunucu.ayar_dogrula({"kopya": "3"})["kopya"], 3)

    def test_dosya_adi_uzunluk_ve_karakterler(self):
        ad = sunucu.dosya_adi_temizle("a" * 300 + ".pdf")
        self.assertLessEqual(len(ad), sunucu.MAKS_AD_UZUNLUGU + 4)
        self.assertEqual(sunucu.dosya_adi_temizle("rapor:<>?.pdf"),
                         "rapor_.pdf")
        self.assertEqual(sunucu.dosya_adi_temizle(""), "dosya")

    def test_her_alfabedeki_harfler_korunur(self):
        adlar = [
            "İstanbul Şubat Çalışma.pdf",
            "وثيقة للطباعة.pdf",
            "Документ для печати.pdf",
            "صورت حساب.pdf",
            "文档 打印.pdf",
            "Ελληνικό έγγραφο.pdf",
        ]
        for ad in adlar:
            with self.subTest(ad=ad):
                self.assertEqual(sunucu.dosya_adi_temizle(ad), ad)

    def test_yol_ayirici_ve_kontrol_karakterleri_temizlenir(self):
        temizle = sunucu.dosya_adi_temizle
        self.assertEqual(temizle("../gizli.pdf"), "gizli.pdf")
        self.assertEqual(temizle("..\\..\\gizli.pdf"), "gizli.pdf")
        self.assertEqual(temizle("/etc/passwd"), "passwd")
        self.assertEqual(temizle("a\x00b\x1f.pdf"), "a_b_.pdf")
        self.assertEqual(temizle("a:<>?.pdf"), "a_.pdf")

    def test_zip_yol_kacisi(self):
        self.assertIsNone(sunucu._zip_guvenli_ad("../a.pdf"))
        self.assertIsNone(sunucu._zip_guvenli_ad("/etc/a.pdf"))
        self.assertIsNone(sunucu._zip_guvenli_ad("C:/a.pdf"))
        self.assertEqual(sunucu._zip_guvenli_ad("alt/a.pdf"), "alt/a.pdf")


if __name__ == "__main__":
    unittest.main(verbosity=2)
