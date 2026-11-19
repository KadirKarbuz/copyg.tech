# -*- coding: utf-8 -*-
"""Ayarlar penceresi (sekmeli).

Doğrulama/kaydetme işini `ayar_yonetimi` yapar; bu dosya yalnız arayüzdür.
Gizli anahtar hiçbir zaman günlüğe ya da başka dosyaya yazılmaz.
"""

import socket
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import ayar_yonetimi
import sayac
import sunucu_istemci
import yazdir

TEMA_ETIKETLERI = {"Açık": "acik", "Koyu": "koyu"}
TEMA_TERS = {v: k for k, v in TEMA_ETIKETLERI.items()}


class AyarlarPenceresi(tk.Toplevel):
    """Sekmeler: Fiyatlar, Yazıcılar, Sunucu, Hizmetler, Görünüm, Araçlar."""

    def __init__(self, ana, uygulama):
        super().__init__(ana)
        self.uygulama = uygulama
        self.depo = uygulama.ayar_deposu
        self.ayarlar = dict(uygulama.ayarlar)
        self.fiyatlar = dict(uygulama.fiyatlar)
        self.title("Ayarlar")
        self.geometry("760x560")
        self.minsize(640, 460)
        self.transient(ana)

        self.defter = ttk.Notebook(self)
        self.defter.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        self._fiyatlar_sekmesi()
        self._yazicilar_sekmesi()
        self._sunucu_sekmesi()
        self._hizmetler_sekmesi()
        self._gorunum_sekmesi()
        self._araclar_sekmesi()

        alt = ttk.Frame(self, padding=(10, 4, 10, 10))
        alt.pack(fill="x")
        ttk.Button(alt, text="Kaydet", command=self.kaydet).pack(side="right")
        ttk.Button(alt, text="Vazgeç", command=self.destroy).pack(
            side="right", padx=6)
        self.kaydet_durumu = tk.StringVar(value="")
        ttk.Label(alt, textvariable=self.kaydet_durumu,
                  foreground="#b00").pack(side="left")

        self.grab_set()

    # -- yardımcı ---------------------------------------------------------

    def _sekme(self, baslik):
        cerceve = ttk.Frame(self.defter, padding=12)
        self.defter.add(cerceve, text=baslik)
        return cerceve

    def _onay_kutusu(self, ana, metin):
        degisken = tk.BooleanVar(value=bool(self.ayarlar["hizmetler"].get(
            ana, False)))
        ttk.Checkbutton(self.hizmet_cercevesi, text=metin,
                        variable=degisken).pack(anchor="w", pady=2)
        self.hizmet_degiskenleri[ana] = degisken

    # -- Fiyatlar ---------------------------------------------------------

    def _fiyatlar_sekmesi(self):
        cerceve = self._sekme("Fiyatlar")
        ttk.Label(
            cerceve,
            text=("Tek yüz fiyatı YÜZ başına, çift yüz fiyatı YAPRAK "
                  "(iki yüzü de basılmış kâğıt) başınadır.\n"
                  "Ondalık için virgül ya da nokta kullanabilirsiniz."),
            foreground="#444").grid(row=0, column=0, columnspan=3,
                                    sticky="w", pady=(0, 10))

        self.fiyat_degiskenleri = {}
        fiyat_girdileri = []
        alanlar = [
            ("tek_yuz", "Siyah-beyaz", "TL / yüz"),
            ("tek_yuz_renkli", "Renkli", "TL / yüz"),
            ("cift_yuz", "Siyah-beyaz", "TL / yaprak"),
            ("cift_yuz_renkli", "Renkli", "TL / yaprak"),
        ]
        satir = 1
        for anahtar, ad, birim in alanlar:
            ttk.Label(cerceve, text=f"{ad}:", width=14,
                      anchor="w").grid(row=satir, column=0, sticky="w",
                                       pady=4)
            degisken = tk.StringVar(value=sayac.sayi_metni(
                self.fiyatlar[anahtar]))
            girdi = ttk.Entry(cerceve, textvariable=degisken, width=14)
            girdi.grid(row=satir, column=1, sticky="w")
            fiyat_girdileri.append(girdi)
            ttk.Label(cerceve, text=birim).grid(row=satir, column=2,
                                                sticky="w", padx=8)
            degisken.trace_add("write", lambda *_: self._ornegi_guncelle())
            self.fiyat_degiskenleri[anahtar] = degisken
            satir += 1

        ttk.Label(cerceve, text="A3 çarpanı:", width=14,
                  anchor="w").grid(row=satir, column=0, sticky="w", pady=4)
        self.a3_degiskeni = tk.StringVar(value=sayac.sayi_metni(
            self.fiyatlar[sayac.A3_CARPANI_ANAHTARI]))
        girdi = ttk.Entry(cerceve, textvariable=self.a3_degiskeni, width=14)
        girdi.grid(row=satir, column=1, sticky="w")
        fiyat_girdileri.append(girdi)
        ttk.Label(cerceve, text="× A4 tutarı").grid(row=satir, column=2,
                                                   sticky="w", padx=8)
        self.a3_degiskeni.trace_add("write", lambda *_: self._ornegi_guncelle())
        satir += 1

        self.tamami_degiskeni = tk.BooleanVar(
            value=bool(self.fiyatlar[sayac.TAMAMI_RENKLI_ANAHTARI]))
        kutu = ttk.Checkbutton(
            cerceve,
            text=("Renkli seçilen dosyanın TAMAMI renkli fiyattan sayılsın "
                  "(varsayılan: yalnız gerçekten renkli sayfalar)"),
            variable=self.tamami_degiskeni)
        kutu.grid(row=satir, column=0, columnspan=3, sticky="w", pady=(12, 6))
        fiyat_girdileri.append(kutu)
        satir += 1

        # Fiyatların kaynağı dükkânın iş alan bilgisayarıdır; öteki
        # bilgisayarlar fiyatları siteden alır, burada değiştiremez.
        if getattr(self.uygulama, "is_alici", None) is False:
            for girdi in fiyat_girdileri:
                girdi.state(["disabled"])
            alici = (getattr(self.uygulama, "alici_cihaz", None)
                     or "başka bir bilgisayar")
            ttk.Label(
                cerceve,
                text=(f"Bu bilgisayar siteden iş almıyor; fiyatlar iş alan "
                      f"bilgisayardan ({alici}) gelir ve burada "
                      f"değiştirilemez. Değiştirmek için o bilgisayarı "
                      f"kullanın ya da dükkân panelinden bu bilgisayarı iş "
                      f"alan yapın."),
                foreground="#b00", wraplength=620).grid(
                    row=satir, column=0, columnspan=3, sticky="w",
                    pady=(0, 6))
            satir += 1

        self.ornek_degiskeni = tk.StringVar(value="")
        ttk.Label(cerceve, textvariable=self.ornek_degiskeni,
                  foreground="#00552a").grid(row=satir, column=0,
                                             columnspan=3, sticky="w",
                                             pady=(10, 0))
        self._ornegi_guncelle()

    def _gecerli_fiyatlar(self):
        """Alanlardan fiyat sözlüğü üretir; hatalı alan None döndürür."""
        try:
            fiyatlar = {anahtar: ayar_yonetimi.fiyat_coz(degisken.get())
                        for anahtar, degisken in
                        self.fiyat_degiskenleri.items()}
        except ValueError:
            return None
        try:
            a3 = ayar_yonetimi.sayi_coz(self.a3_degiskeni.get())
            if a3 <= 0:
                return None
        except ValueError:
            return None
        fiyatlar[sayac.A3_CARPANI_ANAHTARI] = a3
        fiyatlar[sayac.TAMAMI_RENKLI_ANAHTARI] = bool(
            self.tamami_degiskeni.get())
        return fiyatlar

    def _ornegi_guncelle(self):
        fiyatlar = self._gecerli_fiyatlar()
        if fiyatlar is None:
            self.ornek_degiskeni.set("Örnek: geçerli bir fiyat girin.")
            return
        a4 = ayar_yonetimi.ornek_fiyat(fiyatlar, "A4")
        a3 = ayar_yonetimi.ornek_fiyat(fiyatlar, "A3")
        self.ornek_degiskeni.set(
            f"Örnek: 25 sayfa çift yüz, yarısı renkli = "
            f"A4'te {sayac.para(a4)} TL, A3'te {sayac.para(a3)} TL")

    # -- Yazıcılar --------------------------------------------------------

    def _yazicilar_sekmesi(self):
        cerceve = self._sekme("Yazıcılar")
        ttk.Label(
            cerceve,
            text=("Yazıcılar Windows'taki adlarıyla seçilir; elle yazılmaz. "
                  "Liste boşsa 'Yenile'ye basın."),
            foreground="#444").grid(row=0, column=0, columnspan=2,
                                    sticky="w", pady=(0, 10))
        ttk.Label(cerceve, text="Renkli yazıcı:").grid(row=1, column=0,
                                                       sticky="w", pady=4)
        self.renkli_yazici_degiskeni = tk.StringVar(
            value=self.ayarlar.get("renkli_yazici", ""))
        self.renkli_yazici_kutusu = ttk.Combobox(
            cerceve, textvariable=self.renkli_yazici_degiskeni,
            width=42, state="readonly")
        self.renkli_yazici_kutusu.grid(row=1, column=1, sticky="w", padx=6)

        ttk.Label(cerceve, text="Siyah-beyaz yazıcı:").grid(
            row=2, column=0, sticky="w", pady=4)
        self.sb_yazici_degiskeni = tk.StringVar(
            value=self.ayarlar.get("siyah_beyaz_yazici", ""))
        self.sb_yazici_kutusu = ttk.Combobox(
            cerceve, textvariable=self.sb_yazici_degiskeni,
            width=42, state="readonly")
        self.sb_yazici_kutusu.grid(row=2, column=1, sticky="w", padx=6)

        self.yazici_liste_durumu = tk.StringVar(value="")
        ttk.Button(cerceve, text="Yenile",
                   command=self._yazicilari_yukle).grid(row=3, column=0,
                                                        sticky="w",
                                                        pady=(12, 0))
        ttk.Label(cerceve, textvariable=self.yazici_liste_durumu,
                  foreground="#555").grid(row=3, column=1, sticky="w",
                                          padx=6, pady=(12, 0))
        self._yazicilari_yukle()

    def _yazicilari_yukle(self):
        self.yazici_liste_durumu.set("Yazıcılar aranıyor...")
        threading.Thread(target=self._yazici_isi, daemon=True).start()

    def _yazici_isi(self):
        try:
            adlar = yazdir.yazicilari_listele()
        except Exception:
            adlar = []
        try:
            self.after(0, lambda: self._yazicilari_doldur(adlar))
        except tk.TclError:
            pass  # pencere kapanmış

    def _yazicilari_doldur(self, adlar):
        degerler = [""] + list(adlar)
        for kutu in (self.renkli_yazici_kutusu, self.sb_yazici_kutusu):
            kutu["values"] = degerler
        self.yazici_liste_durumu.set(
            f"{len(adlar)} yazıcı bulundu." if adlar else "Yazıcı bulunamadı.")

    # -- Sunucu -----------------------------------------------------------

    def _sunucu_sekmesi(self):
        cerceve = self._sekme("Sunucu")
        ttk.Label(
            cerceve,
            text=("Anahtar dükkana özeldir; bağlantı kurulunca dükkan adı "
                  "alt satırda görünür."),
            foreground="#444").grid(row=0, column=0, columnspan=2,
                                    sticky="w", pady=(0, 10))
        ttk.Label(cerceve, text="Adres:").grid(row=1, column=0, sticky="w",
                                               pady=4)
        self.adres_degiskeni = tk.StringVar(
            value=self.ayarlar.get("sunucu_adresi", ""))
        ttk.Entry(cerceve, textvariable=self.adres_degiskeni,
                  width=46).grid(row=1, column=1, sticky="w", padx=6)

        ttk.Label(cerceve, text="Dükkan anahtarı:").grid(row=2, column=0,
                                                         sticky="w", pady=4)
        self.anahtar_degiskeni = tk.StringVar(
            value=self.ayarlar.get("sunucu_anahtari", ""))
        self.anahtar_degiskeni.trace_add(
            "write", lambda *_: self._giris_durumunu_yenile())
        self.anahtar_girdisi = ttk.Entry(
            cerceve, textvariable=self.anahtar_degiskeni, width=46,
            show="•")
        self.anahtar_girdisi.grid(row=2, column=1, sticky="w", padx=6)
        self.anahtar_gorunsun = tk.BooleanVar(value=False)
        ttk.Checkbutton(cerceve, text="Göster",
                        variable=self.anahtar_gorunsun,
                        command=self._anahtar_gorunumu).grid(
                            row=2, column=2, sticky="w")

        ttk.Label(cerceve, text="Yoklama (saniye):").grid(
            row=3, column=0, sticky="w", pady=4)
        self.yoklama_degiskeni = tk.StringVar(
            value=str(self.ayarlar.get("sunucu_yoklama_saniye", 3)))
        ttk.Spinbox(cerceve, from_=1, to=60, width=6,
                    textvariable=self.yoklama_degiskeni).grid(
                        row=3, column=1, sticky="w", padx=6)

        ttk.Button(cerceve, text="Bağlantıyı dene",
                   command=self._baglantiyi_dene).grid(row=4, column=0,
                                                       sticky="w",
                                                       pady=(14, 0))
        self.baglanti_sonucu = tk.StringVar(value="")
        ttk.Label(cerceve, textvariable=self.baglanti_sonucu,
                  foreground="#00552a", wraplength=480).grid(
                      row=4, column=1, columnspan=2, sticky="w", padx=6,
                      pady=(14, 0))

        giris = ttk.LabelFrame(cerceve, text="Dükkan girişi", padding=8)
        giris.grid(row=5, column=0, columnspan=3, sticky="ew",
                   pady=(16, 0))
        giris.columnconfigure(1, weight=1)
        ttk.Label(
            giris,
            text=("Giriş yapınca anahtar bu bilgisayara yazılır; şifre "
                  "hiçbir yere kaydedilmez."),
            foreground="#555", wraplength=620).grid(
                row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(giris, text="E-posta:").grid(row=1, column=0, sticky="w",
                                               pady=3)
        self.eposta_degiskeni = tk.StringVar(value="")
        ttk.Entry(giris, textvariable=self.eposta_degiskeni,
                  width=36).grid(row=1, column=1, sticky="w", padx=6)

        ttk.Label(giris, text="Şifre:").grid(row=2, column=0, sticky="w",
                                             pady=3)
        self.sifre_degiskeni = tk.StringVar(value="")
        ttk.Entry(giris, textvariable=self.sifre_degiskeni, width=36,
                  show="•").grid(row=2, column=1, sticky="w", padx=6)

        dugmeler = ttk.Frame(giris)
        dugmeler.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self.giris_dugmesi = ttk.Button(dugmeler, text="Giriş yap",
                                        command=self._giris_yap)
        self.giris_dugmesi.pack(side="left")
        self.cikis_dugmesi = ttk.Button(dugmeler, text="Çıkış yap",
                                        command=self._cikis_yap)
        self.cikis_dugmesi.pack(side="left", padx=8)
        self.giris_sonucu = tk.StringVar(value="")
        ttk.Label(giris, textvariable=self.giris_sonucu,
                  foreground="#00552a", wraplength=620).grid(
                      row=4, column=0, columnspan=3, sticky="w",
                      pady=(8, 0))
        self._giris_durumunu_yenile()

    def _giris_durumunu_yenile(self):
        """Anahtar varsa 'çıkış', yoksa 'giriş' düğmesi etkin olur."""
        anahtar = (self.anahtar_degiskeni.get() or "").strip()
        self.giris_dugmesi.config(state="disabled" if anahtar else "normal")
        self.cikis_dugmesi.config(state="normal" if anahtar else "disabled")
        if anahtar:
            self.giris_sonucu.set("Giriş yapılmış (anahtar kayıtlı).")
        else:
            self.giris_sonucu.set("Henüz giriş yapılmadı.")

    def _giris_yap(self):
        adres = self.adres_degiskeni.get().strip()
        eposta = self.eposta_degiskeni.get().strip()
        sifre = self.sifre_degiskeni.get()
        if not adres:
            self.giris_sonucu.set("Önce sunucu adresini yazın.")
            return
        if not eposta or not sifre:
            self.giris_sonucu.set("E-posta ve şifre gerekli.")
            return
        self.giris_sonucu.set("Giriş yapılıyor...")
        self.giris_dugmesi.config(state="disabled")
        self.cikis_dugmesi.config(state="disabled")
        # Şifre yalnız bu iş parçacığına verilir; hiçbir yere yazılmaz.
        threading.Thread(target=self._giris_isi,
                         args=(adres, eposta, sifre), daemon=True).start()

    def _giris_isi(self, adres, eposta, sifre):
        try:
            istemci = sunucu_istemci.Istemci(adres, "")
            sonuc = istemci.giris_yap(eposta, sifre, socket.gethostname())
            try:
                self.after(0, lambda: self._giris_tamam(adres, sonuc))
            except tk.TclError:
                pass
        except sunucu_istemci.YetkiHatasi as e:
            if e.kod == 401:
                mesaj = "E-posta ya da şifre yanlış."
            else:
                durum = getattr(e, "durum", None)
                mesaj = {
                    "bekliyor": "Dükkanınız henüz onaylanmadı; onay bekliyor.",
                    "reddedildi": "Dükkan başvurusu reddedildi.",
                    "askida": "Dükkan hesabı askıya alınmış.",
                }.get(durum, f"Dükkan onaylı değil: {e.mesaj}")
            self._giris_sonucu(mesaj)
        except sunucu_istemci.SunucuHatasi as e:
            if e.kod == 429:
                mesaj = "Çok fazla giriş denemesi; biraz sonra tekrar deneyin."
            else:
                mesaj = f"Giriş yapılamadı: {e.mesaj}"
            self._giris_sonucu(mesaj)
        except sunucu_istemci.BaglantiHatasi as e:
            self._giris_sonucu(str(e))
        except Exception as e:
            self._giris_sonucu(f"Beklenmeyen sorun: {type(e).__name__}: {e}")

    def _giris_sonucu(self, mesaj):
        try:
            self.after(0, lambda: self._giris_sonucu_goster(mesaj))
        except tk.TclError:
            pass

    def _giris_sonucu_goster(self, mesaj):
        self.giris_sonucu.set(mesaj)
        self.giris_dugmesi.config(state="normal")
        self.cikis_dugmesi.config(state="normal")

    def _giris_tamam(self, adres, sonuc):
        anahtar = sonuc.get("anahtar") or ""
        dukkan = sonuc.get("dukkan") or {}
        self.sifre_degiskeni.set("")  # şifre bellekte/arayüzde kalmaz
        if not anahtar:
            self._giris_sonucu_goster("Giriş yanıtında anahtar yok.")
            return
        self.adres_degiskeni.set(adres)
        self.anahtar_degiskeni.set(anahtar)
        try:
            self.depo.ayarlari_kaydet({
                "sunucu_adresi": adres,
                "sunucu_anahtari": anahtar,
            })
        except (ayar_yonetimi.AyarHatasi, OSError) as e:
            self._giris_sonucu_goster(f"Anahtar kaydedilemedi: {e}")
            return
        self.uygulama.sunucu_girisi_tamam(adres, anahtar, dukkan)
        self._giris_durumunu_yenile()
        ad = dukkan.get("ad") or ""
        self._giris_sonucu_goster(
            f"Giriş yapıldı — dükkan: {ad}" if ad else
            "Giriş yapıldı; dükkan bilgisi alınamadı.")

    def _cikis_yap(self):
        adres = self.adres_degiskeni.get().strip()
        anahtar = self.anahtar_degiskeni.get().strip()
        if not anahtar:
            self._giris_durumunu_yenile()
            return
        self.giris_sonucu.set("Çıkış yapılıyor...")
        self.giris_dugmesi.config(state="disabled")
        self.cikis_dugmesi.config(state="disabled")
        threading.Thread(target=self._cikis_isi,
                         args=(adres, anahtar), daemon=True).start()

    def _cikis_isi(self, adres, anahtar):
        try:
            sunucu_istemci.Istemci(adres, anahtar).cikis_yap()
        except Exception:
            pass  # sunucuya ulaşılamasa da yerel çıkış yapılır
        try:
            self.after(0, self._cikis_tamam)
        except tk.TclError:
            pass

    def _cikis_tamam(self):
        self.anahtar_degiskeni.set("")
        self.sifre_degiskeni.set("")
        try:
            self.depo.ayarlari_kaydet({"sunucu_anahtari": ""})
        except (ayar_yonetimi.AyarHatasi, OSError) as e:
            self.giris_sonucu.set(f"Anahtar silinemedi: {e}")
            return
        self.uygulama.sunucu_cikisi_tamam()
        self._giris_durumunu_yenile()
        self.giris_sonucu.set("Çıkış yapıldı.")

    def _anahtar_gorunumu(self):
        self.anahtar_girdisi.config(show="" if self.anahtar_gorunsun.get()
                                    else "•")

    def _baglantiyi_dene(self):
        adres = self.adres_degiskeni.get().strip()
        anahtar = self.anahtar_degiskeni.get().strip()
        self.baglanti_sonucu.set("Bağlanılıyor...")
        threading.Thread(target=self._baglanti_isi,
                         args=(adres, anahtar), daemon=True).start()

    def _baglanti_isi(self, adres, anahtar):
        try:
            istemci = sunucu_istemci.Istemci(adres, anahtar)
            if not istemci.saglik():
                mesaj = "Sunucu yanıt verdi ama sağlık kontrolü başarısız."
            else:
                bilgi = istemci.dukkan_bilgisi()
                ad = bilgi.get("ad") or ""
                if ad:
                    mesaj = f"Bağlantı tamam — dükkan: {ad}"
                else:
                    mesaj = ("Bağlantı tamam; dükkan adı alınamadı "
                             "(sunucu bu ucu desteklemiyor olabilir).")
        except sunucu_istemci.SunucuHatasi as e:
            mesaj = f"Sunucu reddetti: {e.mesaj}"
        except sunucu_istemci.BaglantiHatasi as e:
            mesaj = str(e)
        except Exception as e:
            mesaj = f"Beklenmeyen sorun: {type(e).__name__}: {e}"
        try:
            self.after(0, lambda: self.baglanti_sonucu.set(mesaj))
        except tk.TclError:
            pass

    # -- Hizmetler --------------------------------------------------------

    def _hizmetler_sekmesi(self):
        cerceve = self._sekme("Hizmetler")
        ttk.Label(
            cerceve,
            text=("Bu bilgiler kaydedince siteye gönderilir; müşteri "
                  "sayfasında gösterilir."),
            foreground="#444").pack(anchor="w", pady=(0, 8))
        self.hizmet_cercevesi = ttk.LabelFrame(cerceve, text="Sunulan hizmetler",
                                               padding=8)
        self.hizmet_cercevesi.pack(fill="x")
        self.hizmet_degiskenleri = {}
        for anahtar, metin in (
                ("sb", "Siyah-beyaz baskı"),
                ("renkli", "Renkli baskı"),
                ("tek", "Tek yüz"),
                ("cift", "Çift yüz (duplex)"),
                ("A4", "A4 kâğıt"),
                ("A3", "A3 kâğıt"),
                ("foto", "Fotoğraf baskısı")):
            self._onay_kutusu(anahtar, metin)

        self.acik_degiskeni = tk.BooleanVar(
            value=bool(self.ayarlar.get("dukkan_acik", True)))
        ttk.Checkbutton(cerceve, text="Dükkan açık",
                        variable=self.acik_degiskeni).pack(anchor="w",
                                                           pady=(12, 2))

        ttk.Label(cerceve, text="Kısa duyuru:").pack(anchor="w", pady=(8, 2))
        self.duyuru_degiskeni = tk.StringVar(
            value=self.ayarlar.get("duyuru", ""))
        ttk.Entry(cerceve, textvariable=self.duyuru_degiskeni,
                  width=64).pack(anchor="w")
        ttk.Label(cerceve, text="(En fazla 200 karakter.)",
                  foreground="#666").pack(anchor="w")

    # -- Görünüm ----------------------------------------------------------

    def _gorunum_sekmesi(self):
        cerceve = self._sekme("Görünüm")
        ust = ttk.Frame(cerceve)
        ust.pack(fill="x")
        ttk.Label(ust, text="Yazı boyutu:").pack(side="left")
        self.yazi_boyutu_degiskeni = tk.StringVar(
            value=str(self.ayarlar.get("yazi_boyutu", 10)))
        ttk.Spinbox(ust, from_=8, to=24, width=5,
                    textvariable=self.yazi_boyutu_degiskeni).pack(
                        side="left", padx=(4, 20))
        ttk.Label(ust, text="Tema:").pack(side="left")
        self.tema_degiskeni = tk.StringVar(
            value=TEMA_TERS.get(self.ayarlar.get("tema", "acik"), "Açık"))
        ttk.Combobox(ust, textvariable=self.tema_degiskeni, width=8,
                     values=list(TEMA_ETIKETLERI),
                     state="readonly").pack(side="left", padx=4)

        cerceve_kolon = ttk.LabelFrame(cerceve, text="Tabloda görünecek sütunlar",
                                       padding=8)
        cerceve_kolon.pack(fill="x", pady=(12, 6))
        self.sutun_degiskenleri = {}
        gorunen = set(self.ayarlar.get("gorunen_sutunlar", sayac.SUTUNLAR))
        for i, ad in enumerate(sayac.SUTUNLAR):
            degisken = tk.BooleanVar(value=ad in gorunen)
            ttk.Checkbutton(cerceve_kolon, text=ad, variable=degisken).grid(
                row=i // 4, column=i % 4, sticky="w", padx=4, pady=1)
            self.sutun_degiskenleri[ad] = degisken

        gelismis = ttk.LabelFrame(cerceve,
                                  text="Gelişmiş", padding=8)
        gelismis.pack(fill="x", pady=(6, 0))
        ttk.Label(gelismis, text="Renk eşiği:").pack(side="left")
        self.renk_esigi_degiskeni = tk.StringVar(
            value=str(self.ayarlar.get("renk_esigi", sayac.RENK_ESIGI)))
        ttk.Spinbox(gelismis, from_=1, to=100, width=5,
                    textvariable=self.renk_esigi_degiskeni).pack(
                        side="left", padx=4)
        ttk.Label(gelismis,
                  text=("1-100. Küçük değer soluk renkleri de renkli sayar; "
                        "yeni sayılan dosyalarda etkilidir."),
                  foreground="#666").pack(side="left", padx=8)

    # -- Araçlar ----------------------------------------------------------

    def _araclar_sekmesi(self):
        cerceve = self._sekme("Araçlar")
        ttk.Label(
            cerceve,
            text=("Baskı için SumatraPDF, Word/PowerPoint çevirisi için "
                  "Office ya da LibreOffice gerekir. Bulunamayan aracın "
                  "yolunu elle seçebilirsiniz."),
            foreground="#444", wraplength=680).grid(
                row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        self.sumatra_degiskeni = tk.StringVar(
            value=self.ayarlar.get("sumatra_yolu", ""))
        self.libre_degiskeni = tk.StringVar(
            value=self.ayarlar.get("libreoffice_yolu", ""))

        sumatra_bulunan = yazdir.sumatra_bul(self.sumatra_degiskeni.get())
        libre_bulunan = sayac.libreoffice_bul(self.libre_degiskeni.get())

        ttk.Label(cerceve, text="SumatraPDF:").grid(row=1, column=0,
                                                    sticky="w", pady=6)
        self.sumatra_durum = tk.StringVar(value=sumatra_bulunan or
                                          "bulunamadı")
        ttk.Label(cerceve, textvariable=self.sumatra_durum,
                  foreground="#555", wraplength=420).grid(
                      row=1, column=1, sticky="w", padx=6)
        ttk.Button(cerceve, text="Gözat...",
                   command=lambda: self._arac_sec(
                       "sumatra", "SumatraPDF.exe",
                       self.sumatra_degiskeni,
                       self.sumatra_durum)).grid(row=1, column=2)

        ttk.Label(cerceve, text="LibreOffice:").grid(row=2, column=0,
                                                     sticky="w", pady=6)
        self.libre_durum = tk.StringVar(value=libre_bulunan or "bulunamadı")
        ttk.Label(cerceve, textvariable=self.libre_durum,
                  foreground="#555", wraplength=420).grid(
                      row=2, column=1, sticky="w", padx=6)
        ttk.Button(cerceve, text="Gözat...",
                   command=lambda: self._arac_sec(
                       "libreoffice", "soffice.exe",
                       self.libre_degiskeni,
                       self.libre_durum)).grid(row=2, column=2)

        ttk.Label(cerceve, text="Microsoft Office:").grid(
            row=3, column=0, sticky="w", pady=6)
        ttk.Label(
            cerceve,
            text=("bulundu (COM ile çevirir)" if yazdir._ofis_kullanilabilir()
                  else "bulunamadı (pywin32 kurulu değil)"),
            foreground="#555").grid(row=3, column=1, sticky="w", padx=6)

    def _arac_sec(self, tur, dosya_adi, degisken, durum_degiskeni):
        secilen = filedialog.askopenfilename(
            title="Araç seç", filetypes=[
                ("Program", dosya_adi), ("Tüm dosyalar", "*.*")])
        if not secilen:
            return
        degisken.set(secilen)
        durum_degiskeni.set(secilen)

    # -- kaydetme ---------------------------------------------------------

    def _ayarlari_topla(self):
        fiyatlar = self._gecerli_fiyatlar()
        if fiyatlar is None:
            raise ayar_yonetimi.AyarHatasi(
                "fiyatlar", "Fiyat alanlarından biri boş ya da geçersiz.")
        try:
            yoklama = int(self.yoklama_degiskeni.get())
        except (TypeError, ValueError):
            raise ayar_yonetimi.AyarHatasi(
                "sunucu_yoklama_saniye", "Yoklama süresi tam sayı olmalı.")
        try:
            yazi_boyutu = int(self.yazi_boyutu_degiskeni.get())
        except (TypeError, ValueError):
            raise ayar_yonetimi.AyarHatasi(
                "yazi_boyutu", "Yazı boyutu tam sayı olmalı.")
        try:
            renk_esigi = int(self.renk_esigi_degiskeni.get())
        except (TypeError, ValueError):
            raise ayar_yonetimi.AyarHatasi(
                "renk_esigi", "Renk eşiği tam sayı olmalı.")

        return fiyatlar, {
            "renkli_yazici": self.renkli_yazici_degiskeni.get().strip(),
            "siyah_beyaz_yazici": self.sb_yazici_degiskeni.get().strip(),
            "sunucu_adresi": self.adres_degiskeni.get().strip(),
            "sunucu_anahtari": self.anahtar_degiskeni.get().strip(),
            "sunucu_yoklama_saniye": yoklama,
            "tema": TEMA_ETIKETLERI.get(self.tema_degiskeni.get(), "acik"),
            "yazi_boyutu": yazi_boyutu,
            "gorunen_sutunlar": [
                ad for ad, degisken in self.sutun_degiskenleri.items()
                if degisken.get()],
            "renk_esigi": renk_esigi,
            "hizmetler": {ad: bool(degisken.get())
                          for ad, degisken in
                          self.hizmet_degiskenleri.items()},
            "dukkan_acik": bool(self.acik_degiskeni.get()),
            "duyuru": self.duyuru_degiskeni.get().strip(),
            "sumatra_yolu": self.sumatra_degiskeni.get().strip(),
            "libreoffice_yolu": self.libre_degiskeni.get().strip(),
        }

    def kaydet(self):
        try:
            fiyatlar, ayarlar = self._ayarlari_topla()
            # Hizmetler yalnız gerçekten değiştiyse siteye gönderilir;
            # site paneliyle çakışmayı önler.
            hizmet_degisti = (
                ayar_yonetimi.hizmet_gonderisi(self.ayarlar)
                != ayar_yonetimi.hizmet_gonderisi(ayarlar))
            fiyatlar = self.depo.fiyatlari_kaydet(fiyatlar)
            ayarlar = self.depo.ayarlari_kaydet(ayarlar)
        except ayar_yonetimi.AyarHatasi as e:
            self.kaydet_durumu.set(f"Kaydedilmedi: {e}")
            return
        except OSError as e:
            self.kaydet_durumu.set(f"Kaydedilemedi: {e}")
            return
        self.destroy()
        self.uygulama.ayarlari_uygula(
            ayarlar, fiyatlar, siteye_gonder=True,
            hizmetleri_gonder=hizmet_degisti)
