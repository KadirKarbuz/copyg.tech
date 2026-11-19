# -*- coding: utf-8 -*-
"""Dükkan programının yükleme sunucusuyla konuştuğu küçük istemci.

Sunucu adresi ve anahtar `ayarlar.json` dosyasından okunur. Bu modül yalnız
HTTP konuşur; pencere açmaz, dosya saymaz, yazdırmaz.

Sunucu uçları (X-Anahtar dışındakiler anahtar ister):
    POST   /api/program/giris            e-posta + şifre → anahtar (anahtarsız)
    POST   /api/program/cikis            anahtarı sunucudan siler
    GET    /api/isler[?durum=bekliyor]   yeni işleri listeler
    GET    /api/is/<id>/dosya            dosyayı indirir (eski: /api/dosya/<id>)
    POST   /api/is/<id>/durum            durumu değiştirir (eski: /api/durum/<id>)
    DELETE /api/is/<id>                  işi ve dosyasını siler
    GET    /api/saglik                   anahtarsız sağlık kontrolü
    GET    /api/dukkan                   dükkan bilgisi ("dukkan" nesnesinde)
    PUT    /api/dukkan/fiyatlar          fiyatları siteye bildirir
    PUT    /api/dukkan/hizmetler         hizmetleri/duyuruyu siteye bildirir

Hata yanıtı her uçta {"basarili": false, "hata": "..."} biçimindedir.
401 anahtar geçersiz, 403 dükkan onaylı değil (yanıtta "durum").
Bu iki durumda yoklama durdurulmalıdır; `YetkiHatasi` bunun içindir.
"""

import json
import shutil
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ZAMAN_ASIMI = 10  # saniye


class SunucuHatasi(Exception):
    """Sunucu bir isteği reddetti (sınır, bulunamadı, bozuk gövde...)."""

    def __init__(self, mesaj, kod=None):
        super().__init__(mesaj)
        self.mesaj = mesaj
        self.kod = kod


class YetkiHatasi(SunucuHatasi):
    """Anahtar geçersiz (401) ya da dükkan onaylı değil (403).

    `durum` 403 yanıtındaki bekliyor/reddedildi/askida değeridir.
    Bu hatadan sonra yoklama durdurulmalıdır.
    """

    def __init__(self, mesaj, kod, durum=None):
        super().__init__(mesaj, kod)
        self.durum = durum


class BaglantiHatasi(Exception):
    """Sunucuya ulaşılamadı (kapalı, adres yanlış, ağ yok...)."""


def adres_duzenle(adres):
    """Kullanıcının yazdığı adresi https://... biçimine getirir.

    Şema yazılmamışsa güvenli varsayılan https'tir; açıkça http://
    yazılmışsa korunur (yalnız yerel denemede kullanılmalıdır).
    """
    adres = (adres or "").strip().rstrip("/")
    if not adres:
        raise BaglantiHatasi("Sunucu adresi ayarlanmamış.")
    if "://" not in adres:
        adres = "https://" + adres
    return adres


def guvensiz_http_mi(adres):
    """Adres http:// ile başlıyorsa ve yerel makine değilse True."""
    parca = urllib.parse.urlsplit(adres)
    if parca.scheme.lower() != "http":
        return False
    return (parca.hostname or "").lower() not in ("127.0.0.1", "localhost",
                                                  "::1")


def _alan_adi(adres):
    """Adresin alan adı, küçük harfle ve baştaki 'www.' olmadan."""
    ad = (urllib.parse.urlsplit(adres).hostname or "").lower()
    return ad[4:] if ad.startswith("www.") else ad


def dukkan_sayfasi(bilgi, sunucu_adresi):
    """Dükkânın müşteri sayfasının adresi (QR koda yazılır); yoksa None.

    Adres, sunucunun `GET /api/dukkan` ya da giriş yanıtındaki `sayfa`
    alanıdır (çok dükkanlı sitede `https://alan/d/<kod>`). Yalnız http(s),
    sunucuyla aynı alan adında ve yerel deneme dışında https olan adres
    kabul edilir; QR'a başka bir yer yazılmaz.
    """
    if not isinstance(bilgi, dict):
        return None
    sayfa = bilgi.get("sayfa")
    if not isinstance(sayfa, str) or not sayfa.strip():
        return None
    sayfa = sayfa.strip()
    try:
        parca = urllib.parse.urlsplit(sayfa)
        sunucu = adres_duzenle(sunucu_adresi)
    except (ValueError, BaglantiHatasi):
        return None
    if parca.scheme.lower() not in ("http", "https") or not parca.hostname:
        return None
    if guvensiz_http_mi(sayfa):
        return None
    if _alan_adi(sayfa) != _alan_adi(sunucu):
        return None
    return sayfa


class Istemci:
    """Anahtarlı sunucu uçlarına basit erişim."""

    def __init__(self, adres, anahtar, zaman_asimi=ZAMAN_ASIMI):
        self.adres = adres_duzenle(adres)
        self.anahtar = anahtar or ""
        self.zaman_asimi = zaman_asimi
        # Son iş listesinde sunucunun söylediği rol: bu bilgisayar dükkânın
        # "iş alan" bilgisayarı mı (True/False); eski sunucuda None.
        self.alici = None
        self.alici_cihaz = None

    # -- iç yardımcı -----------------------------------------------------

    def _istek_nesnesi(self, yontem, yol, veri=None, basliklar=None,
                       anahtar_gerekli=True):
        gonderilecek = {}
        if anahtar_gerekli:
            gonderilecek["X-Anahtar"] = self.anahtar
        gonderilecek.update(basliklar or {})
        return urllib.request.Request(self.adres + yol, data=veri,
                                      method=yontem, headers=gonderilecek)

    def _http_hatasi(self, e):
        ham = e.read()
        mesaj = f"Sunucu isteği reddetti ({e.code})."
        durum = None
        try:
            veri_json = json.loads(ham.decode("utf-8"))
            if isinstance(veri_json, dict):
                if veri_json.get("hata"):
                    mesaj = str(veri_json["hata"])
                durum = veri_json.get("durum")
        except Exception:
            pass
        if e.code in (401, 403):
            return YetkiHatasi(mesaj, e.code,
                               durum if isinstance(durum, str) else None)
        return SunucuHatasi(mesaj, e.code)

    def _istek(self, yontem, yol, veri=None, basliklar=None,
               anahtar_gerekli=True):
        istek = self._istek_nesnesi(yontem, yol, veri, basliklar,
                                    anahtar_gerekli)
        try:
            with urllib.request.urlopen(istek,
                                        timeout=self.zaman_asimi) as cevap:
                return cevap.status, dict(cevap.headers), cevap.read()
        except urllib.error.HTTPError as e:
            raise self._http_hatasi(e)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            neden = getattr(e, "reason", e)
            raise BaglantiHatasi(
                f"Sunucuya ulaşılamadı ({self.adres}). {neden}")

    def _json_iste(self, yontem, yol, veri=None, basliklar=None,
                   anahtar_gerekli=True):
        _, _, govde = self._istek(yontem, yol, veri, basliklar,
                                  anahtar_gerekli)
        try:
            veri_json = json.loads(govde.decode("utf-8"))
        except Exception:
            raise SunucuHatasi("Sunucudan anlaşılamayan yanıt geldi.")
        if isinstance(veri_json, dict) and veri_json.get("basarili") is False:
            raise SunucuHatasi(
                str(veri_json.get("hata") or "Sunucu isteği reddetti."))
        return veri_json

    # -- genel -----------------------------------------------------------

    def saglik(self):
        """Sunucu ayakta mı? (Anahtar gerekmez.)"""
        veri = self._json_iste("GET", "/api/saglik")
        return veri.get("durum") == "tamam"

    # -- program girişi --------------------------------------------------

    def giris_yap(self, eposta, sifre, cihaz):
        """Dükkan hesabıyla giriş yapar; cihaza özel anahtarı döndürür.

        Şifre yalnız bu istekte kullanılır; hiçbir yere yazılmaz.
        Dönüş: {"anahtar": "...", "dukkan": {...}}.
        401 (e-posta/şifre yanlış), 403 (onay bekliyor) ve 429 (çok
        deneme) `YetkiHatasi`/`SunucuHatasi` olarak gelir.
        Şifre düz http üzerinden yalnız yerel makineye (127.0.0.1 /
        localhost) gönderilir; başka http adresi reddedilir.
        """
        if guvensiz_http_mi(self.adres):
            raise BaglantiHatasi(
                "Güvenli olmayan adres: şifre yalnız https üzerinden "
                "gönderilebilir (yerel denemede 127.0.0.1/localhost hariç).")
        govde = json.dumps({"eposta": eposta, "sifre": sifre,
                            "cihaz": cihaz},
                           ensure_ascii=False).encode("utf-8")
        veri = self._json_iste(
            "POST", "/api/program/giris", govde,
            {"Content-Type": "application/json"}, anahtar_gerekli=False)
        anahtar = veri.get("anahtar") if isinstance(veri, dict) else None
        if not isinstance(anahtar, str) or not anahtar.strip():
            raise SunucuHatasi("Giriş yanıtında anahtar yok.")
        dukkan = veri.get("dukkan")
        return {"anahtar": anahtar.strip(),
                "dukkan": dukkan if isinstance(dukkan, dict) else {}}

    def cikis_yap(self):
        """Sunucudaki anahtarı siler. Anahtar zaten geçersizse True döner."""
        govde = b"{}"
        try:
            self._json_iste("POST", "/api/program/cikis", govde,
                            {"Content-Type": "application/json"})
        except YetkiHatasi as e:
            if e.kod == 401:
                return True
            raise
        return True

    # -- dükkan (çok dükkanlı site) --------------------------------------

    def dukkan_bilgisi(self):
        """Dükkanın bilgisini verir: {"ad": ..., "fiyatlar": ..., ...}.

        Sözleşme: bilgiler yanıttaki `dukkan` nesnesinin içindedir.
        Sunucu `/api/dukkan` uç vermiyorsa (eski sürüm) boş ad döner.
        """
        try:
            veri = self._json_iste("GET", "/api/dukkan")
        except SunucuHatasi as e:
            if e.kod == 404:
                return {"ad": ""}
            raise
        if not isinstance(veri, dict):
            return {"ad": ""}
        ic = veri.get("dukkan")
        kaynak = ic if isinstance(ic, dict) else {}
        ad = kaynak.get("ad")
        sonuc = {"ad": ad.strip() if isinstance(ad, str) else ""}
        for alan in ("kod", "sayfa", "acik", "duyuru", "fiyatlar",
                     "hizmetler", "fiyat_zamani", "is_alici",
                     "alici_cihaz"):
            if alan in kaynak:
                sonuc[alan] = kaynak[alan]
        return sonuc

    def fiyatlari_gonder(self, fiyatlar):
        """Fiyatları siteye bildirir (PUT /api/dukkan/fiyatlar).

        `fiyatlar` düz bir sözlüktür; gizli anahtar gönderilmez (anahtar
        yalnızca başlıkta gider).
        """
        govde = json.dumps(fiyatlar, ensure_ascii=False).encode("utf-8")
        return self._json_iste("PUT", "/api/dukkan/fiyatlar", govde,
                               {"Content-Type": "application/json"})

    def hizmetleri_gonder(self, hizmetler):
        """Hizmet, açık/kapalı ve duyuruyu siteye bildirir
        (PUT /api/dukkan/hizmetler)."""
        govde = json.dumps(hizmetler, ensure_ascii=False).encode("utf-8")
        return self._json_iste("PUT", "/api/dukkan/hizmetler", govde,
                               {"Content-Type": "application/json"})

    # -- işler -----------------------------------------------------------

    def isleri_listele(self, durum="bekliyor"):
        """Sunucudaki işleri verir; en eski önce."""
        yol = "/api/isler"
        if durum:
            yol += "?durum=" + urllib.parse.quote(durum)
        veri = self._json_iste("GET", yol)
        alici = veri.get("is_alici")
        self.alici = alici if isinstance(alici, bool) else None
        cihaz = veri.get("alici_cihaz")
        self.alici_cihaz = cihaz if isinstance(cihaz, str) and cihaz else None
        isler = veri.get("isler")
        return isler if isinstance(isler, list) else []

    def dosya_indir(self, kayit, hedef_klasor):
        """İşin dosyasını `hedef_klasor` altına indirir; yolu döndürür.

        Dosya belleğe alınmaz, parça parça diske yazılır; yarım kalan
        indirme `.indiriliyor` adıyla kalır, tamamlanınca asıl ada taşınır.
        """
        is_id = kayit["id"]
        ad = Path(kayit.get("dosya") or "dosya").name
        hedef_klasor = Path(hedef_klasor)
        hedef_klasor.mkdir(parents=True, exist_ok=True)
        hedef = hedef_klasor / (is_id[:12] + "_" + ad)
        gecici = hedef.with_suffix(hedef.suffix + ".indiriliyor")
        istek = self._istek_nesnesi("GET", f"/api/is/{is_id}/dosya")
        try:
            with urllib.request.urlopen(istek,
                                        timeout=self.zaman_asimi) as cevap:
                with open(gecici, "wb") as cikis:
                    shutil.copyfileobj(cevap, cikis, 65536)
        except urllib.error.HTTPError as e:
            raise self._http_hatasi(e)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            neden = getattr(e, "reason", e)
            raise BaglantiHatasi(
                f"Sunucuya ulaşılamadı ({self.adres}). {neden}")
        gecici.replace(hedef)
        return hedef

    def durum_guncelle(self, is_id, durum):
        """İşin durumunu sunucuda değiştirir ('bekliyor'/'basildi'/'iptal')."""
        govde = json.dumps({"durum": durum}).encode("utf-8")
        veri = self._json_iste("POST", f"/api/is/{is_id}/durum", govde,
                               {"Content-Type": "application/json"})
        return veri.get("is")

    def is_sil(self, is_id):
        """İşi ve dosyasını sunucudan siler."""
        self._istek("DELETE", f"/api/is/{is_id}")
