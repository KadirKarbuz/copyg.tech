# -*- coding: utf-8 -*-
"""Program ⇄ sunucu bağlantısının otomatik testleri.

Ağ dışına çıkmaz: ya sahte bir istemci ya da bu bilgisayarda açılan
geçici bir sunucu kullanılır. Yazıcıya gerçek baskı gönderilmez.

Çalıştırma (proje kökünde):
    python -m unittest test_baglanti -v
"""

import http.client
import json
import sys
import tempfile
import threading
import unittest
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))

import qr_kod
import sunucu_istemci
import sunucu_senkron
import yerel_kayit
from sunucu import sunucu

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


class SahteIstemci:
    """Bellekte iş tutan, ağa çıkmayan istemci."""

    def __init__(self, isler, icerikler):
        self.isler = {k["id"]: dict(k) for k in isler}
        self.icerikler = dict(icerikler)
        self.silme_hatasi = None
        self.silme_denemeleri = []
        self.indirme_hatasi = None
        self.indirme_denemeleri = []

    def isleri_listele(self, durum="bekliyor"):
        return [dict(k) for k in self.isler.values()
                if durum is None or k.get("durum") == durum]

    def dosya_indir(self, kayit, hedef_klasor):
        self.indirme_denemeleri.append(kayit["id"])
        if self.indirme_hatasi:
            raise self.indirme_hatasi
        hedef_klasor = Path(hedef_klasor)
        hedef_klasor.mkdir(parents=True, exist_ok=True)
        hedef = hedef_klasor / (kayit["id"][:12] + "_" + kayit["dosya"])
        hedef.write_bytes(self.icerikler[kayit["id"]])
        return hedef

    def is_sil(self, is_id):
        self.silme_denemeleri.append(is_id)
        if self.silme_hatasi:
            hata = self.silme_hatasi
            self.silme_hatasi = None  # yalnızca bu deneme başarısız olsun
            raise hata
        if is_id not in self.isler:
            raise sunucu_istemci.SunucuHatasi("İş bulunamadı.", 404)
        del self.isler[is_id]


def is_kaydi(is_id, ad="a.pdf", boyut=None, sira=1, ayar=None):
    return {"id": is_id, "sira": sira, "dosya": ad,
            "boyut": len(PDF) if boyut is None else boyut,
            "ayar": ayar or {"renk": "sb", "baski": "tek", "kagit": "A4",
                             "kopya": 1},
            "durum": "bekliyor", "tarih": "2026-11-16",
            "olusturma": "2026-11-16T10:00:00"}


class SenkronTestleri(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.yerel = yerel_kayit.YerelKayit(
            Path(self.gecici.name) / "program_verisi")

    def tearDown(self):
        self.gecici.cleanup()

    def _senkron(self, isler, icerikler, saat=None):
        istemci = SahteIstemci(isler, icerikler)
        return istemci, sunucu_senkron.IsSenkronu(istemci, self.yerel,
                                                  saat=saat)

    def test_indirir_ve_hemen_sunucudan_siler(self):
        is_id = uuid.uuid4().hex
        istemci, senkron = self._senkron([is_kaydi(is_id)],
                                         {is_id: PDF})
        sonuc = senkron.yokla()
        self.assertEqual(len(sonuc["yeni"]), 1)
        self.assertIsNone(sonuc["sorun"])
        self.assertNotIn(is_id, istemci.isler)
        kayit = self.yerel.kayit(is_id)
        self.assertIsNotNone(kayit)
        self.assertTrue(kayit["sunucudan_silindi"])
        self.assertEqual(Path(kayit["indirilen"]).read_bytes(), PDF)

    def test_ayni_is_iki_kez_tabloya_dusmez(self):
        is_id = uuid.uuid4().hex
        istemci, senkron = self._senkron([is_kaydi(is_id)],
                                         {is_id: PDF})
        # İlk yoklamada silme başarısız: iş sunucuda kalır.
        istemci.silme_hatasi = sunucu_istemci.BaglantiHatasi("koptu")
        self.assertEqual(len(senkron.yokla()["yeni"]), 1)
        self.assertIn(is_id, istemci.isler)
        self.assertFalse(self.yerel.kayit(is_id)["sunucudan_silindi"])
        # İkinci yoklama: silme yeniden denenir, iş ikinci kez eklenmez.
        sonuc = senkron.yokla()
        self.assertEqual(sonuc["yeni"], [])
        self.assertEqual(len(self.yerel.isler), 1)
        self.assertNotIn(is_id, istemci.isler)
        self.assertTrue(self.yerel.kayit(is_id)["sunucudan_silindi"])
        self.assertEqual(len(istemci.silme_denemeleri), 2)

    def test_404_zaten_silinmis_sayilir(self):
        is_id = uuid.uuid4().hex
        istemci, senkron = self._senkron([is_kaydi(is_id)],
                                         {is_id: PDF})
        istemci.silme_hatasi = sunucu_istemci.SunucuHatasi("yok", 404)
        sonuc = senkron.yokla()
        self.assertIsNone(sonuc["sorun"])
        self.assertTrue(self.yerel.kayit(is_id)["sunucudan_silindi"])

    def test_boyut_uyusmazsa_kayit_acilmaz_ve_sunucuda_kalir(self):
        is_id = uuid.uuid4().hex
        istemci, senkron = self._senkron(
            [is_kaydi(is_id, boyut=len(PDF) + 100)], {is_id: PDF})
        sonuc = senkron.yokla()
        self.assertEqual(sonuc["yeni"], [])
        self.assertIn("doğrulanamadı", sonuc["sorun"])
        self.assertFalse(self.yerel.var_mi(is_id))
        self.assertIn(is_id, istemci.isler)
        self.assertFalse((self.yerel.dosyalar / is_id).exists())

    def test_ayarlar_ve_sira_korunur(self):
        is_id = uuid.uuid4().hex
        ayar = {"renk": "renkli", "baski": "cift", "kagit": "A3",
                "kopya": 7}
        _, senkron = self._senkron(
            [is_kaydi(is_id, sira=42, ayar=ayar)], {is_id: PDF})
        senkron.yokla()
        kayit = self.yerel.kayit(is_id)
        self.assertEqual(kayit["sira"], 42)
        self.assertEqual(kayit["ayar"], ayar)

    def test_ust_uste_hatadan_sonra_seyrek_denenir(self):
        is_id = uuid.uuid4().hex
        an = [1000.0]
        istemci, senkron = self._senkron(
            [is_kaydi(is_id, sira=5)], {is_id: PDF}, saat=lambda: an[0])
        istemci.indirme_hatasi = sunucu_istemci.SunucuHatasi("bozuk", 500)

        # Eşiğe kadar her yoklamada denenir; henüz tabloda gösterilmez.
        for deneme in range(1, sunucu_senkron.BASARISIZ_ESIGI):
            sonuc = senkron.yokla()
            self.assertEqual(sonuc["yeni"], [])
            self.assertEqual(sonuc["alinamayan"], [])
            self.assertEqual(len(istemci.indirme_denemeleri), deneme)

        # Eşikteki hata işi tabloya taşır.
        sonuc = senkron.yokla()
        self.assertEqual(len(sonuc["alinamayan"]), 1)
        bilgi = sonuc["alinamayan"][0]
        self.assertEqual(bilgi["id"], is_id)
        self.assertEqual(bilgi["dosya"], "a.pdf")
        self.assertEqual(len(istemci.indirme_denemeleri), 3)

        # Bekleme süresi dolmadan bir daha denenmez.
        istemci.indirme_hatasi = None
        sonuc = senkron.yokla()
        self.assertEqual(sonuc["yeni"], [])
        self.assertEqual(len(istemci.indirme_denemeleri), 3)
        self.assertEqual(len(sonuc["alinamayan"]), 1)

        # Süre dolunca indirilir, sayaç ve yer tutucu temizlenir.
        an[0] += sunucu_senkron.ILK_BEKLEME_SANIYE + 1
        sonuc = senkron.yokla()
        self.assertEqual(len(sonuc["yeni"]), 1)
        self.assertNotIn(is_id, senkron.hatalar)
        self.assertEqual(sonuc["alinamayan"], [])

    def test_her_hatada_bekleme_ikiye_katlanir(self):
        is_id = uuid.uuid4().hex
        an = [0.0]
        istemci, senkron = self._senkron(
            [is_kaydi(is_id)], {is_id: PDF}, saat=lambda: an[0])
        istemci.indirme_hatasi = sunucu_istemci.SunucuHatasi("bozuk", 500)
        for _ in range(sunucu_senkron.BASARISIZ_ESIGI):
            an[0] += 1000
            senkron.yokla()
        ilk = senkron.hatalar[is_id]["sonra"] - an[0]
        self.assertEqual(ilk, sunucu_senkron.ILK_BEKLEME_SANIYE)
        an[0] += 1000
        senkron.yokla()
        ikinci = senkron.hatalar[is_id]["sonra"] - an[0]
        self.assertEqual(ikinci, sunucu_senkron.ILK_BEKLEME_SANIYE * 2)


class UctanUcaTestleri(unittest.TestCase):
    """Gerçek (yerel) sunucu ile: yükle → indir → doğrula → sil."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name)
        self.ayarlar = dict(sunucu.VARSAYILAN_AYARLAR)
        self.ayarlar.update({"saatlik_ip_limiti": 100})
        self.depo = sunucu.Depo(self.ayarlar, kok=self.kok)
        self.sunucu = sunucu.UygulamaSunucusu(
            "127.0.0.1", 0, self.depo, self.ayarlar)
        self.port = self.sunucu.server_address[1]
        threading.Thread(target=self.sunucu.serve_forever,
                         daemon=True).start()
        self.yerel = yerel_kayit.YerelKayit(self.kok / "program_verisi")

    def tearDown(self):
        self.sunucu._temizlik_dur = False
        self.sunucu.shutdown()
        self.sunucu.server_close()
        self.depo.kapat()  # Windows açık veritabanı dosyasını silmez
        self.gecici.cleanup()

    def _yukle(self, ad, veri):
        sinir = "----t" + uuid.uuid4().hex
        govde = (
            f"--{sinir}\r\nContent-Disposition: form-data; name=\"dosya\"; "
            f"filename=\"{ad}\"\r\nContent-Type: application/octet-stream"
            f"\r\n\r\n").encode() + veri + (
            f"\r\n--{sinir}\r\nContent-Disposition: form-data; "
            f"name=\"ayarlar\"\r\n\r\n"
            f"{json.dumps({'renk': 'sb', 'baski': 'tek', 'kagit': 'A4', 'kopya': 2})}"
            f"\r\n--{sinir}--\r\n").encode()
        baglanti = http.client.HTTPConnection("127.0.0.1", self.port,
                                              timeout=10)
        baglanti.request("POST", "/api/yukle", govde, {
            "Content-Type": f"multipart/form-data; boundary={sinir}"})
        cevap = baglanti.getresponse()
        veri_json = json.loads(cevap.read().decode())
        baglanti.close()
        self.assertEqual(cevap.status, 200, veri_json)
        return veri_json["isler"][0]["id"]

    def test_yukle_indir_dogrula_sil(self):
        veri = PDF + b"% yedek" * 1000
        is_id = self._yukle("musteri.pdf", veri)
        istemci = sunucu_istemci.Istemci(
            f"http://127.0.0.1:{self.port}",
            sunucu.VARSAYILAN_AYARLAR["gizli_anahtar"])
        senkron = sunucu_senkron.IsSenkronu(istemci, self.yerel)

        sonuc = senkron.yokla()
        self.assertEqual(len(sonuc["yeni"]), 1, sonuc)
        self.assertEqual(Path(sonuc["yeni"][0]["indirilen"]).read_bytes(), veri)
        self.assertEqual(istemci.isleri_listele("bekliyor"), [])
        self.assertEqual(self.depo.isler, {})

        # İkinci yoklama boş: aynı iş tekrar düşmez.
        self.assertEqual(senkron.yokla()["yeni"], [])

    def test_baski_kaydi_loga_yazilir(self):
        satir = {"sira": 5, "dosya": "a.pdf", "renk_modu": "Siyah-Beyaz",
                 "baski": "Tek Yüz", "kagit": "A4", "kopya": 2, "yuz": 3,
                 "yaprak": 2, "fiyat": 12.5, "sunucu_id": "abc"}
        kayit = yerel_kayit.baski_kaydi(satir, "Yazıcı", True)
        self.yerel.baski_kaydet(kayit)
        satirlar = self.yerel.log_dosyasi.read_text(
            encoding="utf-8").strip().splitlines()
        self.assertEqual(len(satirlar), 1)
        okunan = json.loads(satirlar[0])
        self.assertEqual(okunan["sunucu_id"], "abc")
        self.assertEqual(okunan["sonuc"], "basarili")
        self.assertEqual(okunan["sira"], 5)


class QrTestleri(unittest.TestCase):
    METIN = "https://copyg.tech"

    def test_boyut_ve_bulucular(self):
        matris = qr_kod.qr_matrisi(self.METIN)
        # 17 bayt -> 2. sürüm -> 17 + 2*4 = 25 hücre
        self.assertEqual(len(matris), 25)
        for x, y in ((0, 0), (18, 0), (0, 18)):
            for dy in range(7):
                for dx in range(7):
                    kenar = max(abs(dx - 3), abs(dy - 3))
                    self.assertEqual(matris[y + dy][x + dx],
                                     kenar not in (2,), (x, y, dx, dy))

    def test_bicim_bilgisi_dogru(self):
        # M düzeyi + maske 0'ın bilinen biçim bitleri
        self.assertEqual(qr_kod._bicim_bitleri(0), 0x5412)

    def test_reed_solomon_kokleri(self):
        surum = qr_kod._surum_sec(self.METIN)
        kodlar = qr_kod._veri_kodlari(self.METIN, surum)
        for veri, ec in qr_kod._bloklar(kodlar, surum):
            kok = 1  # α^0, α^1, ... (üretici polinomun kökleri)
            for i in range(len(ec)):
                toplam = 0
                for bayt in veri + ec:
                    toplam = qr_kod.gf_carp(toplam, kok) ^ bayt
                self.assertEqual(toplam, 0, f"blok kökü {i}")
                kok = qr_kod.gf_carp(kok, 0x02)

    def test_uzun_metin_reddedilir(self):
        with self.assertRaises(ValueError):
            qr_kod.qr_matrisi("a" * 200)

    def test_html_uretir(self):
        html = qr_kod.qr_html(self.METIN)
        self.assertIn("<table>", html)
        self.assertIn(self.METIN, html)
        self.assertIn("td.s", html)



class YerelBudamaTestleri(unittest.TestCase):
    """D3: basılmış ve sunucudan silinmiş, 30 günden eski kayıtlar budanır."""

    SIMDI = datetime(2026, 11, 22, 12, 0, 0)

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name) / "program_verisi"
        self.yerel = yerel_kayit.YerelKayit(self.kok)

    def tearDown(self):
        self.gecici.cleanup()

    def _kayit(self, harf, **alanlar):
        is_id = harf * 32
        klasor = self.yerel.dosyalar / is_id
        klasor.mkdir(parents=True)
        dosya = klasor / "odev.pdf"
        dosya.write_bytes(PDF)
        self.assertTrue(self.yerel.ekle(is_kaydi(is_id, "odev.pdf"), dosya))
        self.yerel.guncelle(is_id, **alanlar)
        return is_id

    def test_eski_basilmis_kayitlar_budanir(self):
        once = lambda gun: (self.SIMDI - timedelta(days=gun)).isoformat(
            timespec="seconds")
        a = self._kayit("a", durum="basildi", sunucudan_silindi=True,
                        eklendi=once(40))
        b = self._kayit("b", durum="basildi", sunucudan_silindi=True,
                        eklendi=once(10))
        c = self._kayit("c", durum="bekliyor", eklendi=once(40))
        d = self._kayit("d", durum="basildi", sunucudan_silindi=False,
                        eklendi=once(40))
        e = self._kayit("e", durum="basildi", sunucudan_silindi=True,
                        eklendi="bozuk")
        f = self._kayit("f", durum="silindi", sunucudan_silindi=True,
                        eklendi=once(40))

        self.assertEqual(self.yerel.eskileri_buda(simdi=self.SIMDI), 2)

        yeniden = yerel_kayit.YerelKayit(self.kok)
        for is_id in (a, f):
            self.assertFalse(yeniden.var_mi(is_id))
            self.assertFalse((self.yerel.dosyalar / is_id).exists())
        for is_id in (b, c, d, e):
            self.assertTrue(yeniden.var_mi(is_id), is_id[0])
        self.assertEqual(self.yerel.eskileri_buda(simdi=self.SIMDI), 0)


class ElleSiraTestleri(unittest.TestCase):
    """D10: elle eklenen işler günlük E-1, E-2… numarası alır."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name) / "program_verisi"
        self.yerel = yerel_kayit.YerelKayit(self.kok)

    def tearDown(self):
        self.gecici.cleanup()

    def test_gun_icinde_artar_ertesi_gun_sifirlanir(self):
        bugun = date(2026, 11, 22)
        self.assertEqual([self.yerel.elle_sira_al(bugun) for _ in range(3)],
                         ["E-1", "E-2", "E-3"])
        self.assertEqual(self.yerel.elle_sira_al(date(2026, 11, 23)), "E-1")

    def test_yeniden_acilinca_surer(self):
        bugun = date(2026, 11, 22)
        self.yerel.elle_sira_al(bugun)
        self.yerel.elle_sira_al(bugun)
        yeniden = yerel_kayit.YerelKayit(self.kok)
        self.assertEqual(yeniden.elle_sira_al(bugun), "E-3")

    def test_bozuk_dosyada_birden_baslar(self):
        (self.kok / "elle_sira.json").write_text("bozuk", encoding="utf-8")
        self.assertEqual(self.yerel.elle_sira_al(date(2026, 11, 22)), "E-1")
        (self.kok / "elle_sira.json").write_text('{"tarih": 5, "son": "x"}',
                                                  encoding="utf-8")
        self.assertEqual(self.yerel.elle_sira_al(date(2026, 11, 22)), "E-1")


class HataGunluguTestleri(unittest.TestCase):
    """D11: beklenmeyen hatalar program_verisi/hata.log dosyasına yazılır."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name) / "program_verisi"
        self.yerel = yerel_kayit.YerelKayit(self.kok)
        self.log = self.kok / "hata.log"

    def tearDown(self):
        self.gecici.cleanup()

    @staticmethod
    def _hata(mesaj="deneme"):
        try:
            raise ValueError(mesaj)
        except ValueError as e:
            return e

    def test_hata_satiri_yazilir(self):
        self.yerel.hata_kaydet("sayim", self._hata())
        satir = json.loads(self.log.read_text(encoding="utf-8")
                           .strip().splitlines()[-1])
        self.assertEqual(satir["tur"], "ValueError")
        self.assertEqual(satir["mesaj"], "deneme")
        self.assertEqual(satir["yer"], "sayim")
        self.assertIn("ValueError", satir["iz"])
        self.assertIn("tarih", satir)

    def test_buyuyunce_dondurulur(self):
        for i in range(10):
            self.yerel.hata_kaydet("sayim", self._hata(f"deneme {i}"),
                                   en_cok_bayt=200)
        eski = self.kok / "hata.log.1"
        self.assertTrue(eski.is_file())
        satirlar = self.log.read_text(encoding="utf-8").strip().splitlines()
        self.assertLess(len(satirlar), 10)
        for satir in satirlar + eski.read_text(
                encoding="utf-8").strip().splitlines():
            json.loads(satir)

    def test_yazilamazsa_hata_firlatmaz(self):
        self.yerel.klasor = Path(self.gecici.name) / "yok" / "yok"
        self.yerel.hata_kaydet("sayim", self._hata())   # istisna yok


class SilinenlerTestleri(unittest.TestCase):
    """C5: basılmamış site işi silinince dosya 7 gün 'silinenler'de durur."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name) / "program_verisi"
        self.yerel = yerel_kayit.YerelKayit(self.kok)

    def tearDown(self):
        self.gecici.cleanup()

    def _indirilmis_is(self, is_id, sira=7, silindi=True):
        klasor = self.yerel.dosyalar / is_id
        klasor.mkdir(parents=True)
        dosya = klasor / "odev.pdf"
        dosya.write_bytes(PDF)
        self.assertTrue(self.yerel.ekle(is_kaydi(is_id, "odev.pdf", sira=sira),
                                        dosya))
        if silindi:
            self.yerel.sunucudan_silindi(is_id)
        return dosya

    def test_dosya_silinenlere_tasinir_ve_kayit_kalir(self):
        self._indirilmis_is("a" * 32)
        hedef = self.yerel.silinenlere_tasi("a" * 32)
        self.assertIsNotNone(hedef)
        self.assertFalse((self.yerel.dosyalar / ("a" * 32)).exists())
        self.assertEqual(hedef.parent, self.yerel.silinenler)
        self.assertIn("sira7", hedef.name)
        self.assertEqual(len(list(hedef.glob("*odev.pdf"))), 1)
        bilgi = json.loads((hedef / "bilgi.json").read_text(encoding="utf-8"))
        self.assertEqual(bilgi["sira"], 7)
        self.assertEqual(bilgi["dosya"], "odev.pdf")
        # Kayıt kalır: aynı iş yeniden indirilmez, açılışta tabloya gelmez
        self.assertTrue(self.yerel.var_mi("a" * 32))
        self.assertEqual(self.yerel.kayit("a" * 32)["durum"], "silindi")
        self.assertEqual(self.yerel.bekleyenler(), [])
        yeniden = yerel_kayit.YerelKayit(self.kok)
        self.assertEqual(yeniden.kayit("a" * 32)["durum"], "silindi")
        self.assertEqual(yeniden.bekleyenler(), [])

    def test_sunucudan_silme_tekrari_surer(self):
        self._indirilmis_is("b" * 32, silindi=False)
        self.yerel.silinenlere_tasi("b" * 32)
        self.assertIn("b" * 32, self.yerel.silinmemisler())

    def test_bilinmeyen_is_hata_vermez(self):
        self.assertIsNone(self.yerel.silinenlere_tasi("c" * 32))

    def test_yedi_gunden_eskiler_temizlenir(self):
        from datetime import datetime, timedelta
        simdi = datetime(2026, 11, 20, 12, 0, 0)
        self._indirilmis_is("d" * 32, sira=1)
        self._indirilmis_is("e" * 32, sira=2)
        eski = self.yerel.silinenlere_tasi(
            "d" * 32, simdi=simdi - timedelta(days=8))
        yeni = self.yerel.silinenlere_tasi(
            "e" * 32, simdi=simdi - timedelta(days=1))
        self.assertEqual(self.yerel.silinenleri_temizle(simdi=simdi), 1)
        self.assertFalse(eski.exists())
        self.assertTrue(yeni.exists())

    def test_temizlik_klasor_yokken_sifir(self):
        self.assertEqual(self.yerel.silinenleri_temizle(), 0)



class IkiBilgisayarTestleri(unittest.TestCase):
    """C3: aynı dükkânda iki bilgisayar aynı anda yoklasa da iş tek
    bilgisayara düşer (gerçek yerel sunucu, iki cihaz anahtarı)."""

    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name)
        self.ayarlar = dict(sunucu.VARSAYILAN_AYARLAR)
        self.ayarlar.update({"saatlik_ip_limiti": 100})
        self.depo = sunucu.Depo(self.ayarlar, kok=self.kok)
        self.sunucu = sunucu.UygulamaSunucusu(
            "127.0.0.1", 0, self.depo, self.ayarlar)
        self.port = self.sunucu.server_address[1]
        threading.Thread(target=self.sunucu.serve_forever,
                         daemon=True).start()
        self.dukkan_id = self.depo.dukkan_kaydet(
            "Deneme", "d@ornek.com", "dukkan-sifresi-1", "+90 533 0000000",
            "Gazimağusa")
        self.depo.dukkan_durum_ayarla(self.dukkan_id, "onayli")
        self.kod = self.depo.dukkan_getir(self.dukkan_id)["kod"]

    def tearDown(self):
        self.sunucu._temizlik_dur = False
        self.sunucu.shutdown()
        self.sunucu.server_close()
        self.depo.kapat()  # Windows açık veritabanı dosyasını silmez
        self.gecici.cleanup()

    def _yukle(self, ad):
        sinir = "----t" + uuid.uuid4().hex
        govde = (
            f"--{sinir}\r\nContent-Disposition: form-data; name=\"dosya\"; "
            f"filename=\"{ad}\"\r\nContent-Type: application/pdf\r\n\r\n"
        ).encode() + PDF + f"\r\n--{sinir}--\r\n".encode()
        baglanti = http.client.HTTPConnection("127.0.0.1", self.port,
                                              timeout=10)
        baglanti.request("POST", f"/api/d/{self.kod}/yukle", govde, {
            "Content-Type": f"multipart/form-data; boundary={sinir}"})
        cevap = baglanti.getresponse()
        cevap.read()
        baglanti.close()
        self.assertEqual(cevap.status, 200)

    def _bilgisayar(self, ad):
        anahtar = self.depo.anahtar_yenile(self.dukkan_id, ad)
        istemci = sunucu_istemci.Istemci(f"http://127.0.0.1:{self.port}",
                                         anahtar)
        yerel = yerel_kayit.YerelKayit(self.kok / ad)
        return sunucu_senkron.IsSenkronu(istemci, yerel)

    def test_es_zamanli_yoklamada_is_tek_bilgisayara_duser(self):
        bilgisayarlar = [self._bilgisayar("kasa"), self._bilgisayar("arka")]
        for i in range(3):
            self._yukle(f"odev{i}.pdf")
        sonuclar = [None, None]

        def yokla(sira):
            sonuclar[sira] = bilgisayarlar[sira].yokla()

        isler = [threading.Thread(target=yokla, args=(i,)) for i in range(2)]
        for is_ in isler:
            is_.start()
        for is_ in isler:
            is_.join(timeout=20)
        # Tam olarak bir bilgisayar iş alan; bütün işler yalnız ona düştü
        roller = sorted(bool(s["alici"]) for s in sonuclar)
        self.assertEqual(roller, [False, True])
        alan = next(s for s in sonuclar if s["alici"])
        almayan = next(s for s in sonuclar if not s["alici"])
        self.assertEqual(len(alan["yeni"]), 3)
        self.assertEqual(almayan["yeni"], [])
        # İkinci turda da iş alan değişmez, iş tekrar düşmez
        ikinci = [b.yokla() for b in bilgisayarlar]
        self.assertEqual(sum(len(s["yeni"]) for s in ikinci), 0)
        self.assertEqual(self.depo.isler, {})


if __name__ == "__main__":
    unittest.main()
