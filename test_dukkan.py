# -*- coding: utf-8 -*-
"""Çok dükkanlı site sözleşmesinin yerel sahte sunucuyla testleri.

Sözleşme (sürüm 4):
  POST   /api/program/giris    e-posta + şifre + cihaz → anahtar (başlıksız)
  POST   /api/program/cikis    anahtarı sunucudan siler
  GET    /api/dukkan           bilgi "dukkan" nesnesinin içinde
  PUT    /api/dukkan/fiyatlar  dört fiyat + dosya_tamami_renkli + a3_carpani
  PUT    /api/dukkan/hizmetler 7 hizmet anahtarı + acik + duyuru
Hata gövdesi: {"basarili": false, "hata": "..."}.
"""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ayar_yonetimi
import sayac
import sunucu_istemci

FIYATLAR = {
    "tek_yuz": 2.0,
    "tek_yuz_renkli": 10.0,
    "cift_yuz": 3.0,
    "cift_yuz_renkli": 16.0,
    "dosya_tamami_renkli": False,
    "a3_carpani": 2.0,
}
HIZMETLER = {ad: True for ad in sayac.HIZMET_ANAHTARLARI}


class SahteSunucu:
    """Yerel HTTP sunucusu: istekleri kaydeder, hazır yanıtları verir."""

    def __init__(self, yanitlar):
        self.yanitlar = yanitlar  # (yontem, yol) -> (kod, sözlük)
        self.istekler = []
        dis = self

        class Isleyici(BaseHTTPRequestHandler):
            def _isle(self):
                uzunluk = int(self.headers.get("Content-Length") or 0)
                govde = self.rfile.read(uzunluk) if uzunluk else b""
                dis.istekler.append({
                    "yontem": self.command,
                    "yol": self.path,
                    "anahtar": self.headers.get("X-Anahtar"),
                    "govde": govde,
                })
                kod, veri = dis.yanitlar.get(
                    (self.command, self.path.split("?")[0]), (404, {}))
                ham = json.dumps(veri, ensure_ascii=False).encode("utf-8")
                self.send_response(kod)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(ham)))
                self.end_headers()
                self.wfile.write(ham)

            do_GET = _isle
            do_PUT = _isle
            do_POST = _isle
            do_DELETE = _isle

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever,
                                       daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    def istemci(self, anahtar="anahtar"):
        return sunucu_istemci.Istemci(
            f"http://127.0.0.1:{self.port}", anahtar)


class FiyatHizmetTestleri(unittest.TestCase):
    def test_fiyat_gonderisi_sozlesmedeki_alti_alan(self):
        gonderi = ayar_yonetimi.fiyat_gonderisi(FIYATLAR)
        self.assertEqual(set(gonderi), {
            "tek_yuz", "tek_yuz_renkli", "cift_yuz", "cift_yuz_renkli",
            "dosya_tamami_renkli", "a3_carpani"})
        self.assertNotIn("_aciklama", gonderi)
        self.assertEqual(gonderi["a3_carpani"], 2.0)

    def test_fiyatlar_put_ile_gonderilir(self):
        with SahteSunucu({("PUT", "/api/dukkan/fiyatlar"):
                          (200, {"basarili": True})}) as s:
            sonuc = s.istemci().fiyatlari_gonder(
                ayar_yonetimi.fiyat_gonderisi(FIYATLAR))
            self.assertEqual(sonuc, {"basarili": True})
            istek = s.istekler[-1]
            self.assertEqual(istek["yontem"], "PUT")
            self.assertEqual(istek["yol"], "/api/dukkan/fiyatlar")
            self.assertEqual(istek["anahtar"], "anahtar")
            govde = json.loads(istek["govde"])
            self.assertEqual(govde, {
                "tek_yuz": 2.0, "tek_yuz_renkli": 10.0,
                "cift_yuz": 3.0, "cift_yuz_renkli": 16.0,
                "dosya_tamami_renkli": False, "a3_carpani": 2.0})
            self.assertNotIn("anahtar", istek["govde"].decode("utf-8"))

    def test_hizmet_gonderisi_yedi_anahtar_ve_duyuru_siniri(self):
        gonderi = ayar_yonetimi.hizmet_gonderisi({
            "hizmetler": HIZMETLER, "dukkan_acik": True,
            "duyuru": "x" * 250})
        self.assertEqual(set(gonderi), {"hizmetler", "acik", "duyuru"})
        self.assertEqual(set(gonderi["hizmetler"]),
                         {"sb", "renkli", "tek", "cift", "A4", "A3", "foto"})
        self.assertEqual(len(gonderi["duyuru"]), 200)

    def test_hizmetler_put_ile_gonderilir(self):
        govde = ayar_yonetimi.hizmet_gonderisi({
            "hizmetler": HIZMETLER, "dukkan_acik": False,
            "duyuru": "Yarın kapalıyız"})
        with SahteSunucu({("PUT", "/api/dukkan/hizmetler"):
                          (200, {"basarili": True})}) as s:
            s.istemci().hizmetleri_gonder(govde)
            istek = s.istekler[-1]
            self.assertEqual(istek["yol"], "/api/dukkan/hizmetler")
            self.assertEqual(json.loads(istek["govde"]), govde)


class DukkanBilgisiTestleri(unittest.TestCase):
    def test_dukkan_bilgisi_dukkan_nesnesinden_okunur(self):
        with SahteSunucu({("GET", "/api/dukkan"): (200, {
                "basarili": True,
                "dukkan": {
                    "ad": "Merkez Kırtasiye",
                    "kod": "merkez",
                    "acik": True,
                    "duyuru": "Pazar kapalı",
                    "hizmetler": HIZMETLER,
                    "fiyatlar": FIYATLAR,
                    "fiyat_zamani": "2026-11-17T10:00:00",
                }})}) as s:
            bilgi = s.istemci().dukkan_bilgisi()
            self.assertEqual(bilgi["ad"], "Merkez Kırtasiye")
            self.assertEqual(bilgi["kod"], "merkez")
            self.assertTrue(bilgi["acik"])
            self.assertEqual(bilgi["hizmetler"], HIZMETLER)
            self.assertEqual(bilgi["fiyatlar"], FIYATLAR)
            self.assertEqual(bilgi["fiyat_zamani"], "2026-11-17T10:00:00")

    def test_duz_yanit_artik_okunmaz(self):
        with SahteSunucu({("GET", "/api/dukkan"): (200, {
                "ad": "Köşe Fotokopi"})}) as s:
            self.assertEqual(s.istemci().dukkan_bilgisi(), {"ad": ""})

    def test_dukkan_ucu_yoksa_bos_ad(self):
        with SahteSunucu({("GET", "/api/dukkan"):
                          (404, {"basarili": False, "hata": "yok"})}) as s:
            self.assertEqual(s.istemci().dukkan_bilgisi(), {"ad": ""})


class GirisTestleri(unittest.TestCase):
    def test_giris_anahtarsiz_istek_ve_cihaz_adi(self):
        with SahteSunucu({("POST", "/api/program/giris"): (200, {
                "basarili": True,
                "anahtar": "cihaz-anahtari",
                "dukkan": {"ad": "Merkez"},
        })}) as s:
            sonuc = s.istemci("eski").giris_yap(
                "dukkan@ornek.com", "parola", "KASA-PC")
            self.assertEqual(sonuc["anahtar"], "cihaz-anahtari")
            self.assertEqual(sonuc["dukkan"]["ad"], "Merkez")
            istek = s.istekler[-1]
            self.assertIsNone(istek["anahtar"])
            self.assertEqual(json.loads(istek["govde"]), {
                "eposta": "dukkan@ornek.com", "sifre": "parola",
                "cihaz": "KASA-PC"})
            self.assertNotIn(b"cihaz-anahtari", istek["govde"])

    def test_giris_yanitinda_anahtar_yoksa_hata(self):
        with SahteSunucu({("POST", "/api/program/giris"):
                          (200, {"basarili": True})}) as s:
            with self.assertRaises(sunucu_istemci.SunucuHatasi):
                s.istemci().giris_yap("a@b.com", "x", "PC")

    def test_cikis_anahtarli_istek(self):
        with SahteSunucu({("POST", "/api/program/cikis"):
                          (200, {"basarili": True})}) as s:
            self.assertTrue(s.istemci("cihaz-anahtari").cikis_yap())
            istek = s.istekler[-1]
            self.assertEqual(istek["anahtar"], "cihaz-anahtari")
            self.assertEqual(istek["yol"], "/api/program/cikis")

    def test_cikis_401_ise_zaten_cikilmis_sayilir(self):
        with SahteSunucu({("POST", "/api/program/cikis"):
                          (401, {"basarili": False, "hata": "geçersiz"})}) as s:
            self.assertTrue(s.istemci().cikis_yap())


class AdresTestleri(unittest.TestCase):
    def test_sema_yoksa_https_eklenir(self):
        self.assertEqual(sunucu_istemci.adres_duzenle("copyg.tech"),
                         "https://copyg.tech")
        self.assertEqual(sunucu_istemci.adres_duzenle(" copyg.tech/ "),
                         "https://copyg.tech")

    def test_acik_sema_korunur(self):
        self.assertEqual(sunucu_istemci.adres_duzenle("http://127.0.0.1:9"),
                         "http://127.0.0.1:9")
        self.assertEqual(sunucu_istemci.adres_duzenle("https://x.test/"),
                         "https://x.test")

    def test_disaridaki_http_giris_reddedilir(self):
        istemci = sunucu_istemci.Istemci("http://ornek.test", "")
        with self.assertRaises(sunucu_istemci.BaglantiHatasi) as baglam:
            istemci.giris_yap("a@b.com", "parola", "PC")
        self.assertIn("Güvenli olmayan adres", str(baglam.exception))

    def test_yerel_http_giris_serbest(self):
        self.assertFalse(
            sunucu_istemci.guvensiz_http_mi("http://127.0.0.1:8765"))
        self.assertFalse(
            sunucu_istemci.guvensiz_http_mi("http://localhost:8765"))
        self.assertTrue(
            sunucu_istemci.guvensiz_http_mi("http://copyg.tech"))
        self.assertFalse(
            sunucu_istemci.guvensiz_http_mi("https://copyg.tech"))


class QrAdresiTestleri(unittest.TestCase):
    """C1: dükkâna asılan QR, dükkânın kendi sayfasına (/d/<kod>) gider."""

    def test_sunucunun_bildirdigi_sayfa_kullanilir(self):
        bilgi = {"ad": "Merkez", "sayfa": "https://copyg.tech/d/abcd1234"}
        self.assertEqual(
            sunucu_istemci.dukkan_sayfasi(bilgi, "https://copyg.tech"),
            "https://copyg.tech/d/abcd1234")

    def test_semasiz_ve_www_adres_ayni_alan_sayilir(self):
        bilgi = {"sayfa": "https://copyg.tech/d/abcd1234"}
        for adres in ("copyg.tech", "https://www.copyg.tech/"):
            with self.subTest(adres=adres):
                self.assertEqual(
                    sunucu_istemci.dukkan_sayfasi(bilgi, adres),
                    "https://copyg.tech/d/abcd1234")

    def test_guvenilmeyen_adres_reddedilir(self):
        sunucu = "https://copyg.tech"
        for sayfa in ("https://baska.example/d/abcd1234",
                      "http://copyg.tech/d/abcd1234",
                      "javascript:alert(1)",
                      "", "   ", None, 42):
            with self.subTest(sayfa=sayfa):
                self.assertIsNone(sunucu_istemci.dukkan_sayfasi(
                    {"sayfa": sayfa}, sunucu))
        for bilgi in (None, "metin", {}, {"ad": "Merkez"}):
            with self.subTest(bilgi=bilgi):
                self.assertIsNone(
                    sunucu_istemci.dukkan_sayfasi(bilgi, sunucu))

    def test_yerel_denemede_http_kabul(self):
        self.assertEqual(
            sunucu_istemci.dukkan_sayfasi(
                {"sayfa": "http://127.0.0.1:8765/d/abcd1234"},
                "http://127.0.0.1:8765"),
            "http://127.0.0.1:8765/d/abcd1234")

    def test_dukkan_bilgisinden_sayfa_alinir(self):
        with SahteSunucu({("GET", "/api/dukkan"): (200, {
                "basarili": True,
                "dukkan": {"ad": "Merkez",
                           "sayfa": "http://127.0.0.1/d/abcd1234"}})}) as s:
            istemci = s.istemci()
            bilgi = istemci.dukkan_bilgisi()
            self.assertEqual(
                sunucu_istemci.dukkan_sayfasi(bilgi, istemci.adres),
                "http://127.0.0.1/d/abcd1234")

    def test_giris_yanitindan_sayfa_alinir(self):
        with SahteSunucu({("POST", "/api/program/giris"): (200, {
                "basarili": True, "anahtar": "k",
                "dukkan": {"ad": "Merkez",
                           "sayfa": "http://127.0.0.1/d/abcd1234"}})}) as s:
            istemci = s.istemci("")
            sonuc = istemci.giris_yap("a@b.com", "parola", "PC")
            self.assertEqual(
                sunucu_istemci.dukkan_sayfasi(sonuc["dukkan"], istemci.adres),
                "http://127.0.0.1/d/abcd1234")


class IsAlanRolTestleri(unittest.TestCase):
    """C3: sunucu bu bilgisayarın iş alan olup olmadığını söyler."""

    def test_is_listesi_rolu_okunur(self):
        with SahteSunucu({("GET", "/api/isler"): (200, {
                "basarili": True, "isler": [], "is_alici": False,
                "alici_cihaz": "Kasa PC"})}) as s:
            istemci = s.istemci()
            self.assertEqual(istemci.isleri_listele(), [])
            self.assertIs(istemci.alici, False)
            self.assertEqual(istemci.alici_cihaz, "Kasa PC")

    def test_eski_sunucuda_rol_bilinmez(self):
        with SahteSunucu({("GET", "/api/isler"): (200, {
                "basarili": True, "isler": []})}) as s:
            istemci = s.istemci()
            istemci.isleri_listele()
            self.assertIsNone(istemci.alici)
            self.assertIsNone(istemci.alici_cihaz)

    def test_dukkan_bilgisi_rolu_tasir(self):
        with SahteSunucu({("GET", "/api/dukkan"): (200, {
                "basarili": True,
                "dukkan": {"ad": "Merkez", "is_alici": False,
                           "alici_cihaz": "Kasa PC"}})}) as s:
            bilgi = s.istemci().dukkan_bilgisi()
            self.assertIs(bilgi["is_alici"], False)
            self.assertEqual(bilgi["alici_cihaz"], "Kasa PC")


class SiteHizmetTestleri(unittest.TestCase):
    def test_panelde_kapatilan_hizmet_yerelde_kapali_kalir(self):
        mevcut = {ad: True for ad in sayac.HIZMET_ANAHTARLARI}
        bilgi = {
            "ad": "Merkez",
            "hizmetler": dict(mevcut, sb=False, foto=False),
            "acik": False, "duyuru": "Bugün kapalıyız",
        }
        ayarlar = {"hizmetler": mevcut, "dukkan_acik": True, "duyuru": ""}
        ayarlar.update(ayar_yonetimi.site_hizmet_ayarlari(bilgi, mevcut))
        # Program açılınca bu değerleri siteye geri gönderse bile panelde
        # kapatılan hizmet yeniden açılmamalı.
        gonderi = ayar_yonetimi.hizmet_gonderisi(ayarlar)
        self.assertFalse(gonderi["hizmetler"]["sb"])
        self.assertFalse(gonderi["hizmetler"]["foto"])
        self.assertFalse(gonderi["acik"])
        self.assertEqual(gonderi["duyuru"], "Bugün kapalıyız")

    def test_eksik_ve_bozuk_alanlar_yok_sayilir(self):
        self.assertEqual(ayar_yonetimi.site_hizmet_ayarlari({}), {})
        self.assertEqual(ayar_yonetimi.site_hizmet_ayarlari(
            {"hizmetler": {"sb": "evet"}, "acik": 1, "duyuru": 5}), {})
        self.assertEqual(ayar_yonetimi.site_hizmet_ayarlari(None), {})

    def test_duyuru_iki_yuz_karakterde_kesilir(self):
        degisiklik = ayar_yonetimi.site_hizmet_ayarlari(
            {"duyuru": "x" * 250})
        self.assertEqual(len(degisiklik["duyuru"]), 200)


class HataTestleri(unittest.TestCase):
    def _hata(self, kod, govde):
        with SahteSunucu({("GET", "/api/isler"): (kod, govde)}) as s:
            with self.assertRaises(sunucu_istemci.SunucuHatasi) as baglam:
                s.istemci().isleri_listele()
            return baglam.exception

    def test_400_hata_mesaji_tasinir(self):
        hata = self._hata(400, {"basarili": False, "hata": "eksik alan"})
        self.assertEqual(hata.kod, 400)
        self.assertIn("eksik alan", hata.mesaj)

    def test_401_yetki_hatasi(self):
        hata = self._hata(401, {"basarili": False, "hata": "anahtar yok"})
        self.assertIsInstance(hata, sunucu_istemci.YetkiHatasi)
        self.assertEqual(hata.kod, 401)

    def test_403_durum_bekliyor(self):
        hata = self._hata(403, {"basarili": False, "hata": "onay yok",
                                "durum": "bekliyor"})
        self.assertIsInstance(hata, sunucu_istemci.YetkiHatasi)
        self.assertEqual(hata.durum, "bekliyor")

    def test_403_durum_yoksa_none(self):
        hata = self._hata(403, {"basarili": False, "hata": "onay yok"})
        self.assertIsNone(hata.durum)

    def test_404_ve_429_kodlari(self):
        self.assertEqual(self._hata(404, {"hata": "yok"}).kod, 404)
        hata = self._hata(429, {"basarili": False, "hata": "çok deneme"})
        self.assertEqual(hata.kod, 429)
        self.assertNotIsInstance(hata, sunucu_istemci.YetkiHatasi)

    def test_200_basarili_false_hata_verir(self):
        with SahteSunucu({("GET", "/api/isler"): (200, {
                "basarili": False, "hata": "olmadı"})}) as s:
            with self.assertRaises(sunucu_istemci.SunucuHatasi):
                s.istemci().isleri_listele()

    def test_sunucu_kapaliysa_baglanti_hatasi(self):
        with SahteSunucu({}) as s:
            port = s.port
        istemci = sunucu_istemci.Istemci(f"http://127.0.0.1:{port}", "k")
        with self.assertRaises(sunucu_istemci.BaglantiHatasi):
            istemci.dukkan_bilgisi()


if __name__ == "__main__":
    unittest.main()
