# -*- coding: utf-8 -*-
"""Sürüm 4 (çok dükkan) testleri: dükkan ayrımı, onay akışı, fiyat eşitliği,
kapalı hizmet, oturum güvenliği, QR.

Çalıştırma (proje kökünde):
    python -m unittest sunucu.test_dukkan -v
"""

import base64
import io
import json
import os
import random
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest import mock

from sunucu import qrkod, sunucu
from sunucu.test_sunucu import PDF, SunucuTestTemeli, govde_olustur, pdf_icerik

FIYATLAR = {"tek_yuz": 2, "tek_yuz_renkli": 10, "cift_yuz": 3,
            "cift_yuz_renkli": 16, "dosya_tamami_renkli": False}
SITE = Path(__file__).resolve().parent / "site"
# node: PATH'te ya da COPYG_NODE ile; yoksa araclar/node.sh (yerel kopya).
_YEREL_NODE = Path(__file__).resolve().parent.parent / "araclar" / "node.sh"
NODE = (os.environ.get("COPYG_NODE") or shutil.which("node")
        or (str(_YEREL_NODE) if _YEREL_NODE.exists() else None))


def node_calistir(betik, girdi):
    cikti = subprocess.run([NODE, "-e", betik, str(SITE / "fiyat.js")],
                           input=json.dumps(girdi), capture_output=True,
                           text=True, check=True).stdout
    return json.loads(cikti)


class DukkanTemeli(SunucuTestTemeli):
    ESKI = "eski-tek-anahtar"

    def setUp(self):
        self.ayar_degisiklikleri = {"gizli_anahtar": self.ESKI}
        super().setUp()
        self.depo.yonetici_ekle("yonetici@ornek.com", "yonetici-sifresi-123")

    # -- yardımcılar ------------------------------------------------------
    def json_istek(self, yol, veri=None, yontem=None, basliklar=None):
        govde = None if veri is None else json.dumps(veri).encode("utf-8")
        return self.istek(yol, govde, "application/json" if govde else None,
                          basliklar=basliklar,
                          yontem=yontem or ("POST" if govde else "GET"))

    def cerez(self):
        deger = self.son_basliklar.get("Set-Cookie", "")
        return deger.split(";")[0]

    def giris(self, eposta, sifre):
        kod, veri = self.json_istek("/api/hesap/giris",
                                    {"eposta": eposta, "sifre": sifre})
        self.assertEqual(kod, 200, veri)
        return {"Cookie": self.cerez()}

    def yonetici(self):
        cerez = self.giris("yonetici@ornek.com", "yonetici-sifresi-123")
        _, veri = self.istek("/api/yonetim/dukkanlar", basliklar=cerez)
        return {**cerez, "X-CSRF": veri["csrf"]}

    def kaydol(self, ad="Kırtasiye A", eposta="a@ornek.com"):
        kod, veri = self.json_istek("/api/hesap/kayit", {
            "ad": ad, "eposta": eposta, "sifre": "dukkan-sifresi-1",
            "telefon": "+90 533 000 00 00", "adres": "Lefkoşa, Merkez"})
        self.assertEqual(kod, 200, veri)
        cerez = {"Cookie": self.cerez()}
        _, panel = self.istek("/api/panel", basliklar=cerez)
        satir = self.depo._bir("SELECT id, kod FROM dukkan WHERE eposta=?",
                               (eposta,))
        return {"id": satir["id"], "kod": satir["kod"],
                "oturum": {**cerez, "X-CSRF": panel["csrf"]}}

    def onayla(self, d, islem="onayla"):
        kod, veri = self.json_istek(
            f"/api/yonetim/dukkan/{d['id']}/{islem}", {},
            basliklar=self.yonetici())
        self.assertEqual(kod, 200, veri)

    def anahtar_al(self, d):
        kod, veri = self.json_istek("/api/panel/anahtar", {},
                                    basliklar=d["oturum"])
        self.assertEqual(kod, 200, veri)
        d["anahtar"] = {"X-Anahtar": veri["anahtar"]}
        return d["anahtar"]

    def hazir_dukkan(self, ad="Kırtasiye A", eposta="a@ornek.com"):
        d = self.kaydol(ad, eposta)
        self.onayla(d)
        self.anahtar_al(d)
        return d

    def dukkana_yukle(self, d, dosyalar, ayarlar=None):
        govde, tur = govde_olustur(dosyalar, ayarlar or [{} for _ in dosyalar])
        return self.istek(f"/api/d/{d['kod']}/yukle", govde, tur)


class OnayAkisiTestleri(DukkanTemeli):
    def test_kayit_onay_bekler_sayfa_ve_qr_calismaz(self):
        d = self.kaydol()
        self.assertEqual(self.depo.dukkan_getir(d["id"])["durum"], "bekliyor")
        self.assertEqual(self.istek(f"/d/{d['kod']}")[0], 404)
        self.assertEqual(self.istek(f"/api/d/{d['kod']}")[0], 404)
        self.assertEqual(self.dukkana_yukle(d, [("a.pdf", PDF)])[0], 404)
        self.assertEqual(self.istek("/api/panel/qr.svg",
                                    basliklar=d["oturum"])[0], 403)
        kod, _ = self.json_istek("/api/panel/anahtar", {},
                                 basliklar=d["oturum"])
        self.assertEqual(kod, 403)
        _, panel = self.istek("/api/panel", basliklar=d["oturum"])
        self.assertIsNone(panel["dukkan"]["sayfa"])

    def test_onaydan_sonra_sayfa_qr_yukleme_calisir(self):
        d = self.kaydol()
        self.onayla(d)
        self.assertEqual(self.istek(f"/d/{d['kod']}")[0], 200)
        kod, bilgi = self.istek(f"/api/d/{d['kod']}")
        self.assertEqual((kod, bilgi["dukkan"]["ad"]), (200, "Kırtasiye A"))
        self.assertNotIn("eposta", bilgi["dukkan"])
        kod, svg = self.istek("/api/panel/qr.svg", basliklar=d["oturum"])
        self.assertEqual(kod, 200)
        self.assertTrue(svg.startswith("<svg"))
        kod, veri = self.dukkana_yukle(d, [("a.pdf", PDF)])
        self.assertEqual((kod, veri["sira"]), (200, 1))

    def test_reddedilen_ve_askidaki_dukkan(self):
        d = self.kaydol()
        self.onayla(d, "reddet")
        self.assertEqual(self.istek(f"/d/{d['kod']}")[0], 404)
        e = self.hazir_dukkan("Dükkan B", "b@ornek.com")
        self.assertEqual(self.istek("/api/isler", basliklar=e["anahtar"])[0],
                         200)
        self.onayla(e, "askiya")
        self.assertEqual(self.istek(f"/d/{e['kod']}")[0], 404)
        kod, veri = self.istek("/api/isler", basliklar=e["anahtar"])
        self.assertEqual((kod, veri["durum"]), (403, "askida"))
        self.onayla(e, "onayla")
        self.assertEqual(self.istek("/api/isler", basliklar=e["anahtar"])[0],
                         200)

    def test_yonetim_yalniz_yoneticiye_acik(self):
        d = self.kaydol()
        self.assertEqual(self.istek("/api/yonetim/dukkanlar")[0], 401)
        self.assertEqual(self.istek("/api/yonetim/dukkanlar",
                                    basliklar=d["oturum"])[0], 401)
        kod, _ = self.json_istek(f"/api/yonetim/dukkan/{d['id']}/onayla", {},
                                 basliklar=d["oturum"])
        self.assertEqual(kod, 401)
        self.assertEqual(self.depo.dukkan_getir(d["id"])["durum"], "bekliyor")

    def test_csrf_jetonu_olmadan_degisiklik_yok(self):
        d = self.kaydol()
        cerez = {"Cookie": self.yonetici()["Cookie"]}
        kod, _ = self.json_istek(f"/api/yonetim/dukkan/{d['id']}/onayla", {},
                                 basliklar=cerez)
        self.assertEqual(kod, 403)
        kod, _ = self.json_istek(f"/api/yonetim/dukkan/{d['id']}/onayla", {},
                                 basliklar={**cerez, "X-CSRF": "yanlis"})
        self.assertEqual(kod, 403)
        self.assertEqual(self.depo.dukkan_getir(d["id"])["durum"], "bekliyor")

    def test_yonetici_listesi_gunluk_is_sayisi(self):
        d = self.hazir_dukkan()
        self.dukkana_yukle(d, [("a.pdf", PDF), ("b.pdf", PDF)])
        self.kaydol("Bekleyen", "c@ornek.com")
        _, veri = self.istek("/api/yonetim/dukkanlar",
                             basliklar=self.yonetici())
        adlar = {x["ad"]: x for x in veri["dukkanlar"]}
        self.assertEqual(veri["dukkanlar"][0]["durum"], "bekliyor")
        self.assertEqual(adlar["Kırtasiye A"]["bugun_is"], 2)
        self.assertEqual(adlar["Kırtasiye A"]["bekleyen_is"], 2)
        self.assertNotIn("sifre_ozet", json.dumps(veri))

    def test_varsayilan_dukkan_yonetimden_degismez(self):
        kod, _ = self.json_istek(
            f"/api/yonetim/dukkan/{self.depo.varsayilan_id}/askiya", {},
            basliklar=self.yonetici())
        self.assertEqual(kod, 400)

    def test_ayni_eposta_ikinci_kez_kaydolamaz(self):
        self.kaydol()
        kod, _ = self.json_istek("/api/hesap/kayit", {
            "ad": "X Dükkan", "eposta": "a@ornek.com", "sifre": "dukkan-sifresi-1",
            "telefon": "12345", "adres": "Adres 1"})
        self.assertEqual(kod, 409)

    def test_kayit_alan_dogrulama(self):
        kod, veri = self.json_istek("/api/hesap/kayit", {
            "ad": "X Dükkan", "eposta": "a@ornek.com", "sifre": "kisa",
            "telefon": "12345", "adres": "Adres 1"})
        self.assertEqual(kod, 400)
        kod, _ = self.json_istek("/api/hesap/kayit", {
            "ad": "X Dükkan", "eposta": "eposta-degil", "sifre": "x" * 12,
            "telefon": "12345", "adres": "Adres 1"})
        self.assertEqual(kod, 400)


class DukkanAyrimiTestleri(DukkanTemeli):
    def test_her_dukkan_yalniz_kendi_isini_gorur(self):
        a = self.hazir_dukkan("Dükkan A", "a@ornek.com")
        b = self.hazir_dukkan("Dükkan B", "b@ornek.com")
        _, va = self.dukkana_yukle(a, [("a.pdf", PDF)])
        _, vb = self.dukkana_yukle(b, [("b.pdf", PDF)])
        ia, ib = va["isler"][0]["id"], vb["isler"][0]["id"]
        _, la = self.istek("/api/isler", basliklar=a["anahtar"])
        _, lb = self.istek("/api/isler", basliklar=b["anahtar"])
        self.assertEqual([i["id"] for i in la["isler"]], [ia])
        self.assertEqual([i["id"] for i in lb["isler"]], [ib])
        # Sıra numarası dükkan başınadır.
        self.assertEqual((va["sira"], vb["sira"]), (1, 1))

    def test_baska_dukkanin_isi_404(self):
        a = self.hazir_dukkan("Dükkan A", "a@ornek.com")
        b = self.hazir_dukkan("Dükkan B", "b@ornek.com")
        _, va = self.dukkana_yukle(a, [("a.pdf", PDF)])
        ia = va["isler"][0]["id"]
        for yol, yontem, govde in (
                (f"/api/is/{ia}/dosya", "GET", None),
                (f"/api/dosya/{ia}", "GET", None),
                (f"/api/is/{ia}", "DELETE", None),
                (f"/api/durum/{ia}", "POST", b'{"durum": "basildi"}'),
                (f"/api/is/{ia}/durum", "POST", b'{"durum": "basildi"}')):
            with self.subTest(yol=yol, yontem=yontem):
                kod, _ = self.istek(yol, govde, "application/json" if govde
                                    else None, basliklar=b["anahtar"],
                                    yontem=yontem)
                self.assertEqual(kod, 404)
        self.assertEqual(self.depo.is_getir(ia)["durum"], "bekliyor")
        kod, veri = self.istek(f"/api/is/{ia}/dosya", basliklar=a["anahtar"])
        self.assertEqual((kod, veri), (200, PDF))
        kod, _ = self.istek(f"/api/is/{ia}", yontem="DELETE",
                            basliklar=a["anahtar"])
        self.assertEqual(kod, 200)

    def test_dosyalar_dukkan_klasorunde(self):
        a = self.hazir_dukkan()
        _, va = self.dukkana_yukle(a, [("a.pdf", PDF)])
        ia = va["isler"][0]["id"]
        self.assertTrue((self.depo.dosyalar / f"d{a['id']}" / ia
                         / "a.pdf").is_file())
        self.an[0] = self.an[0].replace(day=self.an[0].day + 2)
        self.assertEqual(self.depo.eskileri_sil(), [ia])
        self.assertFalse((self.depo.dosyalar / f"d{a['id']}" / ia).exists())

    def test_eski_anahtar_varsayilan_dukkan(self):
        a = self.hazir_dukkan()
        _, eski_is = self.yukle([("kok.pdf", PDF)])      # /api/yukle
        self.dukkana_yukle(a, [("a.pdf", PDF)])
        eski = {"X-Anahtar": self.ESKI}
        _, liste = self.istek("/api/isler", basliklar=eski)
        self.assertEqual([i["ad"] for i in liste["isler"]], ["kok.pdf"])
        _, la = self.istek("/api/isler", basliklar=a["anahtar"])
        self.assertEqual([i["ad"] for i in la["isler"]], ["a.pdf"])
        self.depo.ayarlar["eski_anahtar_gecerli"] = False
        self.assertEqual(self.istek("/api/isler", basliklar=eski)[0], 401)

    def test_cihaz_anahtarlari_ayri_ve_ozet_tutulur(self):
        a = self.hazir_dukkan()
        eski = a["anahtar"]
        yeni = self.anahtar_al(a)
        self.assertEqual(self.istek("/api/isler", basliklar=eski)[0], 200)
        self.assertEqual(self.istek("/api/isler", basliklar=yeni)[0], 200)
        self.assertTrue(self.depo.anahtar_sil(eski["X-Anahtar"]))
        self.assertEqual(self.istek("/api/isler", basliklar=eski)[0], 401)
        self.assertEqual(self.istek("/api/isler", basliklar=yeni)[0], 200)
        ham = (self.depo.veri / "copyg.db").read_bytes()
        db = sqlite3.connect(str(self.depo.veri / "copyg.db"))
        dokum = "\n".join(db.iterdump())
        db.close()
        for duz in (yeni["X-Anahtar"], "dukkan-sifresi-1",
                    "yonetici-sifresi-123"):
            self.assertNotIn(duz, dokum)
            self.assertNotIn(duz.encode(), ham)
        self.assertIn("scrypt$", dokum)

    def test_api_isler_sozlesme_alanlari(self):
        a = self.hazir_dukkan()
        self.dukkana_yukle(a, [("r.pdf", PDF)], [{
            "renk": "renkli", "baski": "cift", "kagit": "A4", "kopya": 2,
            "sayfa": 5, "renkli_sayfalar": [2, 4, 4, 9, "x"]}])
        _, veri = self.istek("/api/isler", basliklar=a["anahtar"])
        is_ = veri["isler"][0]
        for alan in ("sira", "ad", "boyut", "kopya", "baski", "renk_modu",
                     "kagit", "sayfa_tahmini", "renkli_sayfalar",
                     "tahmini_fiyat"):
            self.assertIn(alan, is_)
        self.assertEqual((is_["kopya"], is_["baski"], is_["renk_modu"],
                          is_["kagit"], is_["sayfa_tahmini"],
                          is_["renkli_sayfalar"]),
                         (2, "cift", "renkli", "A4", 5, [2, 4]))
        self.assertIsNone(is_["tahmini_fiyat"])   # fiyat henüz gelmedi


class SinirTestleri(DukkanTemeli):
    def test_dukkan_depolama_siniri(self):
        a = self.hazir_dukkan()
        self.depo.ayarlar["dukkan_depolama_limiti_mb"] = 1
        kod, veri = self.dukkana_yukle(a, [("b.pdf", pdf_icerik(1_500_000))])
        self.assertEqual(kod, 507)
        self.assertIn("Dükkanın deposu", veri["hata"])
        # Öteki dükkan etkilenmez.
        self.assertEqual(self.yukle([("c.pdf", PDF)])[0], 200)

    def test_dukkan_saatlik_siniri(self):
        a = self.hazir_dukkan()
        self.sunucu.dukkan_hiz.limit = 2
        kodlar = [self.dukkana_yukle(a, [("a.pdf", PDF)])[0]
                  for _ in range(3)]
        self.assertEqual(kodlar, [200, 200, 429])
        self.assertEqual(self.yukle([("c.pdf", PDF)])[0], 200)

    def test_giris_deneme_siniri(self):
        self.sunucu.giris.limit = 3
        for _ in range(3):
            kod, _ = self.json_istek("/api/hesap/giris", {
                "eposta": "yonetici@ornek.com", "sifre": "yanlis"})
            self.assertEqual(kod, 401)
        kod, _ = self.json_istek("/api/hesap/giris", {
            "eposta": "yonetici@ornek.com", "sifre": "yonetici-sifresi-123"})
        self.assertEqual(kod, 429)

    def test_oturum_cerezi_bayraklari(self):
        self.giris("yonetici@ornek.com", "yonetici-sifresi-123")
        cerez = self.son_basliklar["Set-Cookie"]
        for bayrak in ("HttpOnly", "Secure", "SameSite=Lax", "Path=/"):
            self.assertIn(bayrak, cerez)
        self.assertTrue(cerez.startswith("__Host-oturum="))

    def test_giris_json_ister(self):
        kod, _ = self.istek("/api/hesap/giris", b"eposta=a&sifre=b",
                            "application/x-www-form-urlencoded")
        self.assertEqual(kod, 415)

    def test_cikis_oturumu_kapatir(self):
        cerez = self.giris("yonetici@ornek.com", "yonetici-sifresi-123")
        self.json_istek("/api/hesap/cikis", {}, basliklar=cerez)
        self.assertEqual(self.istek("/api/yonetim/dukkanlar",
                                    basliklar=cerez)[0], 401)

    def test_guvenlik_basliklari(self):
        self.istek("/")
        self.assertIn("default-src 'self'",
                      self.son_basliklar["Content-Security-Policy"])
        self.assertEqual(self.son_basliklar["X-Content-Type-Options"],
                         "nosniff")


class HizmetVeDurumTestleri(DukkanTemeli):
    def test_kapali_hizmet_secilemez(self):
        a = self.hazir_dukkan()
        kod, veri = self.json_istek("/api/dukkan/hizmetler",
                                    {"hizmetler": {"renkli": False}},
                                    yontem="PUT", basliklar=a["anahtar"])
        self.assertEqual(kod, 200, veri)
        kod, veri = self.dukkana_yukle(a, [("a.pdf", PDF)],
                                       [{"renk": "renkli"}])
        self.assertEqual(kod, 409)
        self.assertIn("renkli", veri["hata"])
        self.assertEqual(self.depo.isleri_listele(None, a["id"]), [])
        self.assertEqual(self.dukkana_yukle(a, [("a.pdf", PDF)],
                                            [{"renk": "sb"}])[0], 200)
        _, bilgi = self.istek(f"/api/d/{a['kod']}")
        self.assertFalse(bilgi["dukkan"]["hizmetler"]["renkli"])

    def test_kapali_a3_ve_cift_yuz(self):
        a = self.hazir_dukkan()
        self.json_istek("/api/panel/durum",
                        {"hizmetler": {"A3": False, "cift": False}},
                        yontem="PUT", basliklar=a["oturum"])
        for ayar in ({"kagit": "A3"}, {"baski": "cift"}):
            with self.subTest(ayar=ayar):
                self.assertEqual(self.dukkana_yukle(
                    a, [("a.pdf", PDF)], [ayar])[0], 409)

    def test_dukkan_kapaliyken_yukleme_yok(self):
        a = self.hazir_dukkan()
        kod, _ = self.json_istek("/api/panel/durum",
                                 {"acik": False, "duyuru": "Öğlen arası"},
                                 yontem="PUT", basliklar=a["oturum"])
        self.assertEqual(kod, 200)
        _, bilgi = self.istek(f"/api/d/{a['kod']}")
        self.assertEqual((bilgi["dukkan"]["acik"], bilgi["dukkan"]["duyuru"]),
                         (False, "Öğlen arası"))
        kod, veri = self.dukkana_yukle(a, [("a.pdf", PDF)])
        self.assertEqual(kod, 409)
        self.assertIn("kapalı", veri["hata"])

    def test_panel_ve_program_ayni_veri(self):
        a = self.hazir_dukkan()
        self.json_istek("/api/panel/durum", {"hizmetler": {"foto": False}},
                        yontem="PUT", basliklar=a["oturum"])
        _, prog = self.istek("/api/dukkan", basliklar=a["anahtar"])
        self.assertFalse(prog["dukkan"]["hizmetler"]["foto"])
        self.json_istek("/api/dukkan/hizmetler",
                        {"acik": False, "hizmetler": {"foto": True}},
                        yontem="PUT", basliklar=a["anahtar"])
        _, panel = self.istek("/api/panel", basliklar=a["oturum"])
        self.assertTrue(panel["dukkan"]["hizmetler"]["foto"])
        self.assertFalse(panel["dukkan"]["acik"])

    def test_panel_degisikligi_csrf_ister(self):
        a = self.hazir_dukkan()
        kod, _ = self.json_istek("/api/panel/durum", {"acik": False},
                                 yontem="PUT",
                                 basliklar={"Cookie": a["oturum"]["Cookie"]})
        self.assertEqual(kod, 403)
        self.assertTrue(self.depo.dukkan_getir(a["id"])["acik"])

    def test_gecersiz_hizmet_verisi(self):
        a = self.hazir_dukkan()
        for veri in ({"hizmetler": {"lazer": True}},
                     {"hizmetler": {"renkli": "evet"}}, {"acik": "evet"},
                     {"duyuru": "x" * 201}):
            with self.subTest(veri=veri):
                kod, _ = self.json_istek("/api/dukkan/hizmetler", veri,
                                         yontem="PUT", basliklar=a["anahtar"])
                self.assertEqual(kod, 400)


class FiyatTestleri(DukkanTemeli):
    def test_25_sayfa_cift_yuz_karisik_renk(self):
        """25 sayfa, çift yüz, 1 kopya; tekler S/B, çiftler renkli →
        13 S/B yüz × cift_yuz/2 + 12 renkli yüz × cift_yuz_renkli/2."""
        renkli = list(range(2, 26, 2))
        self.assertEqual(len(renkli), 12)
        beklenen = 13 * FIYATLAR["cift_yuz"] / 2 \
            + 12 * FIYATLAR["cift_yuz_renkli"] / 2
        self.assertEqual(sunucu.fiyat_hesapla(
            FIYATLAR, 25, renkli, "renkli", "cift", 1), beklenen)
        self.assertEqual(beklenen, 115.5)
        # Aynı iş sunucudan geçince iş kaydına da aynı tahmin yazılır.
        a = self.hazir_dukkan()
        self.json_istek("/api/dukkan/fiyatlar", FIYATLAR, yontem="PUT",
                        basliklar=a["anahtar"])
        _, veri = self.dukkana_yukle(a, [("tez.pdf", PDF)], [{
            "renk": "renkli", "baski": "cift", "kopya": 1, "sayfa": 25,
            "renkli_sayfalar": renkli}])
        self.assertEqual(veri["isler"][0]["tahmini_fiyat"], 115.5)
        _, liste = self.istek("/api/isler", basliklar=a["anahtar"])
        self.assertEqual(liste["isler"][0]["tahmini_fiyat"], 115.5)
        self.assertEqual(liste["isler"][0]["renkli_sayfalar"], renkli)

    def test_kurallar(self):
        f = sunucu.fiyat_hesapla
        # Siyah-beyaz seçiliyse renkli sayfa olsa da hiçbir yüz renkli değil.
        self.assertEqual(f(FIYATLAR, 4, [1, 2], "sb", "tek", 1), 8)
        # Renkli: yalnız gerçekten renkli sayfalar renkli fiyattan.
        self.assertEqual(f(FIYATLAR, 4, [1, 2], "renkli", "tek", 1), 24)
        # dosya_tamami_renkli: hepsi renkli.
        self.assertEqual(f({**FIYATLAR, "dosya_tamami_renkli": True}, 4,
                           [1], "renkli", "tek", 1), 40)
        # Çift yüz: 3 sayfa = 2 yaprak; son yaprağın boş yüzü ücretsiz.
        self.assertEqual(f(FIYATLAR, 3, [], "sb", "cift", 1), 4.5)
        self.assertEqual(f(FIYATLAR, 4, [], "sb", "cift", 1), 6)
        # Kopya çarpanı.
        self.assertEqual(f(FIYATLAR, 3, [], "sb", "cift", 3), 13.5)
        # Renk bilgisi yoksa renkli seçimde hepsi renkli sayılır.
        self.assertEqual(f(FIYATLAR, 2, None, "renkli", "tek", 1), 20)
        # Bilinmeyen: fiyat yok, sayfa yok, A3.
        self.assertIsNone(f(None, 3, [], "sb", "tek", 1))
        self.assertIsNone(f(FIYATLAR, None, None, "sb", "tek", 1))
        self.assertIsNone(f(FIYATLAR, 3, [], "sb", "tek", 1, "A5"))

    def test_resim_bir_sayfa_ofis_bilinmez(self):
        a = self.hazir_dukkan()
        self.json_istek("/api/dukkan/fiyatlar", FIYATLAR, yontem="PUT",
                        basliklar=a["anahtar"])
        jpg = b"\xff\xd8\xff\xe0" + b"0" * 20
        docx = b"PK\x03\x04" + b"0" * 20
        _, veri = self.dukkana_yukle(a, [("r.jpg", jpg), ("b.docx", docx)], [
            {"sayfa": 40}, {"sayfa": 7}])
        self.assertEqual(veri["isler"][0]["sayfa_tahmini"], 1)
        self.assertEqual(veri["isler"][0]["tahmini_fiyat"], 2)
        self.assertIsNone(veri["isler"][1]["sayfa_tahmini"])
        self.assertIsNone(veri["isler"][1]["tahmini_fiyat"])

    def test_fiyat_ucu_dogrular(self):
        a = self.hazir_dukkan()
        kotu = [
            {**FIYATLAR, "tek_yuz": -1},
            {k: v for k, v in FIYATLAR.items() if k != "cift_yuz"},
            {**FIYATLAR, "tek_yuz": "2"},
            {**FIYATLAR, "tek_yuz": True},
            {k: v for k, v in FIYATLAR.items() if k != "dosya_tamami_renkli"},
            {**FIYATLAR, "dosya_tamami_renkli": "hayir"},
        ]
        for veri in kotu:
            with self.subTest(veri=veri):
                kod, _ = self.json_istek("/api/dukkan/fiyatlar", veri,
                                         yontem="PUT", basliklar=a["anahtar"])
                self.assertEqual(kod, 400)
        self.assertIsNone(self.depo.dukkan_getir(a["id"])["fiyatlar"])
        kod, veri = self.json_istek("/api/dukkan/fiyatlar",
                                    {**FIYATLAR, "fazladan": 1}, yontem="PUT",
                                    basliklar=a["anahtar"])
        self.assertEqual(kod, 200, veri)
        self.assertEqual(veri["dukkan"]["fiyatlar"],
                         {**FIYATLAR, "a3_carpani": 2})
        self.assertEqual(self.istek("/api/dukkan/fiyatlar")[0], 404)
        kod, _ = self.json_istek("/api/dukkan/fiyatlar", FIYATLAR,
                                 yontem="PUT")
        self.assertEqual(kod, 401)

    def test_a3_carpani(self):
        """10 sayfa tek yüz S/B A3 = 10 × tek_yuz × 2; 25 sayfa çift yüz A3
        (tekler S/B, çiftler renkli) = (13 × cift_yuz/2 + 12 ×
        cift_yuz_renkli/2) × 2. Python ve JS aynı sonucu verir."""
        renkli = list(range(2, 26, 2))
        durumlar = [[FIYATLAR, 10, [], "sb", "tek", 1, "A3"],
                    [FIYATLAR, 25, renkli, "renkli", "cift", 1, "A3"],
                    [{**FIYATLAR, "a3_carpani": 2.5}, 10, [], "sb", "tek", 1,
                     "A3"]]
        beklenen = [10 * FIYATLAR["tek_yuz"] * 2,
                    (13 * FIYATLAR["cift_yuz"] / 2
                     + 12 * FIYATLAR["cift_yuz_renkli"] / 2) * 2,
                    10 * FIYATLAR["tek_yuz"] * 2.5]
        self.assertEqual([sunucu.fiyat_hesapla(*d) for d in durumlar],
                         beklenen)
        if NODE:
            betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                     "require('fs').readFileSync(0,'utf8'));console.log("
                     "JSON.stringify(d.map(x=>F.fiyatHesapla(...x))));")
            self.assertEqual(node_calistir(betik, durumlar), beklenen)
        a = self.hazir_dukkan()
        kod, _ = self.json_istek("/api/dukkan/fiyatlar", FIYATLAR,
                                 yontem="PUT", basliklar=a["anahtar"])
        self.assertEqual(kod, 200)
        _, veri = self.dukkana_yukle(a, [("tez.pdf", PDF)], [{
            "renk": "renkli", "baski": "cift", "kagit": "A3", "sayfa": 25,
            "renkli_sayfalar": renkli}])
        self.assertEqual(veri["isler"][0]["tahmini_fiyat"], beklenen[1])

    def test_a3_carpani_dogrulanir(self):
        a = self.hazir_dukkan()
        for c in (0, -1, "2", True, None):
            with self.subTest(c=c):
                kod, _ = self.json_istek(
                    "/api/dukkan/fiyatlar", {**FIYATLAR, "a3_carpani": c},
                    yontem="PUT", basliklar=a["anahtar"])
                self.assertEqual(kod, 400)

    @unittest.skipUnless(NODE, "node yok")
    def test_renk_kurali_pillow_ile_ayni(self):
        """JS piksel kuralı = Pillow convert("L") + en büyük kanal farkı > 20.

        Her piksel tek başına bir resim olarak verilir (oran %100 ya da 0).
        """
        from PIL import Image
        rastgele = random.Random(7)
        pikseller = [(rastgele.randrange(256), rastgele.randrange(256),
                      rastgele.randrange(256)) for _ in range(3000)]
        # Eşik çevresi: gri ± 19..22
        for g in range(0, 256, 5):
            for d in (19, 20, 21, 22):
                pikseller.append((min(255, g + d), g, g))
                pikseller.append((g, max(0, g - d), g))
        resim = Image.new("RGB", (len(pikseller), 1))
        resim.putdata(pikseller)
        gri = list(resim.convert("L").getdata())
        beklenen = [max(abs(r - l), abs(g - l), abs(b - l)) > 20
                    for (r, g, b), l in zip(pikseller, gri)]
        betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                 "require('fs').readFileSync(0,'utf8'));console.log("
                 "JSON.stringify(d.map(([r,g,b])=>[F.gri(r,g,b),"
                 "F.pikselRenkliMi([r,g,b,255])])));")
        js = node_calistir(betik, pikseller)
        self.assertEqual([x[0] for x in js], gri)
        self.assertEqual([x[1] for x in js], beklenen)
        self.assertTrue(any(beklenen) and not all(beklenen))

    @unittest.skipUnless(NODE, "node yok: JS eşitliği denetlenemedi")
    def test_kucuk_renk_alani_siyah_beyaz(self):
        """Karar S2: renkli piksel oranı binde 5'i geçmezse sayfa siyah-beyaz."""
        def resim(toplam, renkli):
            beyaz = [255, 255, 255, 255] * (toplam - renkli)
            return [220, 0, 0, 255] * renkli + beyaz
        durumlar = [(1000, 0), (1000, 5), (1000, 6), (20000, 100),
                    (20000, 101), (199, 0), (199, 1), (1, 1)]
        betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                 "require('fs').readFileSync(0,'utf8'));console.log("
                 "JSON.stringify(d.map((v)=>F.pikselRenkliMi(v))));")
        js = node_calistir(betik, [resim(t, r) for t, r in durumlar])
        self.assertEqual(js, [r * 1000 > t * 5 for t, r in durumlar])
        self.assertEqual(js, [False, False, True, False, True, False, True,
                              True])

    @unittest.skipUnless(NODE, "node yok: JS eşitliği denetlenemedi")
    def test_js_ile_python_ayni_fiyat(self):
        """site/fiyat.js ile sunucu.fiyat_hesapla aynı sonucu verir."""
        durumlar = []
        fiyat_setleri = [FIYATLAR, {**FIYATLAR, "a3_carpani": 1.75},
                         {**FIYATLAR, "dosya_tamami_renkli": True},
                         {"tek_yuz": 0.35, "tek_yuz_renkli": 1.15,
                          "cift_yuz": 0.55, "cift_yuz_renkli": 2.05,
                          "dosya_tamami_renkli": False}]
        for fiyat in fiyat_setleri:
            for sayfa in (1, 2, 3, 7, 25, 101):
                for renkli in (None, [], [1], list(range(2, sayfa + 1, 2)),
                               [sayfa, sayfa + 5]):
                    for renk in ("sb", "renkli"):
                        for baski in ("tek", "cift"):
                            for kopya in (1, 3, 17):
                                for kagit in ("A4", "A3"):
                                    durumlar.append([fiyat, sayfa, renkli,
                                                     renk, baski, kopya,
                                                     kagit])
        betik = ("const F=require(process.argv[1]);"
                 "const d=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                 "console.log(JSON.stringify(d.map(x=>F.fiyatHesapla(...x))));")
        js = node_calistir(betik, durumlar)
        py = [sunucu.fiyat_hesapla(*d) for d in durumlar]
        self.assertEqual(len(js), len(py))
        for d, a, b in zip(durumlar, js, py):
            self.assertEqual(a, b, d)


    @unittest.skipUnless(NODE, "node yok: JS denetlenemedi")
    def test_gonder_dugmesi_taramayi_beklemez(self):
        """C7: sayfa taraması sürerken de "Gönder" açıktır."""
        betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                 "require('fs').readFileSync(0,'utf8'));console.log("
                 "JSON.stringify(d.map((x)=>F.gonderDugmesi(...x))));")
        js = node_calistir(betik, [[False, 2], [True, 2], [False, 0]])
        self.assertEqual(js, [
            {"kapali": False, "metin": "gonder"},
            {"kapali": True, "metin": "gonderiliyor"},
            {"kapali": True, "metin": "gonder"},
        ])
        uygulama = (SITE / "uygulama.js").read_text(encoding="utf-8")
        self.assertIn("FIYAT.gonderDugmesi(", uygulama)
        self.assertIn("FIYAT.gonderimBilgisi(", uygulama)
        self.assertNotIn("taraniyor_kisa", uygulama)

    @unittest.skipUnless(NODE, "node yok: JS denetlenemedi")
    def test_tarama_bitmeden_gonderilen_bilgi(self):
        """Taraması bitmemiş dosyada yarım renk listesi gönderilmez.

        Siyah-beyaz seçimde sayfa sayısı fiyat için yeter; renkli seçimde
        tahmin verilmez (fiyatı dükkân hesaplar).
        """
        durumlar = [
            ["suruyor", 10, [1, 2], "renkli"],
            ["suruyor", 10, [1], "sb"],
            ["suruyor", None, [], "sb"],
            ["bitti", 10, [1, 2], "renkli"],
            ["bitti", 1, [], "sb"],
            ["yok", None, None, "renkli"],
        ]
        betik = ("const F=require(process.argv[1]);const d=JSON.parse("
                 "require('fs').readFileSync(0,'utf8'));console.log("
                 "JSON.stringify(d.map((x)=>F.gonderimBilgisi(...x))));")
        js = node_calistir(betik, durumlar)
        self.assertEqual(js, [
            {"sayfa": None, "renkli_sayfalar": None},
            {"sayfa": 10, "renkli_sayfalar": None},
            {"sayfa": None, "renkli_sayfalar": None},
            {"sayfa": 10, "renkli_sayfalar": [1, 2]},
            {"sayfa": 1, "renkli_sayfalar": []},
            {"sayfa": None, "renkli_sayfalar": None},
        ])
        # Sunucu aynı bilgiden aynı tahmini çıkarır: renkli + yarım tarama
        # için tahmin yok, siyah-beyaz için kesin fiyat.
        self.assertIsNone(sunucu.fiyat_hesapla(
            FIYATLAR, None, None, "renkli", "tek", 1))
        self.assertIsNotNone(sunucu.fiyat_hesapla(
            FIYATLAR, 10, None, "sb", "tek", 1))

class ProgramGirisTestleri(DukkanTemeli):
    def program_giris(self, eposta="a@ornek.com", sifre="dukkan-sifresi-1",
                      cihaz="Kasa PC"):
        return self.json_istek("/api/program/giris", {
            "eposta": eposta, "sifre": sifre, "cihaz": cihaz})

    def test_onaysiz_hesap_anahtar_alamaz(self):
        d = self.kaydol()
        kod, veri = self.program_giris()
        self.assertEqual((kod, veri["durum"]), (403, "bekliyor"))
        self.assertNotIn("anahtar", veri)
        self.onayla(d, "reddet")
        kod, veri = self.program_giris()
        self.assertEqual((kod, veri["durum"]), (403, "reddedildi"))
        self.assertEqual(self.depo.cihazlar(d["id"]), [])

    def test_yonetici_hesabiyla_program_girisi_aciklanir(self):
        """Programa yönetici e-postasıyla girilince "şifre yanlış" değil,
        "dükkân hesabıyla girilir" denir (şifre doğruysa)."""
        kod, veri = self.program_giris("yonetici@ornek.com",
                                       "yonetici-sifresi-123")
        self.assertEqual((kod, veri["durum"]), (401, "yonetici"))
        self.assertIn("dükkân hesabı", veri["hata"])
        self.assertNotIn("anahtar", veri)
        kod, veri = self.program_giris("yonetici@ornek.com", "yanlis-sifre-00")
        self.assertEqual(kod, 401)
        self.assertNotIn("durum", veri)

    def test_onayli_hesap_her_giriste_ayri_anahtar(self):
        d = self.kaydol()
        self.onayla(d)
        _, bir = self.program_giris(cihaz="Kasa PC")
        _, iki = self.program_giris(cihaz="Arka oda")
        self.assertNotEqual(bir["anahtar"], iki["anahtar"])
        for v in (bir, iki):
            self.assertEqual(self.istek("/api/isler", basliklar={
                "X-Anahtar": v["anahtar"]})[0], 200)
        _, panel = self.istek("/api/panel", basliklar=d["oturum"])
        self.assertEqual([c["cihaz"] for c in panel["cihazlar"]],
                         ["Kasa PC", "Arka oda"])
        self.assertIsNotNone(panel["cihazlar"][0]["son_kullanim"])
        self.assertEqual(bir["dukkan"]["sayfa"][-len(d["kod"]):], d["kod"])

    def test_yanlis_sifre_ve_sinir(self):
        self.kaydol()
        self.sunucu.giris.limit = 2
        self.assertEqual(self.program_giris(sifre="yanlis")[0], 401)
        self.assertEqual(self.program_giris(sifre="yanlis")[0], 401)
        self.assertEqual(self.program_giris()[0], 429)

    def test_yonetici_programla_giremez(self):
        kod, _ = self.program_giris("yonetici@ornek.com",
                                    "yonetici-sifresi-123")
        self.assertEqual(kod, 401)

    def test_askidaki_dukkanin_anahtari_reddedilir(self):
        d = self.kaydol()
        self.onayla(d)
        _, v = self.program_giris()
        anahtar = {"X-Anahtar": v["anahtar"]}
        self.onayla(d, "askiya")
        for yol in ("/api/isler", "/api/dukkan"):
            self.assertEqual(self.istek(yol, basliklar=anahtar)[0], 403)
        kod, veri = self.program_giris()
        self.assertEqual((kod, veri["durum"]), (403, "askida"))
        self.onayla(d, "onayla")
        self.assertEqual(self.istek("/api/isler", basliklar=anahtar)[0], 200)

    def test_cikistan_sonra_anahtar_gecersiz(self):
        d = self.kaydol()
        self.onayla(d)
        _, bir = self.program_giris(cihaz="Bir")
        _, iki = self.program_giris(cihaz="Iki")
        a1, a2 = {"X-Anahtar": bir["anahtar"]}, {"X-Anahtar": iki["anahtar"]}
        kod, _ = self.json_istek("/api/program/cikis", {}, basliklar=a1)
        self.assertEqual(kod, 200)
        self.assertEqual(self.istek("/api/isler", basliklar=a1)[0], 401)
        self.assertEqual(self.json_istek("/api/program/cikis", {},
                                         basliklar=a1)[0], 401)
        self.assertEqual(self.istek("/api/isler", basliklar=a2)[0], 200)

    def test_panelden_cihaz_baglantisi_kesilir(self):
        d = self.kaydol()
        self.onayla(d)
        e = self.hazir_dukkan("Dükkan B", "b@ornek.com")
        _, v = self.program_giris()
        anahtar = {"X-Anahtar": v["anahtar"]}
        cihaz_id = self.depo.cihazlar(d["id"])[0]["id"]
        # Başka dükkanın oturumu bu cihazı kesemez; CSRF'siz de olmaz.
        self.assertEqual(self.json_istek(
            f"/api/panel/cihaz/{cihaz_id}/kes", {},
            basliklar=e["oturum"])[0], 404)
        self.assertEqual(self.json_istek(
            f"/api/panel/cihaz/{cihaz_id}/kes", {},
            basliklar={"Cookie": d["oturum"]["Cookie"]})[0], 403)
        self.assertEqual(self.istek("/api/isler", basliklar=anahtar)[0], 200)
        self.assertEqual(self.json_istek(
            f"/api/panel/cihaz/{cihaz_id}/kes", {},
            basliklar=d["oturum"])[0], 200)
        self.assertEqual(self.istek("/api/isler", basliklar=anahtar)[0], 401)


class IsAlanBilgisayarTestleri(DukkanTemeli):
    """C3: bir dükkânda siteden gelen işi tek bilgisayar alır.

    İlk bağlanan bilgisayar iş alandır; öteki bilgisayarlar iş listesini
    boş görür, dosya indiremez, fiyat gönderemez. Panelden değiştirilir;
    iş alan bilgisayarın bağlantısı kesilirse ilk soran devralır.
    """

    def program_giris(self, cihaz):
        kod, veri = self.json_istek("/api/program/giris", {
            "eposta": "a@ornek.com", "sifre": "dukkan-sifresi-1",
            "cihaz": cihaz})
        self.assertEqual(kod, 200, veri)
        return veri

    def iki_bilgisayar(self):
        d = self.kaydol()
        self.onayla(d)
        a = self.program_giris("Kasa PC")
        b = self.program_giris("Arka oda")
        return d, a, b

    def test_ilk_bilgisayar_is_alir(self):
        _, a, b = self.iki_bilgisayar()
        self.assertTrue(a["dukkan"]["is_alici"])
        self.assertFalse(b["dukkan"]["is_alici"])
        self.assertEqual(b["dukkan"]["alici_cihaz"], "Kasa PC")

    def test_is_iki_bilgisayara_dusmez(self):
        d, a, b = self.iki_bilgisayar()
        ka, kb = ({"X-Anahtar": a["anahtar"]}, {"X-Anahtar": b["anahtar"]})
        self.dukkana_yukle(d, [("odev.pdf", PDF)])
        kod, liste_b = self.istek("/api/isler", basliklar=kb)
        self.assertEqual(kod, 200)
        self.assertEqual(liste_b["isler"], [])
        self.assertFalse(liste_b["is_alici"])
        self.assertEqual(liste_b["alici_cihaz"], "Kasa PC")
        _, liste_a = self.istek("/api/isler", basliklar=ka)
        self.assertTrue(liste_a["is_alici"])
        self.assertEqual([i["ad"] for i in liste_a["isler"]], ["odev.pdf"])
        is_id = liste_a["isler"][0]["id"]
        kod, veri = self.istek(f"/api/is/{is_id}/dosya", basliklar=kb)
        self.assertEqual(kod, 409)
        self.assertIn("Kasa PC", veri["hata"])
        self.assertEqual(self.istek(f"/api/is/{is_id}/dosya",
                                    basliklar=ka)[0], 200)

    def test_silme_her_bilgisayardan_yapilabilir(self):
        # Bilgisayar iş alan olmaktan çıkmadan önce indirdiği işi
        # sunucudan silebilmeli; yoksa yeni iş alan bilgisayar aynı işi
        # bir daha indirir.
        d, a, b = self.iki_bilgisayar()
        self.dukkana_yukle(d, [("odev.pdf", PDF)])
        _, liste = self.istek("/api/isler",
                              basliklar={"X-Anahtar": a["anahtar"]})
        is_id = liste["isler"][0]["id"]
        kod, _ = self.istek(f"/api/is/{is_id}", yontem="DELETE",
                            basliklar={"X-Anahtar": b["anahtar"]})
        self.assertEqual(kod, 200)

    def test_fiyati_yalniz_is_alan_gonderir(self):
        _, a, b = self.iki_bilgisayar()
        fiyatlar = {"tek_yuz": 1, "tek_yuz_renkli": 5, "cift_yuz": 1.5,
                    "cift_yuz_renkli": 8, "dosya_tamami_renkli": False}
        kod, veri = self.json_istek("/api/dukkan/fiyatlar", fiyatlar,
                                    yontem="PUT",
                                    basliklar={"X-Anahtar": b["anahtar"]})
        self.assertEqual(kod, 409, veri)
        kod, veri = self.json_istek("/api/dukkan/fiyatlar", fiyatlar,
                                    yontem="PUT",
                                    basliklar={"X-Anahtar": a["anahtar"]})
        self.assertEqual(kod, 200, veri)

    def test_dukkan_bilgisi_rolu_soyler(self):
        _, a, b = self.iki_bilgisayar()
        _, va = self.istek("/api/dukkan", basliklar={"X-Anahtar": a["anahtar"]})
        _, vb = self.istek("/api/dukkan", basliklar={"X-Anahtar": b["anahtar"]})
        self.assertTrue(va["dukkan"]["is_alici"])
        self.assertFalse(vb["dukkan"]["is_alici"])
        self.assertEqual(vb["dukkan"]["alici_cihaz"], "Kasa PC")

    def test_panelden_is_alan_degistirilir(self):
        d, a, b = self.iki_bilgisayar()
        e = self.hazir_dukkan("Dükkan B", "b@ornek.com")
        cihazlar = self.depo.cihazlar(d["id"])
        self.assertEqual([c["is_alir"] for c in cihazlar], [1, 0])
        b_id = cihazlar[1]["id"]
        yol = f"/api/panel/cihaz/{b_id}/alici"
        # CSRF'siz ve başka dükkânın oturumuyla olmaz
        self.assertEqual(self.json_istek(yol, {}, basliklar={
            "Cookie": d["oturum"]["Cookie"]})[0], 403)
        self.assertEqual(self.json_istek(yol, {},
                                         basliklar=e["oturum"])[0], 404)
        self.assertEqual(self.json_istek(yol, {},
                                         basliklar=d["oturum"])[0], 200)
        self.dukkana_yukle(d, [("odev.pdf", PDF)])
        _, liste_a = self.istek("/api/isler",
                                basliklar={"X-Anahtar": a["anahtar"]})
        _, liste_b = self.istek("/api/isler",
                                basliklar={"X-Anahtar": b["anahtar"]})
        self.assertEqual(liste_a["isler"], [])
        self.assertEqual(len(liste_b["isler"]), 1)
        _, panel = self.istek("/api/panel", basliklar=d["oturum"])
        self.assertEqual([c["is_alir"] for c in panel["cihazlar"]], [0, 1])

    def test_is_alan_cikinca_ilk_soran_devralir(self):
        _, a, b = self.iki_bilgisayar()
        self.json_istek("/api/program/cikis", {},
                        basliklar={"X-Anahtar": a["anahtar"]})
        _, liste_b = self.istek("/api/isler",
                                basliklar={"X-Anahtar": b["anahtar"]})
        self.assertTrue(liste_b["is_alici"])

    def test_eski_veritabanina_sutun_eklenir(self):
        db = sqlite3.connect(str(self.depo.veri / "copyg.db"))
        db.execute("ALTER TABLE program_anahtar DROP COLUMN is_alir")
        db.commit()
        db.close()
        yeni = sunucu.Depo(self.ayarlar, kok=self.kok)
        sutunlar = {s["name"] for s in yeni._hepsi(
            "PRAGMA table_info(program_anahtar)")}
        self.assertIn("is_alir", sutunlar)
        yeni.kapat()


class DukkanSifreTestleri(DukkanTemeli):
    """C8: yönetici dükkân şifresini sunucuda sıfırlar
    (`sunucu.py dukkan-sifre <eposta>`)."""

    ESKI_SIFRE = "dukkan-sifresi-1"
    YENI = "yepyeni-sifre-42"

    def test_sifre_degisir_oturumlar_kapanir_anahtar_kalir(self):
        d = self.hazir_dukkan()
        ikinci = self.giris("a@ornek.com", self.ESKI_SIFRE)
        b = self.kaydol("Kırtasiye B", "b@ornek.com")
        yonetici = self.yonetici()
        self.assertEqual(self.istek("/api/panel", basliklar=d["oturum"])[0],
                         200)

        kapanan = self.depo.dukkan_sifre_degistir("a@ornek.com", self.YENI)

        self.assertEqual(kapanan, 2)
        for cerez in (d["oturum"], ikinci):
            self.assertEqual(self.istek("/api/panel", basliklar=cerez)[0],
                             401)
        # Başka dükkânın ve yöneticinin oturumu etkilenmez.
        self.assertEqual(self.istek("/api/panel", basliklar=b["oturum"])[0],
                         200)
        self.assertEqual(self.istek("/api/yonetim/dukkanlar",
                                    basliklar=yonetici)[0], 200)
        # Eski şifre geçmez, yenisi geçer.
        kod, _ = self.json_istek("/api/hesap/giris", {
            "eposta": "a@ornek.com", "sifre": self.ESKI_SIFRE})
        self.assertEqual(kod, 401)
        self.giris("a@ornek.com", self.YENI)
        # Programın cihaz anahtarı geçerli kalır (dükkân işi durmaz).
        self.assertEqual(self.istek("/api/isler", basliklar=d["anahtar"])[0],
                         200)

    def test_bilinmeyen_eposta_ve_kisa_sifre_reddedilir(self):
        for eposta in ("yok@ornek.com", "yonetici@ornek.com", ""):
            with self.assertRaises(sunucu.IstekHatasi, msg=eposta):
                self.depo.dukkan_sifre_degistir(eposta, self.YENI)
        self.kaydol()
        for kisa in ("", "123456789", "x" * 201, None):
            with self.assertRaises(sunucu.IstekHatasi, msg=repr(kisa)):
                self.depo.dukkan_sifre_degistir("a@ornek.com", kisa)
        self.giris("a@ornek.com", self.ESKI_SIFRE)   # değişmedi

    def test_komut_satiri(self):
        self.kaydol()
        cikti = io.StringIO()
        with mock.patch.object(sunucu.getpass, "getpass",
                               side_effect=[self.YENI, self.YENI]), \
                redirect_stdout(cikti):
            sunucu.dukkan_sifre_komutu(self.ayarlar, ["A@Ornek.com "],
                                       depo=self.depo)
        self.assertIn("1 açık oturum kapatıldı", cikti.getvalue())
        self.assertNotIn(self.YENI, cikti.getvalue())
        self.giris("a@ornek.com", self.YENI)

    def test_komut_satiri_uyusmayan_ya_da_kisa_sifre(self):
        self.kaydol()
        for girdiler in ([self.YENI, "baska-sifre-99"], ["kisa", "kisa"]):
            with mock.patch.object(sunucu.getpass, "getpass",
                                   side_effect=girdiler), \
                    self.assertRaises(SystemExit):
                sunucu.dukkan_sifre_komutu(self.ayarlar, ["a@ornek.com"],
                                           depo=self.depo)
        with self.assertRaises(SystemExit):
            sunucu.dukkan_sifre_komutu(self.ayarlar, ["yok@ornek.com"],
                                       depo=self.depo)
        self.giris("a@ornek.com", self.ESKI_SIFRE)

    def test_main_komutu_tanir(self):
        with mock.patch.object(sunucu, "dukkan_sifre_komutu") as komut, \
                mock.patch.object(sunucu, "ayarlari_yukle",
                                  return_value=self.ayarlar), \
                mock.patch.object(sunucu.sys, "argv",
                                  ["sunucu.py", "dukkan-sifre", "a@ornek.com"]):
            sunucu.main()
        komut.assert_called_once_with(self.ayarlar, ["a@ornek.com"])

RFC_GIZLI = base64.b32encode(b"12345678901234567890").decode()


class TotpTestleri(unittest.TestCase):
    """C9: RFC 6238 (TOTP, SHA-1, 30 saniye) — RFC'nin örnek değerleri."""

    def test_rfc6238_ornekleri(self):
        for zaman, sekiz in ((59, "94287082"), (1111111109, "07081804"),
                             (1111111111, "14050471"),
                             (1234567890, "89005924"),
                             (2000000000, "69279037"),
                             (20000000000, "65353130")):
            with self.subTest(zaman=zaman):
                adim = zaman // 30
                self.assertEqual(sunucu.totp_kodu(RFC_GIZLI, adim, 8), sekiz)
                self.assertEqual(sunucu.totp_kodu(RFC_GIZLI, adim), sekiz[2:])

    def test_pencere_ve_tekrar(self):
        adim = 1000
        kod = sunucu.totp_kodu(RFC_GIZLI, adim)
        self.assertEqual(sunucu.totp_adimi_bul(RFC_GIZLI, kod, adim, None),
                         adim)
        # Saat kayması: bir adım önce/sonra kabul, iki adım değil.
        self.assertEqual(sunucu.totp_adimi_bul(RFC_GIZLI, kod, adim + 1,
                                               None), adim)
        self.assertEqual(sunucu.totp_adimi_bul(RFC_GIZLI, kod, adim - 1,
                                               None), adim)
        self.assertIsNone(sunucu.totp_adimi_bul(RFC_GIZLI, kod, adim + 2,
                                                None))
        # Kullanılmış adım (ve öncesi) yeniden kabul edilmez.
        self.assertIsNone(sunucu.totp_adimi_bul(RFC_GIZLI, kod, adim, adim))
        for bozuk in ("", "12345", "1234567", "abcdef", None, 123456):
            self.assertIsNone(sunucu.totp_adimi_bul(RFC_GIZLI, bozuk, adim,
                                                    None), bozuk)
        # Boşluklu yazım kabul edilir ("123 456").
        self.assertEqual(sunucu.totp_adimi_bul(
            RFC_GIZLI, kod[:3] + " " + kod[3:], adim, None), adim)

    def test_uc_birim_qr_kareleri_dogru(self):
        """Komutun ekrana çizdiği QR, QR matrisiyle kare kare aynıdır."""
        uri = ("otpauth://totp/copyg.tech:y%40ornek.com?secret=" + RFC_GIZLI
               + "&issuer=copyg.tech&algorithm=SHA1&digits=6&period=30")
        matris = qrkod.QR(uri.encode("utf-8")).m
        cizim = sunucu.uc_birim_qr(uri)
        satirlar = []
        for satir in cizim.split("\n"):
            ust, alt = [], []
            for u, a in re.findall(r"\x1b\[(\d+);(\d+)m\u2580", satir):
                ust.append(u == "30")
                alt.append(a == "40")
            satirlar += [ust, alt]
        kenar = 2
        boy = len(matris)
        for y, satir in enumerate(satirlar):
            for x, koyu in enumerate(satir):
                beklenen = (kenar <= y < boy + kenar and kenar <= x < boy + kenar
                            and matris[y - kenar][x - kenar])
                self.assertEqual(koyu, beklenen, (y, x))
        self.assertGreaterEqual(len(satirlar), boy + 2 * kenar)

    def test_gizli_uretimi(self):
        gizli = sunucu.totp_gizli_uret()
        self.assertRegex(gizli, r"^[A-Z2-7]{32}$")
        self.assertNotEqual(gizli, sunucu.totp_gizli_uret())


class YoneticiIkiAdimTestleri(DukkanTemeli):
    """C9: yönetici girişinde iki adımlı doğrulama (telefon uygulaması)."""

    EPOSTA, SIFRE = "yonetici@ornek.com", "yonetici-sifresi-123"

    def _adim(self, kayma=0):
        return int(self.an[0].timestamp()) // 30 + kayma

    def _kod(self, kayma=0):
        return sunucu.totp_kodu(RFC_GIZLI, self._adim(kayma))

    def _giris(self, kod=None):
        veri = {"eposta": self.EPOSTA, "sifre": self.SIFRE}
        if kod is not None:
            veri["kod"] = kod
        return self.json_istek("/api/hesap/giris", veri)

    def test_kapaliyken_kod_istenmez(self):
        kod, veri = self._giris()
        self.assertEqual(kod, 200, veri)

    def test_kod_istenir_dogrulanir_tekrar_kullanilamaz(self):
        self.depo.yonetici_totp_ayarla(self.EPOSTA, RFC_GIZLI)
        kod, veri = self._giris()
        self.assertEqual(kod, 401)
        self.assertTrue(veri["kod_gerekli"])
        self.assertFalse(veri["kod_yanlis"])
        self.assertNotIn("Set-Cookie", self.son_basliklar)
        kod, veri = self._giris("000000" if self._kod() != "000000"
                                else "111111")
        self.assertEqual(kod, 401)
        self.assertTrue(veri["kod_yanlis"])
        kod, veri = self._giris(self._kod())
        self.assertEqual(kod, 200, veri)
        self.assertEqual(veri["tur"], "yonetici")
        cerez = {"Cookie": self.cerez()}
        self.assertEqual(self.istek("/api/yonetim/dukkanlar",
                                    basliklar=cerez)[0], 200)
        # Aynı kod ikinci kez geçmez; sonraki 30 saniyenin kodu geçer.
        self.assertEqual(self._giris(self._kod())[0], 401)
        self.an[0] += timedelta(seconds=30)
        self.assertEqual(self._giris(self._kod())[0], 200)

    def test_yanlis_sifrede_kod_sorulmaz(self):
        self.depo.yonetici_totp_ayarla(self.EPOSTA, RFC_GIZLI)
        kod, veri = self.json_istek("/api/hesap/giris", {
            "eposta": self.EPOSTA, "sifre": "yanlis-sifre-000",
            "kod": self._kod()})
        self.assertEqual(kod, 401)
        self.assertNotIn("kod_gerekli", veri)

    def test_yanlis_kod_hata_sinirina_sayilir(self):
        self.depo.yonetici_totp_ayarla(self.EPOSTA, RFC_GIZLI)
        yanlis = "000000" if self._kod() != "000000" else "111111"
        for _ in range(10):
            self.assertEqual(self._giris(yanlis)[0], 401)
        self.assertEqual(self._giris(self._kod())[0], 429)

    def test_dukkan_girisi_etkilenmez(self):
        self.depo.yonetici_totp_ayarla(self.EPOSTA, RFC_GIZLI)
        self.kaydol()
        self.giris("a@ornek.com", "dukkan-sifresi-1")

    def test_sifre_degisince_iki_adim_kalir(self):
        self.depo.yonetici_totp_ayarla(self.EPOSTA, RFC_GIZLI)
        self.depo.yonetici_ekle(self.EPOSTA, self.SIFRE)
        self.assertEqual(self._giris()[0], 401)

    def test_komut_satiri_acar_ve_kapatir(self):
        cikti = io.StringIO()
        with mock.patch.object(sunucu, "totp_gizli_uret",
                               return_value=RFC_GIZLI), \
                mock.patch("builtins.input", return_value=self._kod()), \
                redirect_stdout(cikti):
            sunucu.yonetici_2fa_komutu(self.ayarlar, [self.EPOSTA],
                                       depo=self.depo)
        self.assertIn("açıldı", cikti.getvalue())
        self.assertIn("otpauth://totp/", cikti.getvalue())
        # Komutta onaylanan kod girişte yeniden kullanılamaz.
        self.assertEqual(self._giris(self._kod())[0], 401)
        self.an[0] += timedelta(seconds=30)
        self.assertEqual(self._giris(self._kod())[0], 200)
        with redirect_stdout(io.StringIO()):
            sunucu.yonetici_2fa_komutu(self.ayarlar, [self.EPOSTA, "--kapat"],
                                       depo=self.depo)
        self.assertEqual(self._giris()[0], 200)

    def test_komut_satiri_yanlis_kodda_acmaz(self):
        yanlis = "000000" if self._kod() != "000000" else "111111"
        with mock.patch.object(sunucu, "totp_gizli_uret",
                               return_value=RFC_GIZLI), \
                mock.patch("builtins.input", return_value=yanlis), \
                redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit):
            sunucu.yonetici_2fa_komutu(self.ayarlar, [self.EPOSTA],
                                       depo=self.depo)
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            sunucu.yonetici_2fa_komutu(self.ayarlar, ["yok@ornek.com"],
                                       depo=self.depo)
        self.assertEqual(self._giris()[0], 200)

    def test_main_komutu_tanir(self):
        with mock.patch.object(sunucu, "yonetici_2fa_komutu") as komut, \
                mock.patch.object(sunucu, "ayarlari_yukle",
                                  return_value=self.ayarlar), \
                mock.patch.object(sunucu.sys, "argv",
                                  ["sunucu.py", "yonetici-2fa", "y@ornek.com"]):
            sunucu.main()
        komut.assert_called_once_with(self.ayarlar, ["y@ornek.com"])

    def test_eski_veritabani_tasinir(self):
        with tempfile.TemporaryDirectory() as klasor:
            veri = Path(klasor) / "veri"
            veri.mkdir()
            db = sqlite3.connect(str(veri / "copyg.db"))
            db.execute("CREATE TABLE yonetici (id INTEGER PRIMARY KEY, "
                       "eposta TEXT UNIQUE NOT NULL, sifre_ozet TEXT NOT NULL)")
            db.execute("INSERT INTO yonetici (eposta, sifre_ozet) VALUES "
                       "(?, ?)", ("eski@ornek.com",
                                  sunucu.sifre_ozetle("eski-sifre-1234")))
            db.commit()
            db.close()
            depo = sunucu.Depo(dict(self.ayarlar), kok=Path(klasor))
            bilgi = depo.yonetici_giris_bilgisi("eski@ornek.com")
            self.assertIsNone(bilgi["totp_gizli"])
            depo.yonetici_totp_ayarla("eski@ornek.com", RFC_GIZLI)
            self.assertEqual(depo.yonetici_giris_bilgisi(
                "eski@ornek.com")["totp_gizli"], RFC_GIZLI)
            depo.kapat()

    def test_giris_sayfasinda_kod_alani(self):
        sayfa = (SITE / "giris.html").read_text(encoding="utf-8")
        self.assertRegex(sayfa, r'<div class="alan" id="kod-alan" hidden>')
        self.assertIn('name="kod"', sayfa)
        self.assertIn('autocomplete="one-time-code"', sayfa)
        hesap = (SITE / "hesap.js").read_text(encoding="utf-8")
        self.assertIn("kod_gerekli", hesap)

class ProgramSayfasiTestleri(DukkanTemeli):
    def test_paket_yokken_yakinda(self):
        self.assertEqual(self.istek("/program")[0], 200)
        kod, veri = self.istek("/api/program/surum")
        self.assertEqual((kod, veri["hazir"]), (200, False))
        self.assertEqual(self.istek("/program/indir")[0], 404)

    def test_paket_varken_surum_ve_ozet(self):
        import hashlib
        klasor = self.kok / "program"
        klasor.mkdir()
        self.ayarlar["program_klasoru"] = str(klasor)
        zip_veri = b"PK\x03\x04 deneme paketi"
        (klasor / "copyg-program-1.0.0.zip").write_bytes(zip_veri)
        (klasor / "surum.json").write_text(json.dumps({
            "surum": "1.0.0", "dosya": "copyg-program-1.0.0.zip"}))
        _, veri = self.istek("/api/program/surum")
        self.assertEqual((veri["hazir"], veri["surum"], veri["sha256"]),
                         (True, "1.0.0", hashlib.sha256(zip_veri).hexdigest()))
        kod, inen = self.istek("/program/indir")
        self.assertEqual(kod, 200)
        self.assertIn("attachment", self.son_basliklar["Content-Disposition"])
        (klasor / "surum.json").write_text(json.dumps({
            "surum": "1", "dosya": "../sunucu.py"}))
        self.assertFalse(self.istek("/api/program/surum")[1]["hazir"])


class QRTestleri(unittest.TestCase):
    """QR'ı geri okuyup (biçim bitleri, Reed-Solomon, veri) denetler."""

    @staticmethod
    def coz(qr):
        b, m = qr.boy, qr.m
        bicim1 = 0
        konumlar1 = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] \
            + [(14 - i, 8) for i in range(9, 15)]
        konumlar2 = [(b - 1 - i, 8) for i in range(8)] \
            + [(8, b - 15 + i) for i in range(8, 15)]
        for i, (x, y) in enumerate(konumlar1):
            bicim1 |= int(m[y][x]) << i
        bicim2 = 0
        for i, (x, y) in enumerate(konumlar2):
            bicim2 |= int(m[y][x]) << i
        assert bicim1 == bicim2, "biçim bitlerinin iki kopyası farklı"
        veri = (bicim1 ^ 0x5412) >> 10
        kalan = veri
        for _ in range(10):
            kalan = (kalan << 1) ^ ((kalan >> 9) * 0x537)
        assert ((veri << 10) | kalan) ^ 0x5412 == bicim1, "BCH hatalı"
        assert veri >> 3 == 0, "seviye M değil"
        maske = veri & 7
        kopya = [list(s) for s in m]
        qr.m = kopya
        qr._maske(maske)
        bitler, sag = [], b - 1
        while sag >= 1:
            if sag == 6:
                sag = 5
            for dikey in range(b):
                for j in range(2):
                    x = sag - j
                    yukari = ((sag + 1) & 2) == 0
                    y = (b - 1 - dikey) if yukari else dikey
                    if not qr.islev[y][x]:
                        bitler.append(int(kopya[y][x]))
            sag -= 2
        qr.m = m
        kelime = [int("".join(map(str, bitler[i:i + 8])), 2)
                  for i in range(0, len(bitler) // 8 * 8, 8)]
        s = qr.surum
        blok, ecc = qrkod._BLOK_M[s], qrkod._ECC_M[s]
        ham = qrkod._ham_modul(s) // 8
        kisa = blok - ham % blok
        kisa_uz = ham // blok
        bloklar = [[] for _ in range(blok)]
        k = 0
        for i in range(kisa_uz + 1):
            for j in range(blok):
                if i != kisa_uz - ecc or j >= kisa:
                    bloklar[j].append(kelime[k])
                    k += 1
        veri_kelime = []
        for j, bl in enumerate(bloklar):
            if j < kisa:
                bl.insert(kisa_uz - ecc, 0)
                dat = bl[:kisa_uz - ecc]
            else:
                dat = bl[:kisa_uz - ecc + 1]
            ecc_kelime = bl[-ecc:]
            assert qrkod._rs_kalan(dat, qrkod._rs_bolen(ecc)) == ecc_kelime, \
                "Reed-Solomon tutmuyor"
            veri_kelime += dat
        bit = "".join(f"{x:08b}" for x in veri_kelime)
        assert bit[:4] == "0100", "bayt kipi değil"
        uz_bit = 8 if s <= 9 else 16
        uz = int(bit[4:4 + uz_bit], 2)
        bas = 4 + uz_bit
        return bytes(int(bit[bas + 8 * i: bas + 8 * i + 8], 2)
                     for i in range(uz)).decode("utf-8")

    def test_qr_geri_okunur(self):
        for metin in ("https://copyg.tech/d/AbCdEfGh12345678",
                      "https://copyg.tech/",
                      "https://ornek.example/d/" + "x" * 120):
            with self.subTest(metin=metin):
                qr = qrkod.QR(metin.encode("utf-8"))
                self.assertEqual(self.coz(qr), metin)
                self.assertEqual(qr.boy, qr.surum * 4 + 17)

    def test_svg(self):
        svg = qrkod.qr_svg("https://copyg.tech/d/abc")
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn('fill="#000"', svg)


class SiteTestleri(DukkanTemeli):
    def test_dil_anahtarlari_bes_dilde_ayni(self):
        metin = (SITE / "diller.js").read_text(encoding="utf-8")
        bloklar = re.split(r"\n  (tr|en|ru|fa|ar): \{", metin)[1:]
        anahtarlar = {}
        for kod, govde in zip(bloklar[::2], bloklar[1::2]):
            anahtarlar[kod] = set(re.findall(r"^\s{4}(\w+):", govde, re.M))
        self.assertEqual(set(anahtarlar), {"tr", "en", "ru", "fa", "ar"})
        for kod, a in anahtarlar.items():
            self.assertEqual(a, anahtarlar["tr"], kod)
        self.assertIn('yon: "rtl"', bloklar[7])
        # Kodda kullanılan her anahtar diller.js'te var.
        kullanilan = set()
        for dosya in SITE.glob("*.*"):
            if dosya.suffix in (".html", ".js") and dosya.name != "diller.js":
                icerik = dosya.read_text(encoding="utf-8")
                kullanilan |= set(re.findall(
                    r'data-i18n(?:-aria|-ph)?="(\w+)"', icerik))
                kullanilan |= set(re.findall(r'\bt\("(\w+)"[,)]', icerik))
        self.assertEqual(kullanilan - anahtarlar["tr"], set())

    def test_panelde_a3_carpani(self):
        """D7: panel fiyat tablosu A3 çarpanını da gösterir."""
        panel = (SITE / "panel.js").read_text(encoding="utf-8")
        self.assertIn('t("f_a3")', panel)
        self.assertIn("a3_carpani", panel)

    def test_panelde_foto_anahtari_gizli(self):
        """D8: foto sözleşmede kalır ama panelde anahtarı çizilmez."""
        panel = (SITE / "panel.js").read_text(encoding="utf-8")
        self.assertIn('"foto"', panel)
        self.assertIn("GORUNEN_HIZMETLER.forEach", panel)
        self.assertNotIn("    HIZMETLER.forEach", panel)

    def test_musteri_sayfasinda_resimli_adimlar(self):
        """D9: adımlar numara yerine küçük çizimlerle gösterilir."""
        sayfa = (SITE / "index.html").read_text(encoding="utf-8")
        bas = sayfa.index('class="adimlar"')
        blok = sayfa[bas:sayfa.index("</ol>", bas)]
        self.assertEqual(blok.count("<svg"), 3)
        for n in (1, 2, 3):
            self.assertRegex(blok, rf'<li id="adim-{n}"[^>]*>')
            self.assertIn(f'<span data-i18n="adim{n}"></span>', blok)
        # ortak.js data-i18n öğesinin içini siler: <li>'de olursa çizim gider.
        self.assertNotRegex(blok, r"<li[^>]*data-i18n")

    def test_vitrin_sayfalari(self):
        """Tanıtım ve program sayfaları: yalnız kendi dosyaları (CSP 'self'),
        satır içi stil/betik yok, program.js'in öğeleri yerinde."""
        for yol in ("/vitrin.css", "/vitrin.js"):
            self.assertEqual(self.istek(yol)[0], 200, yol)
        for ad in ("tanitim.html", "program.html"):
            sayfa = (SITE / ad).read_text(encoding="utf-8")
            with self.subTest(sayfa=ad):
                self.assertNotRegex(sayfa, r'(src|href)="(https?:)?//')
                self.assertNotRegex(sayfa, r"\sstyle=")
                self.assertNotRegex(sayfa, r"<style|<script>")
                self.assertIn('href="/vitrin.css"', sayfa)
        program = (SITE / "program.html").read_text(encoding="utf-8")
        for kimlik in ("yakinda", "paket", "p-surum", "p-tarih", "p-boyut",
                       "p-sha", "p-indir"):
            self.assertIn(f'id="{kimlik}"', program)
        css = (SITE / "vitrin.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
        self.assertNotRegex(css, r"url\((\"|')?(https?:)?//")

    def test_eski_yukleme_yolu_kapanir(self):
        """D1: varsayılan dükkân kapalıyken kodsuz /api/yukle de kapalı."""
        self.depo.ayarlar["ana_sayfa_varsayilan_dukkan"] = False
        govde, tur = govde_olustur([("a.pdf", PDF)], [{}])
        kod, _ = self.istek("/api/yukle", govde, tur)
        self.assertEqual(kod, 404)

    def test_pdf_belgesi_pdfjs_6_ile_kapatilir(self):
        """pdf.js 6'da belgenin destroy() yöntemi yok; loadingTask.destroy().

        Eskiden dosyaKaldir s.pdf.destroy() çağırıp hata veriyordu: PDF
        kartı kaldırılamıyor, "Yeni dosya gönder" çalışmıyordu.
        """
        pdfjs = (SITE / "vendor" / "pdfjs" / "pdf.min.mjs").read_text(
            encoding="utf-8")
        bas = pdfjs.index("class PDFDocumentProxy{")
        sinif = pdfjs[bas:pdfjs.index("class ", bas + 10)]
        self.assertNotRegex(sinif, r"[;{}](?:async )?destroy\(")
        self.assertIn("get loadingTask()", sinif)
        uygulama = (SITE / "uygulama.js").read_text(encoding="utf-8")
        self.assertNotIn(".pdf.destroy(", uygulama)
        self.assertIn(".pdf.loadingTask.destroy(", uygulama)

    def test_sayfalar_ve_dosyalar_servis_edilir(self):
        for yol in ("/", "/giris", "/kayit", "/panel", "/yonetim",
                    "/ortak.js", "/fiyat.js", "/panel.js", "/yonetim.js",
                    "/hesap.js", "/tanitim.js", "/simge.svg"):
            with self.subTest(yol=yol):
                self.assertEqual(self.istek(yol)[0], 200)

    def test_tanitim_sayfasi(self):
        self.depo.ayarlar["ana_sayfa_varsayilan_dukkan"] = False
        kod, metin = self.istek("/")
        self.assertEqual(kod, 200)
        self.assertIn("tanitim_baslik", metin)
        self.assertEqual(self.istek("/api/sayfa")[0], 404)

    def test_vendor_yol_kacisi(self):
        for yol in ("/vendor/pdfjs/../../sunucu.py",
                    "/vendor/pdfjs/%2e%2e/sunucu.py",
                    "/vendor/pdfjs/yok.mjs"):
            with self.subTest(yol=yol):
                self.assertEqual(self.istek(yol)[0], 404)

    def test_eski_veri_aktarilir(self):
        veri = self.kok / "eski" / "veri"
        (veri / "dosyalar" / ("a" * 32)).mkdir(parents=True)
        (veri / "dosyalar" / ("a" * 32) / "x.pdf").write_bytes(PDF)
        (veri / "isler.json").write_text(json.dumps({"a" * 32: {
            "id": "a" * 32, "sira": 4, "tarih": "2026-11-15",
            "olusturma": "2026-11-15T09:00:00", "dosya": "x.pdf",
            "boyut": len(PDF), "ayar": {"renk": "renkli", "kopya": 2},
            "kaynak": "yukleme", "durum": "bekliyor"}}), encoding="utf-8")
        (veri / "sayac.json").write_text('{"tarih": "2026-11-15", "son": 4}')
        depo = sunucu.Depo(dict(self.ayarlar, veri_klasoru="veri"),
                           kok=self.kok / "eski", saat=lambda: self.an[0])
        kayit = depo.is_getir("a" * 32, depo.varsayilan_id)
        self.assertEqual((kayit["sira"], kayit["ayar"]["kopya"]), (4, 2))
        self.assertTrue(depo.dosya_yolu("a" * 32).is_file())
        self.assertEqual(depo.yeni_sira(), 5)
        self.assertFalse((veri / "isler.json").exists())
        depo.kapat()


if __name__ == "__main__":
    unittest.main(verbosity=2)
