# -*- coding: utf-8 -*-
r"""
FOTOKOPİ SAYAC — PENCERE SÜRÜMÜ (Aşama 2)
==========================================
Kullanım:
    python sayac_gui.py

Pencerede yapılacaklar:
  1. Dosyaları veya klasörleri üstteki alana sürükleyip bırakın
     (ya da "Klasör Seç" / "Dosya Ekle" düğmelerini kullanın)
  2. Dosyalar arka planda sayılır: satırda önce "sayılıyor..." görünür,
     bitince sayfa sayısı gelir; pencere hiçbir zaman donmaz
  3. Tabloda dosya(lar)ı seçip alttaki "Kopya" ve "Baskı" değerlerini
     değiştirin, "Uygula"ya basın (birden çok dosya seçebilirsiniz)
  4. Toplamlar pencerenin altında anlık güncellenir
  5. "Seçileni Sil" / "Listeyi Temizle" ile listeyi yönetin
  6. "CSV Kaydet" ile sonucu Excel'de açılabilen dosyaya kaydedin

Sayma ve fiyat hesabı, komut satırı sürümüyle (sayac.py) aynı
fonksiyonları kullanır; kurallar birebir aynıdır.
"""

import csv
import os
import queue
import sys
import tempfile
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

# Aynı klasördeki sayac.py'den sayma/hesap fonksiyonlarını alıyoruz
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sayac
import yazdir
import qr_kod
import yerel_kayit
import sunucu_istemci
import sunucu_senkron
import ayar_yonetimi
from ayarlar_penceresi import AyarlarPenceresi

# Sürükle-bırak paketi. Kurulu değilse program yine açılır, sadece
# sürükle-bırak kapalı olur (düğmeler her zaman çalışır).
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    SURUKLE_BIRAK_VAR = True
except ImportError:
    TkinterDnD = None
    DND_FILES = None
    SURUKLE_BIRAK_VAR = False

# Bırakma alanının renkleri: normal ve üzerine dosya gelince
ALAN_RENGI = "#eef2fb"
ALAN_RENGI_GELINCE = "#c6d5f5"

# Tablo sütunlarının genişlikleri (piksel) — sayac.SUTUNLAR sırasıyla aynı
SUTUN_GENISLIKLERI = [45, 70, 220, 75, 55, 55, 95, 65, 55, 50, 50, 65, 80,
                      105, 200]


# ---------------------------------------------------------------------------
# YARDIMCI FONKSİYONLAR (kodla test edilebilsin diye sınıf dışındalar)
# ---------------------------------------------------------------------------

def yol_anahtari(yol):
    """Aynı dosyanın ikinci kez eklenmesini önleyen anahtar.

    Windows dosya adlarında büyük/küçük harfi önemsemediği için
    normcase ile harfler eşitlenir; resolve ile tam yol bulunur.
    """
    return os.path.normcase(str(Path(yol).resolve()))


def tum_dosyalar(kok):
    """Bir klasördeki (ve alt klasörlerindeki) TÜM dosyaları listeler.

    Desteklenmeyen türler de listeye girer; onlar tabloda
    'desteklenmiyor' notuyla görünür ve toplamlara katılmaz.
    """
    bulunan = []
    for klasor, _alt_klasorler, isimler in os.walk(kok):
        for isim in isimler:
            bulunan.append(Path(klasor) / isim)
    bulunan.sort(key=lambda p: str(p).lower())
    return bulunan


def yollar_topla(yollar):
    """Sürükle-bırak veya düğmelerle gelen yolları dosya listesine çevirir.

    Klasörler alt klasörleriyle taranır. Dönen liste:
    (tam_yol, tabloda_görünecek_ad) ikilileri. Alt klasördeki dosyalar
    hangi klasörden geldiğiyle görünür (örn. "alt_klasor\rapor.pdf").
    """
    cikan = []
    for yol in yollar:
        p = Path(yol)
        if p.is_dir():
            for dosya in tum_dosyalar(p):
                cikan.append((dosya, dosya.relative_to(p)))
        elif p.is_file():
            cikan.append((p, p.name))
    cikan.sort(key=lambda ikili: str(ikili[0]).lower())
    return cikan


def yeni_satir(yol, gosterim_adi=None):
    """Tabloda bir dosyaya karşılık gelen bilgi paketini oluşturur."""
    uzanti = yol.suffix.lower()
    destekli = uzanti in sayac.UZANTILAR
    return {
        "tam_yol": yol,                       # sayarken kullanılacak tam yol
        "sira": "",                           # sunucudan gelen işin kuyruk no
        "durum": "",                          # sunucudan gelen işin durumu
        "dosya": str(gosterim_adi or yol.name),
        "tur": sayac.UZANTILAR.get(uzanti, "-"),
        "sayfa": None, "renkli": 0, "kopya": 1, "baski": "Tek Yüz",
        "renk_modu": "", "kagit": "", "kagit_tahmini": False,
        "yuz": 0, "renkli_yuz": 0, "yaprak": 0, "fiyat": 0.0,
        "yontem": "", "not": "" if destekli else "desteklenmiyor",
        "uyari": "", "renk_uyarisi": "", "basildi": False,
        # Office dosyaları bir kez PDF'e çevrilir; sayım, renk, kâğıt ve
        # baskı hep aynı PDF'ten yapılır. Çevirici yoksa basilamaz dolar.
        "pdf_yolu": None, "basilamaz": "",
        # Sunucudan indirilen işlerde sunucu kimliği (baskı kaydına yazılır)
        "sunucu_id": "",
        # Sitenin tahmini_fiyat'ı; programın hesabından farklıysa Not'a yazılır
        "site_fiyati": None,
    }


def satir_etiketleri(satir):
    """Satırın tablo rengini belirleyen etiketler.

    'basildi' (yeşil) "Uygula" ve "Fiyatları Yenile"den sonra da korunur;
    hata/uyarı varsa onlar daha yüksek önceliklidir.
    """
    etiketler = []
    if satir.get("basildi"):
        etiketler.append("basildi")
    if satir["not"].startswith("HATA"):
        etiketler.append("hata")
    elif satir["not"].startswith("TAHMİNİ"):
        etiketler.append("tahmini")
    elif satir.get("uyari") or satir.get("renk_uyarisi"):
        etiketler.append("uyari")
    return etiketler


def kapanis_uyarisi(yazdirma_suruyor):
    """Pencere kapanırken sorulacak soru; gerek yoksa boş metin."""
    if not yazdirma_suruyor:
        return ""
    return ("Yazdırma henüz bitmedi. Şimdi kapatırsanız gönderilmemiş "
            "dosyalar basılmaz.\n\nYine de kapatılsın mı?")


def satir_degerleri(satir):
    """Satırı tabloda/CSV'de gösterilecek metinlere çevirir (durumuna göre).

    Sayma bitmeden 'sayılıyor...', desteklenmeyen türde 'desteklenmiyor'
    görünür; sayma bitince normal değerler yazılır.
    """
    if satir["not"] == "desteklenmiyor":
        # 15 sütun: Sıra, Durum, Dosya, Tür, Sayfa, Renkli, Baskı Rengi,
        # Baskı, Kâğıt, Kopya, Yüz, Yaprak, Fiyat, Yöntem, Not —
        # eksik değer kaydırır.
        return [str(satir.get("sira") or "-"), satir.get("durum") or "-",
                satir["dosya"], "-", "-", "-", "-", "-", "-",
                str(satir["kopya"]), "-", "-", "0,00", "-",
                "desteklenmiyor"]
    if satir["sayfa"] is None and not satir["not"]:
        return [str(satir.get("sira") or "-"), satir.get("durum") or "-",
                satir["dosya"], satir["tur"], "sayılıyor...", "-", "-",
                "-", "-", str(satir["kopya"]), "-", "-", "-", "-", ""]
    return sayac.satir_listeye_cevir(satir)


def silme_uyarisi(satirlar):
    """Silinecek satırlarda siteden gelmiş, basılmamış iş varsa uyarı metni.

    Bu işlerin sunucudaki kopyası indirilir indirilmez silindiği için
    tablodan silinen dosya geri gelmez; dosya birkaç gün `silinenler`
    klasöründe saklanır. "Sunucudan alınamadı" yer tutucuları (dosyası
    olmayan, sunucuda bekleyen işler) ve basılmış işler sayılmaz.
    Uyarı gerekmiyorsa "" döner.
    """
    risk = [s for s in satirlar
            if s.get("sunucu_id") and not s.get("basildi")
            and s.get("durum") != "Sunucudan alınamadı"]
    if not risk:
        return ""
    siralar = ", ".join(str(s.get("sira") or "-") for s in risk[:10])
    if len(risk) > 10:
        siralar += "…"
    return (f"{len(risk)} iş siteden geldi ve henüz basılmadı (sıra "
            f"{siralar}). Bu dosyaların sunucudaki kopyası artık yok.\n\n"
            f"Silerseniz dosyalar {yerel_kayit.SILINENLER_GUN} gün "
            f"'silinenler' klasöründe durur (\"Silinenler\" düğmesi), sonra "
            f"tamamen silinir.")


def qr_engeli(dukkan_sayfasi, giris_var):
    """QR basılamıyorsa nedenini söyleyen metin; basılabiliyorsa "".

    QR yalnız dükkânın kendi sayfasına (siteden gelen `/d/<kod>` adresi)
    gider; ana adres başka (varsayılan) dükkânın sayfası olabilir.
    """
    if dukkan_sayfasi:
        return ""
    if not giris_var:
        return ("QR kod dükkânınızın kendi sayfasına gider. Önce Ayarlar → "
                "Sunucu bölümünden dükkân girişi yapın.")
    return ("Dükkânınızın sayfa adresi siteden henüz alınamadı. İnternet "
            "bağlantısını kontrol edip biraz sonra yeniden deneyin. QR'ı "
            "sitedeki dükkân panelinden de basabilirsiniz.")


# ---------------------------------------------------------------------------
# ANA PENCERE
# ---------------------------------------------------------------------------

class Uygulama:
    """Sürükle-bırak/düğmelerle dosya ekleme, arka planda sayma,
    tablo, düzenleme ve toplamlar."""

    def __init__(self, kok):
        self.kok = kok
        kok.title("Fotokopi Sayaç")
        kok.geometry("1150x650")
        kok.minsize(900, 450)

        self.ayar_deposu = ayar_yonetimi.AyarlarDeposu()
        self._fiyatlari_oku()
        # ayarlar.json: yazıcı adları ve sunucu bilgisi (yoksa oluşturulur)
        self.ayar_uyarilari = []
        self.ayarlar = self.ayar_deposu.ayarlari_oku(self.ayar_uyarilari)
        # Renk eşiği sabittir (site ile aynı); ayarlar.json'daki
        # "renk_esigi" artık uygulanmaz.
        self.satirlar = []            # tablodaki satır bilgileri (sözlükler)
        self.iid_mapla = {}           # tablo satır kimliği -> satır sözlüğü
        self.ekli_yollar = set()      # eklenmiş dosyaların anahtarları
        self.bekleyen = 0             # sayılması beklenen dosya sayısı

        # pypdfium2 kuruluysa PDF'lerde renk kontrolü yapılabilir
        try:
            import pypdfium2  # noqa: F401 (kurulu mu diye bakıyoruz)
            self.renk_kontrolu_var = True
        except ImportError:
            self.renk_kontrolu_var = False

        # Yazdırma hazırlığı: geçici PDF klasörü ve Office çevirici.
        # Dosya eklenirken burada çeviri yapılır (sayma ile baskı aynı PDF).
        self.gecici_klasor = tempfile.TemporaryDirectory(prefix="sayac_baski_")
        self.soffice_yolu = sayac.libreoffice_bul(
            self.ayarlar.get("libreoffice_yolu"))
        self.ofis_cevirici = yazdir.ofis_cevirici_adi(self.soffice_yolu)
        self._ceviri_klasoru = Path(self.gecici_klasor.name) / "ceviri"
        self._ceviri_klasoru.mkdir(parents=True, exist_ok=True)

        # Sayma işi için kuyruk ve sürekli çalışan arka plan sayıcı
        self.is_kuyrugu = queue.Queue()     # sayıcıya verilecek satırlar
        self.sonuc_kuyrugu = queue.Queue()  # sayıcıdan gelen sonuçlar
        self.sayici_isi = threading.Thread(target=self._sayici_isi, daemon=True)
        self.sayici_isi.start()

        # Sunucudan gelen işler: yerel kopya + kimlik tekrarını önleyen küme
        self.yerel = yerel_kayit.YerelKayit()
        self.sunucu_idler = set()
        # İndirilemeyen işlerin tabloya konan yer tutucu satırları
        self.alinamayan_satirlar = {}   # sunucu kimliği -> satır sözlüğü
        self.istemci = None
        self.senkron = None
        self._senkron_dur = threading.Event()
        self._sunucu_durumu = None      # aynı çevrimdışı mesajı tekrarlamama
        self.dukkan_adi = None          # /api/dukkan yanıtından gelen ad
        # Dükkânın müşteri sayfası (QR buraya gider); siteden alınır
        self.dukkan_sayfasi = None
        self._dukkan_bilgisi_tamam = False
        self._dukkan_kilidi = threading.Lock()
        # Bu bilgisayar dükkânın "iş alan" bilgisayarı mı (sunucu söyler;
        # bilinmiyorsa None). Siteden gelen işi ve fiyatları yalnız o yönetir.
        self.is_alici = None
        self.alici_cihaz = None

        self._arayuz_kur()
        self._gorunumu_uygula()

        self._yazdirma_suruyor = False
        self.kok.after(300, self.yazicilari_yenile)

        # Ayar/fiyat dosyasıyla ilgili sorun varsa pencere açıldıktan sonra
        # göster (program yine çalışır, sorun sessiz kalmaz).
        if self.fiyat_uyarilari or self.ayar_uyarilari:
            self.kok.after(450, self._baslangic_uyarilarini_goster)
        # Sonuç kuyruğunu düzenli kontrol ederiz (satırlar geldikçe işlenir)
        self.kok.after(100, self._kuyruk_isle)
        # Pencere kapanırken arka plandaki sayıcıya da dur denir
        self.kok.protocol("WM_DELETE_WINDOW", self.pencereyi_kapat)
        # Tk geri çağırma hataları da hata.log'a (yoksa sessizce kaybolur)
        self.kok.report_callback_exception = self._tk_hatasi

        # Yerelde bekleyen işleri (program kapalıyken indirilmiş) tabloya koy
        self._bekleyen_yerel_isleri_yukle()
        # Sunucu yoklaması arka planda; ayar eksikse hiç başlamaz
        self.kok.after(600, self._sunucu_kur)

    # ------------------------------------------------------------------
    # ARAYÜZ (pencerenin bölümleri)
    # ------------------------------------------------------------------

    def _arayuz_kur(self):
        # --- En üst: sürükle-bırak alanı ---
        yazi = ("⬇  Dosyaları veya klasörleri buraya sürükleyin"
                if SURUKLE_BIRAK_VAR else
                "Sürükle-bırak kapalı — 'Klasör Seç' / 'Dosya Ekle' kullanın")
        self.birakma_alani = tk.Label(
            self.kok, text=yazi, font=("", 12, "bold"),
            background=ALAN_RENGI, relief="groove", borderwidth=3,
            padx=10, pady=18)
        self.birakma_alani.pack(fill="x", padx=8, pady=(8, 4))

        # --- Düğme şeridi ---
        dugmeler = ttk.Frame(self.kok, padding=(8, 4))
        dugmeler.pack(fill="x")
        ttk.Button(dugmeler, text="Klasör Seç",
                   command=self.klasor_sec).pack(side="left")
        ttk.Button(dugmeler, text="Dosya Ekle",
                   command=self.dosya_sec).pack(side="left", padx=6)
        ttk.Button(dugmeler, text="Seçileni Sil",
                   command=self.secileni_sil).pack(side="left")
        ttk.Button(dugmeler, text="Listeyi Temizle",
                   command=self.listeyi_temizle).pack(side="left", padx=6)
        ttk.Button(dugmeler, text="Ayarlar",
                   command=self.ayarlari_ac).pack(side="right")

        # --- Orta: dosya tablosu (kaydırma çubuklarıyla) ---
        orta = ttk.Frame(self.kok)
        orta.pack(fill="both", expand=True, padx=8, pady=4)

        self.tablo = ttk.Treeview(orta, columns=sayac.SUTUNLAR,
                                  show="headings", selectmode="extended")
        for i, ad in enumerate(sayac.SUTUNLAR):
            self.tablo.heading(ad, text=ad)
            self.tablo.column(ad, width=SUTUN_GENISLIKLERI[i],
                              anchor="w" if i == 0 else "center")
        y_cubuk = ttk.Scrollbar(orta, orient="vertical", command=self.tablo.yview)
        x_cubuk = ttk.Scrollbar(orta, orient="horizontal", command=self.tablo.xview)
        self.tablo.configure(yscrollcommand=y_cubuk.set, xscrollcommand=x_cubuk.set)
        self.tablo.grid(row=0, column=0, sticky="nsew")
        y_cubuk.grid(row=0, column=1, sticky="ns")
        x_cubuk.grid(row=1, column=0, sticky="ew")
        orta.rowconfigure(0, weight=1)
        orta.columnconfigure(0, weight=1)

        # Satır renkleri: hata kırmızımsı, tahmini turuncumsu,
        # desteklenmeyen tür gri
        self.tablo.tag_configure("hata", background="#fdd")
        self.tablo.tag_configure("tahmini", background="#fed")
        self.tablo.tag_configure("uyari", background="#fff7d6")
        self.tablo.tag_configure("desteklenmiyor", background="#eee",
                                 foreground="#888")
        self.tablo.tag_configure("basildi", background="#e3f4e3")

        # Sürükle-bırak bağlantıları: hem alana hem tabloya bırakılabilir
        if SURUKLE_BIRAK_VAR:
            for parca in (self.birakma_alani, self.tablo):
                parca.drop_target_register(DND_FILES)
                parca.dnd_bind("<<Drop>>", self.birakildi)
                parca.dnd_bind("<<DragEnter>>", self.surukleme_girdi)
                parca.dnd_bind("<<DragLeave>>", self.surukleme_cikti)

        # Bir satır seçilince değerlerini alttaki düzene yükleyelim
        self.tablo.bind("<<TreeviewSelect>>",
                        lambda e: self._secilen_duzene_yukle())

        # --- Düzenleme şeridi: seçili dosya(lar)ın kopya ve baskı türü ---
        duzen = ttk.LabelFrame(self.kok, text="Seçili dosya(lar)ın ayarları",
                               padding=8)
        duzen.pack(fill="x", padx=8, pady=4)

        ttk.Label(duzen, text="Kopya:").grid(row=0, column=0, sticky="w")
        self.kopya_degiskeni = tk.IntVar(value=1)
        ttk.Spinbox(duzen, from_=1, to=9999, width=6,
                    textvariable=self.kopya_degiskeni).grid(
                        row=0, column=1, padx=(4, 20), sticky="w")

        ttk.Label(duzen, text="Baskı:").grid(row=0, column=2, sticky="w")
        self.baski_degiskeni = tk.StringVar(value="Tek Yüz")
        ttk.Combobox(duzen, textvariable=self.baski_degiskeni, width=10,
                     values=["Tek Yüz", "Çift Yüz"],
                     state="readonly").grid(row=0, column=3,
                                            padx=(4, 20), sticky="w")

        ttk.Label(duzen, text="Renk:").grid(row=0, column=4, sticky="w")
        self.renk_degiskeni = tk.StringVar(value="Otomatik")
        ttk.Combobox(duzen, textvariable=self.renk_degiskeni, width=12,
                     values=["Otomatik", "Renkli", "Siyah-Beyaz"],
                     state="readonly").grid(row=0, column=5,
                                            padx=(4, 20), sticky="w")

        ttk.Label(duzen, text="Kâğıt:").grid(row=0, column=6, sticky="w")
        self.kagit_degiskeni = tk.StringVar(value="Otomatik")
        ttk.Combobox(duzen, textvariable=self.kagit_degiskeni, width=8,
                     values=["Otomatik", "A4", "A3"],
                     state="readonly").grid(row=0, column=7,
                                            padx=(4, 20), sticky="w")

        ttk.Button(duzen, text="Uygula", command=self.ayar_uygula).grid(
            row=0, column=8, sticky="w")

        # --- Yazdırma şeridi: yazıcı seçimi ve "Yazdır" ---
        yazdirma = ttk.LabelFrame(self.kok, text="Yazdırma", padding=8)
        yazdirma.pack(fill="x", padx=8, pady=4)

        ttk.Label(yazdirma, text="Yazıcı:").grid(row=0, column=0, sticky="w")
        self.yazici_degiskeni = tk.StringVar(value="")
        self.yazici_kutusu = ttk.Combobox(
            yazdirma, textvariable=self.yazici_degiskeni, width=32,
            state="readonly")
        self.yazici_kutusu.grid(row=0, column=1, padx=6, sticky="w")
        ttk.Button(yazdirma, text="Yazıcıları Yenile",
                   command=self.yazicilari_yenile).grid(row=0, column=2,
                                                        padx=(0, 12))
        self.yazdir_dugmesi = ttk.Button(yazdirma, text="Yazdır",
                                         command=self.yazdir)
        self.yazdir_dugmesi.grid(row=0, column=3)

        self.yazdirma_durumu = tk.StringVar(value="")
        ttk.Label(yazdirma, textvariable=self.yazdirma_durumu,
                  foreground="#555").grid(row=0, column=4, padx=10, sticky="w")

        # --- Alt: toplamlar, uyarılar, CSV ve durum çubuğu ---
        alt = ttk.Frame(self.kok, padding=8)
        alt.pack(fill="x")

        self.toplam_degiskeni = tk.StringVar(value="Toplam: —")
        ttk.Label(alt, textvariable=self.toplam_degiskeni,
                  font=("", 11, "bold")).pack(anchor="w")

        # Kasiyer özeti: her seçenek ayrı satırda (tek yüzde yüz, çiftte yaprak)
        self.baski_ozeti_degiskeni = tk.StringVar(value="")
        ttk.Label(alt, textvariable=self.baski_ozeti_degiskeni,
                  foreground="#333").pack(anchor="w")

        # Kasiyer için seçili işlerin toplamı (kasaya giden tutar)
        self.secili_degiskeni = tk.StringVar(value="Seçili: —")
        ttk.Label(alt, textvariable=self.secili_degiskeni).pack(anchor="w")

        self.uyari_degiskeni = tk.StringVar(value="")
        ttk.Label(alt, textvariable=self.uyari_degiskeni,
                  foreground="#b00").pack(anchor="w")

        ttk.Button(alt, text="CSV Kaydet", command=self.csv_kaydet).pack(
            side="left", pady=6)
        ttk.Button(alt, text="QR Kod Çıktısı",
                   command=self.qr_cikti).pack(side="left", padx=6, pady=6)
        ttk.Button(alt, text="Fiyatları Yenile",
                   command=self.fiyatlari_yenile).pack(side="left", pady=6)
        ttk.Button(alt, text="Silinenler",
                   command=self.silinenleri_ac).pack(side="left", padx=6,
                                                      pady=6)
        self.durum_degiskeni = tk.StringVar(value="Hazır")
        ttk.Label(alt, textvariable=self.durum_degiskeni).pack(side="right", pady=6)

        # Sunucu bağlantısının durumu (ayrı satır: sayma mesajlarıyla karışmaz)
        self.sunucu_durum_degiskeni = tk.StringVar(value="")
        ttk.Label(alt, textvariable=self.sunucu_durum_degiskeni,
                  foreground="#555").pack(anchor="w", pady=(2, 0))

    # ------------------------------------------------------------------
    # AYARLAR (pencere, görünüm ve siteye bildirim)
    # ------------------------------------------------------------------

    def ayarlari_ac(self):
        """Sekmeli Ayarlar penceresini açar."""
        AyarlarPenceresi(self.kok, self)

    def _gorunumu_uygula(self):
        """Yazı boyutu, tema ve görünen sütunları uygular."""
        gorunen = self.ayarlar.get("gorunen_sutunlar") or list(sayac.SUTUNLAR)
        try:
            self.tablo["displaycolumns"] = tuple(gorunen)
        except tk.TclError:
            pass
        try:
            boyut = int(self.ayarlar.get("yazi_boyutu") or 10)
            for ad in ("TkDefaultFont", "TkTextFont", "TkMenuFont",
                       "TkHeadingFont"):
                try:
                    tkfont.nametofont(ad).configure(size=boyut)
                except tk.TclError:
                    pass
        except (TypeError, ValueError):
            pass

        stil = ttk.Style(self.kok)
        if self.ayarlar.get("tema") == "koyu":
            arka, yazi, alan = "#20242b", "#e8e8e8", "#2a2f38"
            self.kok.configure(background=arka)
            stil.configure(".", background=arka, foreground=yazi)
            for ad in ("TFrame", "TLabel", "TLabelframe", "TLabelframe.Label",
                       "TCheckbutton", "TRadiobutton"):
                stil.configure(ad, background=arka, foreground=yazi)
            stil.configure("Treeview", background=alan,
                           fieldbackground=alan, foreground=yazi)
            stil.configure("Treeview.Heading", background="#343a45",
                           foreground=yazi)
            self.birakma_alani.config(background=alan, foreground=yazi)
        else:
            arka, yazi = "#f0f0f0", "#000000"
            self.kok.configure(background=arka)
            stil.configure(".", background=arka, foreground=yazi)
            for ad in ("TFrame", "TLabel", "TLabelframe", "TLabelframe.Label",
                       "TCheckbutton", "TRadiobutton"):
                stil.configure(ad, background=arka, foreground=yazi)
            stil.configure("Treeview", background="#ffffff",
                           fieldbackground="#ffffff", foreground=yazi)
            stil.configure("Treeview.Heading", background="#e5e5e5",
                           foreground=yazi)
            self.birakma_alani.config(background=ALAN_RENGI,
                                      foreground=yazi)

    def ayarlari_uygula(self, ayarlar, fiyatlar, siteye_gonder=False,
                        hizmetleri_gonder=False):
        """Kaydedilen ayarları program kapanmadan uygular."""
        onceki = self.ayarlar
        self.ayarlar = ayarlar
        self.fiyatlar = fiyatlar
        self.soffice_yolu = sayac.libreoffice_bul(
            ayarlar.get("libreoffice_yolu"))
        self.ofis_cevirici = yazdir.ofis_cevirici_adi(self.soffice_yolu)
        self._gorunumu_uygula()

        for satir in self.satirlar:
            satir["renk_uyarisi"] = sayac.renk_uyarisi(satir)
            sayac.hesapla(satir, self.fiyatlar)
            ayar_yonetimi.site_fiyati_notu(satir)
            iid = satir.get("iid")
            if iid in self.iid_mapla:
                self.tablo.item(iid, values=satir_degerleri(satir),
                                tags=satir_etiketleri(satir))
        self._toplamlari_guncelle()

        yazici_degisti = (
            onceki.get("renkli_yazici") != ayarlar.get("renkli_yazici")
            or onceki.get("siyah_beyaz_yazici")
            != ayarlar.get("siyah_beyaz_yazici"))
        if yazici_degisti:
            self.yazicilari_yenile()

        sunucu_degisti = any(
            onceki.get(anahtar) != ayarlar.get(anahtar)
            for anahtar in ("sunucu_adresi", "sunucu_anahtari",
                            "sunucu_yoklama_saniye"))
        if sunucu_degisti:
            self._sunucu_yeniden_kur()
        if siteye_gonder:
            self._sunucuya_bildir(hizmetler_gonder=hizmetleri_gonder)
        self.durum_degiskeni.set("Ayarlar kaydedildi.")

    def _sunucuya_bildir(self, hizmetler_gonder=False):
        """Fiyatları siteye gönderir; hizmetleri yalnız istenirse.

        Hizmet/açık/duyuru site panelinden de değişebildiği için açılışta
        gönderilmez; yalnız kullanıcı Ayarlar'da kaydettiğinde gönderilir.
        """
        if self.istemci is None:
            self.sunucu_durum_degiskeni.set(
                "Siteye gönderilemedi: sunucu bağlantısı yok.")
            return
        # Fiyatların kaynağı iş alan bilgisayardır; öteki bilgisayar
        # fiyat göndermez (sunucu da reddeder).
        fiyatlar = (None if self.is_alici is False
                    else ayar_yonetimi.fiyat_gonderisi(self.fiyatlar))
        hizmetler = (ayar_yonetimi.hizmet_gonderisi(self.ayarlar)
                     if hizmetler_gonder else None)
        if fiyatlar is None and hizmetler is None:
            return
        threading.Thread(target=self._sunucu_bildirim_isi,
                         args=(self.istemci, fiyatlar, hizmetler),
                         daemon=True).start()

    def _sunucu_bildirim_isi(self, istemci, fiyatlar, hizmetler=None,
                             deneme=3):
        son_hata = None
        gonderilen = []
        if fiyatlar is not None:
            gonderilen.append("Fiyatlar")
        if hizmetler is not None:
            gonderilen.append("hizmetler" if gonderilen else "Hizmetler")
        for deneme_no in range(1, deneme + 1):
            try:
                if fiyatlar is not None:
                    istemci.fiyatlari_gonder(fiyatlar)
                if hizmetler is not None:
                    istemci.hizmetleri_gonder(hizmetler)
                self.sonuc_kuyrugu.put(
                    ("sunucu_durum",
                     " ve ".join(gonderilen) + " siteye gönderildi."))
                return
            except sunucu_istemci.YetkiHatasi as e:
                self.sonuc_kuyrugu.put(
                    ("sunucu_durum",
                     "Siteye gönderilemedi: "
                     + self._yetki_hatasi_metni(e)))
                return
            except sunucu_istemci.SunucuHatasi as e:
                if e.kod == 409:
                    # Bu bilgisayar iş alan değil: tekrar denemenin anlamı yok
                    self.sonuc_kuyrugu.put(
                        ("sunucu_durum", f"Siteye gönderilmedi: {e.mesaj}"))
                    return
                son_hata = e.mesaj
                if deneme_no < deneme:
                    self._senkron_dur.wait(2 * deneme_no)
            except sunucu_istemci.BaglantiHatasi as e:
                son_hata = str(e)
                if deneme_no < deneme:
                    self._senkron_dur.wait(2 * deneme_no)
        self.sonuc_kuyrugu.put(
            ("sunucu_durum",
             f"Siteye GÖNDERİLEMEDİ: {son_hata} "
             f"({deneme} deneme). Ayarlar > Kaydet ile yeniden deneyin."))

    # ------------------------------------------------------------------
    # DOSYA EKLEME (sürükle-bırak ve düğmeler aynı yoldan geçer)
    # ------------------------------------------------------------------

    def surukleme_girdi(self, _olay):
        """Dosya alanın üzerine gelince renk değişir."""
        self.birakma_alani.config(background=ALAN_RENGI_GELINCE)

    def surukleme_cikti(self, _olay):
        """Dosya alandan çıkınca renk eski haline döner."""
        self.birakma_alani.config(background=ALAN_RENGI)

    def birakildi(self, olay):
        """Sürükle-bırak: bırakılanları ayırıp listeye ekler."""
        self.surukleme_cikti(olay)
        # Bırakılan yollar tek yazıda, süslü parantez içinde gelir.
        # splitlist boşluklu ve Türkçe karakterli adları doğru ayırır.
        yollar = self.kok.tk.splitlist(olay.data)
        eklenen = self.dosya_ekle(yollar_topla(yollar))
        if eklenen:
            self.durum_degiskeni.set(f"{eklenen} yeni dosya ekleniyor...")
        else:
            self.durum_degiskeni.set("Eklenecek yeni dosya yok "
                                     "(hepsi listede vardı).")

    def klasor_sec(self):
        secilen = filedialog.askdirectory(title="Klasör seç")
        if secilen:
            self.dosya_ekle(yollar_topla([secilen]))

    def dosya_sec(self):
        secilen = filedialog.askopenfilenames(title="Dosya seç")
        if isinstance(secilen, str):
            secilen = self.kok.tk.splitlist(secilen)
        if secilen:
            self.dosya_ekle(yollar_topla(secilen))

    def dosya_ekle(self, ikililer):
        """(yol, görünen_ad) listesini tabloya ekler.

        - Aynı dosya (aynı tam yol) ikinci kez eklenmez
        - Desteklenen türler arka planda sayılmak üzere kuyruğa verilir
        - Desteklenmeyen türler 'desteklenmiyor' notuyla listede görünür
        """
        yeni = 0
        numara = None  # bir kerede eklenenler bir müşterinin: aynı numara
        for yol, gosterim in ikililer:
            anahtar = yol_anahtari(yol)
            if anahtar in self.ekli_yollar:
                continue  # bu dosya listede zaten var
            self.ekli_yollar.add(anahtar)
            if numara is None:
                try:
                    numara = self.yerel.elle_sira_al()
                except OSError:
                    numara = ""
            satir = yeni_satir(yol, gosterim)
            satir["sira"] = numara
            self.satirlar.append(satir)
            self._satir_ekle(satir)
            yeni += 1
            if satir["not"] != "desteklenmiyor":
                self.bekleyen += 1
                self.is_kuyrugu.put(satir)
        if yeni:
            self._toplamlari_guncelle()
        return yeni

    def _satir_ekle(self, satir):
        """Bir satırı tabloya ekler; durumuna göre renk verir."""
        etiketler = []
        if satir["not"] == "desteklenmiyor":
            etiketler.append("desteklenmiyor")
        iid = self.tablo.insert("", "end", values=satir_degerleri(satir),
                                tags=etiketler)
        satir["iid"] = iid
        self.iid_mapla[iid] = satir

    # ------------------------------------------------------------------
    # SUNUCUDAN GELEN İŞLER
    # ------------------------------------------------------------------

    def _yetki_hatasi_metni(self, hata):
        """401/403 nedenini kullanıcının anlayacağı biçimde yazar."""
        if hata.kod == 401:
            return ("Giriş geçersiz (anahtar reddedildi). "
                    "Ayarlar > Sunucu bölümünden yeniden giriş yapın.")
        durum = getattr(hata, "durum", None)
        nedenler = {
            "bekliyor": "Dükkanınız henüz onaylanmadı; onay bekliyor.",
            "reddedildi": "Dükkan başvurusu reddedildi.",
            "askida": "Dükkan hesabı askıya alınmış.",
        }
        neden = nedenler.get(durum)
        if neden:
            return neden
        return f"Dükkan onaylı değil: {hata.mesaj}"

    def _sunucu_durum_metni(self):
        """Bağlantı durumu yazısı; dükkan adı alındıysa onu da gösterir."""
        metin = (f"Sunucu bağlı — dükkan: {self.dukkan_adi}"
                 if self.dukkan_adi else "Sunucu bağlı.")
        if self.is_alici is False:
            metin += (f" Bu bilgisayar siteden iş almıyor; işleri "
                      f"'{self.alici_cihaz or 'başka bir bilgisayar'}' "
                      f"alıyor (dükkân panelinden değiştirilir).")
        return metin

    def _sunucu_kur(self):
        """Sunucu adresi ve anahtarı varsa yoklama iş parçacığını başlatır."""
        adres = (self.ayarlar.get("sunucu_adresi") or "").strip()
        anahtar = (self.ayarlar.get("sunucu_anahtari") or "").strip()
        if not adres or not anahtar:
            self.sunucu_durum_degiskeni.set(
                "Siteden dosya almak için giriş yapın")
            return
        try:
            self.istemci = sunucu_istemci.Istemci(adres, anahtar)
        except sunucu_istemci.BaglantiHatasi as e:
            self.sunucu_durum_degiskeni.set(str(e))
            return
        self.senkron = sunucu_senkron.IsSenkronu(self.istemci, self.yerel)
        self.sunucu_durum_degiskeni.set(
            f"Sunucu bağlantısı kuruluyor: {self.istemci.adres}")
        dur = self._senkron_dur
        threading.Thread(target=self._sunucu_yoklama_isi, args=(dur,),
                         daemon=True).start()
        threading.Thread(target=self._dukkan_bilgisi_isi,
                         args=(self.istemci,), daemon=True).start()

    def _sunucu_yeniden_kur(self):
        """Adres/anahtar/yoklama değiştiğinde yoklamayı yeniden başlatır."""
        self._senkron_dur.set()
        self._senkron_dur = threading.Event()
        self.istemci = None
        self.senkron = None
        self.dukkan_adi = None
        self.dukkan_sayfasi = None
        self._dukkan_bilgisi_tamam = False
        self.is_alici = None
        self.alici_cihaz = None
        self._sunucu_durumu = None
        self._sunucu_kur()

    def sunucu_girisi_tamam(self, adres, anahtar, dukkan):
        """Başarılı dükkan girişinden sonra yoklamayı açar.

        Ayarlar penceresi anahtarı dosyaya zaten yazdı; burada belleğe
        alınır, fiyatlar hemen siteye gönderilir ve hizmet ayarları siteden
        okunur (site paneli kaynaktır; program eski değerleri geri yazmaz).
        """
        self.ayarlar["sunucu_adresi"] = adres
        self.ayarlar["sunucu_anahtari"] = anahtar
        self._sunucu_durumu = None
        self._sunucu_yeniden_kur()
        ad = (dukkan or {}).get("ad") or ""
        self.dukkan_adi = ad or None
        self.dukkan_sayfasi = (
            sunucu_istemci.dukkan_sayfasi(dukkan, adres) or None)
        alici = (dukkan or {}).get("is_alici")
        if isinstance(alici, bool):
            self.is_alici = alici
            self.alici_cihaz = (dukkan or {}).get("alici_cihaz") or None
        if ad:
            self.sunucu_durum_degiskeni.set(self._sunucu_durum_metni())
        self.durum_degiskeni.set("Dükkan girişi yapıldı.")

    def sunucu_cikisi_tamam(self):
        """Çıkıştan sonra yoklamayı durdurur ve anahtarı bellekten siler."""
        self._senkron_dur.set()
        self._senkron_dur = threading.Event()
        self.istemci = None
        self.senkron = None
        self.dukkan_adi = None
        self.dukkan_sayfasi = None
        self._dukkan_bilgisi_tamam = False
        self.is_alici = None
        self.alici_cihaz = None
        self._sunucu_durumu = None
        self.ayarlar["sunucu_anahtari"] = ""
        self.sunucu_durum_degiskeni.set(
            "Siteden dosya almak için giriş yapın")
        self.durum_degiskeni.set("Dükkan çıkışı yapıldı.")

    def _dukkan_bilgisi_isi(self, istemci):
        """Dükkan adını, sayfa adresini ve hizmet ayarlarını siteden okur.

        Açılışta bir kez; açılışta sunucuya ulaşılamadıysa bağlantı
        gelince yeniden. Aynı anda yalnız bir tane çalışır.
        Hizmet/açık/duyuru site panelinden de değişebilir; açılışta site
        kaynak kabul edilir ve ayarlar.json'a yazılır. Program kendi eski
        değerlerini siteye geri göndermez.
        """
        if not self._dukkan_kilidi.acquire(blocking=False):
            return
        try:
            self._dukkan_bilgisini_al(istemci)
        finally:
            self._dukkan_kilidi.release()

    def _dukkan_bilgisini_al(self, istemci):
        try:
            bilgi = istemci.dukkan_bilgisi()
        except Exception:
            return
        if istemci is not self.istemci:
            return  # bu arada çıkış ya da yeniden giriş yapıldı
        self._dukkan_bilgisi_tamam = True
        ad = bilgi.get("ad") or ""
        self.sonuc_kuyrugu.put(("dukkan_adi", ad))
        self.sonuc_kuyrugu.put(
            ("dukkan_sayfasi",
             sunucu_istemci.dukkan_sayfasi(bilgi, istemci.adres)))
        alici = bilgi.get("is_alici")
        if isinstance(alici, bool):
            self.sonuc_kuyrugu.put(
                ("alici_durumu", (alici, bilgi.get("alici_cihaz") or None)))
        self._site_hizmetlerini_al(bilgi)
        # Fiyatların kaynağı iş alan bilgisayardır: o gönderir, öteki
        # bilgisayarlar siteden alır (kasada her bilgisayar aynı tutarı
        # görsün). Rolü bilinmeyen (eski sunucu) bugünkü gibi gönderir.
        if alici is False:
            self._siteden_fiyatlari_al(bilgi)
        else:
            self._sunucu_bildirim_isi(
                istemci, ayar_yonetimi.fiyat_gonderisi(self.fiyatlar))

    def _site_hizmetlerini_al(self, bilgi):
        """Hizmet/açık/duyuru siteden okunup ayarlar.json'a yazılır."""
        degisiklik = ayar_yonetimi.site_hizmet_ayarlari(
            bilgi, self.ayarlar.get("hizmetler"))
        if not degisiklik:
            return
        try:
            self.ayar_deposu.ayarlari_kaydet(degisiklik)
        except (ayar_yonetimi.AyarHatasi, OSError):
            self.sonuc_kuyrugu.put(
                ("sunucu_durum",
                 "Sitedeki hizmet ayarları kaydedilemedi."))
            return
        self.ayarlar.update(degisiklik)

    def _siteden_fiyatlari_al(self, bilgi):
        """İş almayan bilgisayar: fiyatları iş alan bilgisayardan (site) alır."""
        yeni = ayar_yonetimi.site_fiyatlari(bilgi, self.fiyatlar)
        if yeni is None:
            return
        try:
            kayitli = self.ayar_deposu.fiyatlari_kaydet(yeni)
        except (ayar_yonetimi.AyarHatasi, OSError) as e:
            self.sonuc_kuyrugu.put(
                ("sunucu_durum",
                 f"Sitedeki fiyatlar bu bilgisayara yazılamadı: {e}"))
            return
        self.sonuc_kuyrugu.put(("fiyatlar_siteden", kayitli))

    def _sunucu_yoklama_isi(self, dur=None):
        """Arka plan: yeni işleri indirir, doğrular, sunucudan siler."""
        dur = dur or self._senkron_dur
        senkron = self.senkron
        saniye = max(1, int(self.ayarlar.get("sunucu_yoklama_saniye") or 3))
        son_rol = None
        while not dur.is_set():
            try:
                sonuc = senkron.yokla()
            except sunucu_istemci.YetkiHatasi as e:
                # 401/403: anahtar geçersiz ya da dükkan onaylı değil.
                # Yoklama durdurulur; kullanıcı nedeni görür.
                self._sunucu_durumu = "yetkisiz"
                self.sonuc_kuyrugu.put(
                    ("sunucu_durum", self._yetki_hatasi_metni(e)))
                return
            except sunucu_istemci.SunucuHatasi as e:
                if self._sunucu_durumu != "reddedildi":
                    self._sunucu_durumu = "reddedildi"
                    self.sonuc_kuyrugu.put(
                        ("sunucu_durum",
                         f"Sunucu isteği reddedildi: {e.mesaj}"))
                dur.wait(saniye * 4)
                continue
            except sunucu_istemci.BaglantiHatasi as e:
                if self._sunucu_durumu != "cevrimdisi":
                    self._sunucu_durumu = "cevrimdisi"
                    self.sonuc_kuyrugu.put(
                        ("sunucu_durum",
                         "Sunucuya ulaşılamıyor; yerel işlerle devam ediliyor."))
                dur.wait(saniye)
                continue
            except Exception as e:  # beklenmedik hata programı çökertmesin
                self.yerel.hata_kaydet("yoklama", e)
                if self._sunucu_durumu != "hata":
                    self._sunucu_durumu = "hata"
                    self.sonuc_kuyrugu.put(
                        ("sunucu_durum",
                         f"Sunucu yoklamasında beklenmeyen sorun: "
                         f"{type(e).__name__}: {e}"))
                dur.wait(saniye)
                continue

            if self._sunucu_durumu != "cevrimici":
                self._sunucu_durumu = "cevrimici"
                self.sonuc_kuyrugu.put(("sunucu_durum",
                                            self._sunucu_durum_metni()))
                if not self._dukkan_bilgisi_tamam:
                    threading.Thread(target=self._dukkan_bilgisi_isi,
                                     args=(senkron.istemci,),
                                     daemon=True).start()
            rol = (sonuc.get("alici"), sonuc.get("alici_cihaz"))
            if rol[0] is not None and rol != son_rol:
                self.sonuc_kuyrugu.put(("alici_durumu", rol))
                if son_rol is not None and rol[0] != son_rol[0]:
                    # Panelden iş alan bilgisayar değişti: fiyat kaynağı da
                    # değişir (gönder ya da siteden al).
                    self._dukkan_bilgisi_tamam = False
                    threading.Thread(target=self._dukkan_bilgisi_isi,
                                     args=(senkron.istemci,),
                                     daemon=True).start()
                son_rol = rol
            for kayit in sonuc["yeni"]:
                self.sonuc_kuyrugu.put(("sunucu_is", kayit))
            for kayit in sonuc.get("alinamayan", []):
                self.sonuc_kuyrugu.put(("sunucu_alinamadi", kayit))
            if sonuc["sorun"]:
                self.sonuc_kuyrugu.put(("sunucu_durum", sonuc["sorun"]))
            dur.wait(saniye)

    def _bekleyen_yerel_isleri_yukle(self):
        """Program kapalıyken indirilmiş, henüz basılmamış işleri tabloya koyar."""
        self.yerel.basilan_dosyalari_temizle()
        try:
            self.yerel.eskileri_buda()
            self.yerel.silinenleri_temizle()
        except OSError:
            pass  # temizlik yapılamadı diye açılış durmaz
        for kayit in self.yerel.bekleyenler():
            self._sunucudan_is_ekle(kayit)

    def _sunucudan_is_ekle(self, kayit):
        """Yerel kayıttaki bir sunucu işini tabloya ekler (aynı iş iki kez eklenmez)."""
        is_id = kayit.get("id")
        if not is_id or is_id in self.sunucu_idler:
            return
        self._alinamayan_satiri_kaldir(is_id)
        yol = Path(kayit.get("indirilen") or "")
        if not yol.is_file():
            self.sonuc_kuyrugu.put(
                ("sunucu_durum", f"Dosya bulunamadı: {kayit.get('dosya')}"))
            return
        self.sunucu_idler.add(is_id)
        satir = yeni_satir(yol, kayit.get("dosya") or yol.name)
        satir["sira"] = kayit.get("sira") or ""
        satir["durum"] = "Yeni"
        satir["sunucu_id"] = is_id
        satir["site_fiyati"] = ayar_yonetimi.site_fiyati_coz(
            kayit.get("tahmini_fiyat"))
        ayar = kayit.get("ayar") or {}
        satir["kopya"] = max(1, int(ayar.get("kopya") or 1))
        satir["baski"] = "Çift Yüz" if ayar.get("baski") == "cift" else "Tek Yüz"
        satir["renk_modu"] = ("Renkli" if ayar.get("renk") == "renkli"
                              else "Siyah-Beyaz")
        satir["kagit"] = ayar.get("kagit") if ayar.get("kagit") in (
            "A4", "A3") else ""
        self.satirlar.append(satir)
        self._satir_ekle(satir)
        self.ekli_yollar.add(yol_anahtari(yol))
        if satir["not"] != "desteklenmiyor":
            self.bekleyen += 1
            self.is_kuyrugu.put(satir)
        self._toplamlari_guncelle()
        self.durum_degiskeni.set(
            f"Sunucudan yeni iş: sıra {satir['sira'] or '-'} — {satir['dosya']}")

    def _alinamayan_satiri_kaldir(self, is_id):
        """Yer tutucu satırı (indirilemeyen iş) tablodan çıkarır."""
        satir = self.alinamayan_satirlar.pop(is_id, None)
        if satir is None:
            return
        iid = satir.get("iid")
        if iid in self.iid_mapla:
            self.iid_mapla.pop(iid, None)
            self.tablo.delete(iid)
        if satir in self.satirlar:
            self.satirlar.remove(satir)
        self._toplamlari_guncelle()

    def _sunucudan_alinamadi(self, kayit):
        """Üst üste indirilemeyen işi tabloda gösterir, seyrek denemeye geçer.

        İş tabloya 'Sunucudan alınamadı' durumuyla ve kırmızı HATA notuyla
        girer; dosyası olmadığı için yazdırılamaz. Sonraki başarılı
        indirmede bu satır kaldırılıp yerine gerçek iş konur.
        """
        is_id = kayit.get("id")
        if not is_id or is_id in self.sunucu_idler:
            return
        mevcut = self.alinamayan_satirlar.get(is_id)
        if mevcut is not None:
            iid = mevcut.get("iid")
            if iid in self.iid_mapla:
                self.tablo.item(iid, values=satir_degerleri(mevcut),
                                tags=satir_etiketleri(mevcut))
            return
        dosya = kayit.get("dosya") or "dosya"
        satir = yeni_satir(Path(dosya), dosya)
        satir["sira"] = kayit.get("sira") or ""
        satir["durum"] = "Sunucudan alınamadı"
        satir["not"] = "HATA: sunucudan alınamadı"
        satir["sunucu_id"] = is_id
        satir["site_fiyati"] = ayar_yonetimi.site_fiyati_coz(
            kayit.get("tahmini_fiyat"))
        ayar = kayit.get("ayar") or {}
        satir["kopya"] = max(1, int(ayar.get("kopya") or 1))
        satir["baski"] = "Çift Yüz" if ayar.get("baski") == "cift" else "Tek Yüz"
        satir["renk_modu"] = ("Renkli" if ayar.get("renk") == "renkli"
                              else "Siyah-Beyaz")
        satir["kagit"] = ayar.get("kagit") if ayar.get("kagit") in (
            "A4", "A3") else ""
        self.satirlar.append(satir)
        self._satir_ekle(satir)
        self.tablo.item(satir["iid"], tags=satir_etiketleri(satir))
        self.alinamayan_satirlar[is_id] = satir
        self._toplamlari_guncelle()
        self.durum_degiskeni.set(
            f"Sunucudan alınamadı: sıra {satir['sira'] or '-'} — {dosya} "
            f"(daha seyrek yeniden denenecek)")

    # ------------------------------------------------------------------
    # ARKA PLANDA SAYMA
    # ------------------------------------------------------------------

    def _sayici_isi(self):
        """Arka plan sayıcı: kuyruğa gelen dosyaları sırayla sayar.

        Program kapanana kadar bekler; sayma burada olduğu için
        pencere asla donmaz.
        """
        word = sayac.WordSayici()
        word_acildi = False
        soffice_yolu = sayac.libreoffice_bul(
            self.ayarlar.get("libreoffice_yolu"))
        try:
            import pythoncom
            pythoncom.CoInitialize()  # Word (COM) iş parçacığında böyle başlar
        except Exception:
            pass
        try:
            while True:
                satir = self.is_kuyrugu.get()
                if satir is None:  # kapanma sinyali
                    break
                yol = satir["tam_yol"]
                self.sonuc_kuyrugu.put(("durum", f"Sayılıyor: {yol.name}"))
                try:
                    # Word/PowerPoint bir kez PDF'e çevrilir; sayım, renk,
                    # kâğıt ve baskı hep bu PDF'ten yapılır.
                    sayim_yolu = yol
                    cevrilmis_mi = False
                    if satir["tur"] in ("Word", "PowerPoint"):
                        if self.ofis_cevirici:
                            self.sonuc_kuyrugu.put(
                                ("durum", f"PDF'e çevriliyor: {yol.name}"))
                            pdf_yolu = yazdir.pdfe_cevir(
                                yol, self._ceviri_klasoru,
                                soffice_yolu
                                if self.ofis_cevirici == "LibreOffice"
                                else None)
                            satir["pdf_yolu"] = str(pdf_yolu)
                            sayim_yolu = pdf_yolu
                            cevrilmis_mi = True
                        else:
                            satir["basilamaz"] = (
                                "Word/PowerPoint dosyasını PDF'e çevirecek "
                                "program yok (LibreOffice ya da Microsoft "
                                "Office gerekli).")

                    # Word'ü ancak ilk Word dosyasında bir kez açarız
                    if (not cevrilmis_mi and not word_acildi
                            and satir["tur"] == "Word"):
                        word_acildi = word.ac()
                    sayfa, renkli, yontem, tahmini_mi, uyari = sayac.sayfa_say(
                        sayim_yolu, word, soffice_yolu,
                        self.renk_kontrolu_var)
                    satir["sayfa"] = sayfa
                    satir["renkli"] = renkli
                    satir["yontem"] = (f"{self.ofis_cevirici}→PDF"
                                       if cevrilmis_mi else yontem)
                    satir["uyari"] = uyari or ""
                    if tahmini_mi:
                        satir["not"] = "TAHMİNİ"
                except sayac.DosyaHatasi as e:
                    satir["yontem"] = "-"
                    satir["not"] = f"HATA: {e}"
                except Exception as e:
                    # Hiçbir beklenmedik sorun programı çökertmesin
                    self.yerel.hata_kaydet("sayim", e)
                    satir["yontem"] = "-"
                    satir["not"] = f"HATA: beklenmeyen sorun ({type(e).__name__}: {e})"
                self.sonuc_kuyrugu.put(("satir", satir))
        finally:
            word.kapat()  # Word açıksa arkada açık kalmasın

    def _kuyruk_isle(self):
        """Arka plan işlerinden gelen sonuçları pencereye işler.

        Bir mesajın işlenmesi hata verse de sıradaki mesajlar işlenir ve
        döngü yeniden kurulur; yoksa tek bir hatadan sonra pencere bir daha
        güncellenmez (sayım sonuçları, siteden gelen işler görünmez).
        """
        try:
            while True:
                try:
                    tur, veri = self.sonuc_kuyrugu.get_nowait()
                except queue.Empty:
                    break  # kuyruk boş, sonra yine bakarız
                try:
                    self._mesaji_isle(tur, veri)
                except Exception as hata:  # tek mesaj pencereyi durdurmasın
                    self._kuyruk_hatasi(tur, hata)
        finally:
            try:
                self.kok.after(100, self._kuyruk_isle)
            except tk.TclError:
                pass  # pencere kapandı

    def _mesaji_isle(self, tur, veri):
        """Kuyruktan gelen tek bir mesajı pencereye uygular."""
        if tur == "durum":
            self.durum_degiskeni.set(veri)
        elif tur == "satir":
            self._sayim_sonucu(veri)
        elif tur == "yazdirma":
            self.yazdirma_durumu.set(veri)
        elif tur == "yazdirma_bitti":
            self._yazdirma_bitti(*veri)
        elif tur == "yazicilar":
            self._yazicilari_isle(veri)
        elif tur == "sunucu_is":
            self._sunucudan_is_ekle(veri)
        elif tur == "sunucu_alinamadi":
            self._sunucudan_alinamadi(veri)
        elif tur == "sunucu_durum":
            self.sunucu_durum_degiskeni.set(veri)
        elif tur == "dukkan_sayfasi":
            self.dukkan_sayfasi = veri or None
        elif tur == "alici_durumu":
            self.is_alici, self.alici_cihaz = veri
            if self._sunucu_durumu == "cevrimici":
                self.sunucu_durum_degiskeni.set(self._sunucu_durum_metni())
        elif tur == "fiyatlar_siteden":
            self.fiyatlar = veri
            self._fiyatlari_uygula()
            self.durum_degiskeni.set(
                "Fiyatlar iş alan bilgisayardan (site) alındı.")
        elif tur == "dukkan_adi":
            self.dukkan_adi = veri or None
            if self._sunucu_durumu == "cevrimici":
                self.sunucu_durum_degiskeni.set(
                    self._sunucu_durum_metni())

    def _tk_hatasi(self, tur, deger, iz):
        """Düğme/olay işlerken çıkan beklenmeyen hata: kaydet ve söyle."""
        self.yerel.hata_kaydet("tk", deger)
        try:
            self.durum_degiskeni.set(
                "Beklenmeyen sorun kaydedildi (hata.log).")
        except tk.TclError:
            pass

    def _kuyruk_hatasi(self, tur, hata):
        """İşlenemeyen mesajı durum satırında söyler (sessiz kalmaz)."""
        yerel = getattr(self, "yerel", None)  # pencere tam kurulmadan da çalışır
        if yerel is not None:
            yerel.hata_kaydet("pencere", hata)
        self.durum_degiskeni.set(
            f"Beklenmeyen sorun ({tur}): {type(hata).__name__}: {hata}")

    def _sayim_sonucu(self, satir):
        """Sayımı biten bir satırı tabloda ve toplamlarda günceller."""
        if satir["sayfa"] is not None and not satir["not"].startswith("HATA"):
            # Renk ve kâğıt önerisi yalnızca kullanıcı seçmediyse doldurulur
            if not satir.get("renk_modu"):
                satir["renk_modu"] = ("Renkli" if satir["renkli"]
                                      else "Siyah-Beyaz")
            if not satir.get("kagit"):
                # Ölçü, varsa çevrilmiş PDF'ten okunur (baskı da ondan)
                olcu_yolu = satir.get("pdf_yolu") or satir["tam_yol"]
                olcu_turu = "PDF" if satir.get("pdf_yolu") else satir["tur"]
                kagit, buyuk_uyari, _kaynak = sayac.kagit_karari(
                    olcu_yolu, olcu_turu)
                if kagit:
                    satir["kagit"] = kagit
                elif buyuk_uyari:
                    # Yalnız A4'ten belirgin büyük ve A3 olmayan ölçü uyarır
                    satir["kagit"] = "A4"
                    satir["kagit_tahmini"] = True
                    ek = ("kâğıt ölçüsü A4'ten büyük ama A3 değil; "
                          "A4 varsayıldı")
                    satir["uyari"] = (
                        (satir["uyari"] + "; ") if satir["uyari"] else "") + ek
                else:
                    # Letter/16:9 gibi A4'e yakın ölçüler sessizce A4
                    satir["kagit"] = "A4"
        satir["renk_uyarisi"] = sayac.renk_uyarisi(satir)
        sayac.hesapla(satir, self.fiyatlar)
        ayar_yonetimi.site_fiyati_notu(satir)
        iid = satir.get("iid")
        if iid in self.iid_mapla:  # satır bu arada silinmemişse
            self.tablo.item(iid, values=satir_degerleri(satir),
                            tags=satir_etiketleri(satir))
        self.bekleyen = max(0, self.bekleyen - 1)
        self._toplamlari_guncelle()
        if self.bekleyen == 0:
            self.durum_degiskeni.set(f"Hazır — listede {len(self.satirlar)} dosya")

    # ------------------------------------------------------------------
    # LİSTE YÖNETİMİ, DÜZENLEME VE TOPLAMLAR
    # ------------------------------------------------------------------

    def secileni_sil(self):
        """Tabloda seçili satırları listeden çıkarır."""
        secim = self.tablo.selection()
        if not secim:
            messagebox.showinfo("Seçim yok",
                                "Önce tablodan en az bir dosya seçin.")
            return
        uyari = silme_uyarisi(
            [self.iid_mapla[i] for i in secim if i in self.iid_mapla])
        if uyari and not messagebox.askyesno(
                "Basılmamış iş", uyari + "\n\nYine de silinsin mi?"):
            return
        for iid in secim:
            satir = self.iid_mapla.pop(iid, None)
            if satir:
                # yolu listeden çıkar ki istenirse yeniden eklenebilsin
                self.ekli_yollar.discard(yol_anahtari(satir["tam_yol"]))
                if satir in self.satirlar:
                    self.satirlar.remove(satir)
                if satir.get("sunucu_id"):
                    self.sunucu_idler.discard(satir["sunucu_id"])
                    self.alinamayan_satirlar.pop(satir["sunucu_id"], None)
                    self._sunucu_isini_birak(satir)
            self.tablo.delete(iid)
        self._toplamlari_guncelle()

    def _sunucu_isini_birak(self, satir):
        """Tablodan çıkan site işinin yerel kopyası: basılmışsa silinir,
        basılmamışsa birkaç gün 'silinenler'de saklanır."""
        is_id = satir["sunucu_id"]
        try:
            if satir.get("basildi"):
                self.yerel.sil(is_id)
            else:
                self.yerel.silinenlere_tasi(is_id)
        except OSError as hata:
            self.durum_degiskeni.set(f"Yerel kopya taşınamadı: {hata}")

    def silinenleri_ac(self):
        """'silinenler' klasörünü dosya gezgininde açar."""
        klasor = self.yerel.silinenler
        try:
            klasor.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(klasor))  # Windows
            else:
                webbrowser.open(klasor.as_uri())
        except OSError as hata:
            messagebox.showerror("Silinenler",
                                 f"Klasör açılamadı:\n{klasor}\n\n{hata}")

    def listeyi_temizle(self):
        """Tablodaki bütün satırları siler (önce sorar)."""
        if not self.satirlar:
            return
        soru = "Listedeki TÜM dosyalar silinecek."
        uyari = silme_uyarisi(self.satirlar)
        if uyari:
            soru += "\n\n" + uyari
        if not messagebox.askyesno("Listeyi temizle",
                                   soru + "\n\nEmin misiniz?"):
            return
        for satir in self.satirlar:
            if satir.get("sunucu_id"):
                self._sunucu_isini_birak(satir)
        self.tablo.delete(*self.tablo.get_children())
        self.satirlar = []
        self.iid_mapla = {}
        self.ekli_yollar = set()
        self.sunucu_idler = set()
        self.alinamayan_satirlar = {}
        self._toplamlari_guncelle()  # toplam, kasa özeti ve uyarı boşalır
        self.durum_degiskeni.set("Hazır")

    def _secili_satirlar(self):
        return [self.iid_mapla[iid] for iid in self.tablo.selection()
                if iid in self.iid_mapla]

    def _secilen_duzene_yukle(self):
        """Seçili ilk satırın değerlerini alttaki düzene yükler."""
        secili = self._secili_satirlar()
        if secili:
            self.kopya_degiskeni.set(secili[0]["kopya"])
            self.baski_degiskeni.set(secili[0]["baski"])
            self.renk_degiskeni.set(secili[0].get("renk_modu") or "Otomatik")
            self.kagit_degiskeni.set(secili[0].get("kagit") or "Otomatik")
        self._secili_toplami_guncelle()

    def _secili_toplami_guncelle(self):
        """Alt şeritteki "Seçili" satırı: seçili işlerin kasaya gidecek toplamı."""
        secili = self._secili_satirlar()
        if not secili:
            self.secili_degiskeni.set("Seçili: —")
            return
        t = sayac.secili_toplam(secili)
        self.secili_degiskeni.set(
            f"Seçili: {t['dosya']} dosya — {t['yuz']} yüz, "
            f"{t['yaprak']} yaprak — {sayac.para(t['fiyat'])} TL")

    def ayar_uygula(self):
        """Kopya ve baskı türünü seçili tüm dosyalara uygular."""
        secili = self._secili_satirlar()
        if not secili:
            messagebox.showinfo("Seçim yok",
                                "Önce tablodan en az bir dosya seçin.")
            return
        try:
            kopya = int(self.kopya_degiskeni.get())
            if kopya < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showwarning("Kopya", "Kopya en az 1 olmalı.")
            return
        baski = self.baski_degiskeni.get()
        renk_secim = self.renk_degiskeni.get()
        kagit_secim = self.kagit_degiskeni.get()

        for satir in secili:
            satir["kopya"] = kopya
            satir["baski"] = baski

            if renk_secim != "Otomatik":
                satir["renk_modu"] = renk_secim
            elif satir["sayfa"] is not None:
                satir["renk_modu"] = ("Renkli" if satir["renkli"]
                                      else "Siyah-Beyaz")

            if kagit_secim != "Otomatik":
                satir["kagit"] = kagit_secim
                satir["kagit_tahmini"] = False
            else:
                olcu_yolu = satir.get("pdf_yolu") or satir["tam_yol"]
                olcu_turu = "PDF" if satir.get("pdf_yolu") else satir["tur"]
                kagit, buyuk_uyari, _kaynak = sayac.kagit_karari(
                    olcu_yolu, olcu_turu)
                if kagit:
                    satir["kagit"] = kagit
                    satir["kagit_tahmini"] = False
                else:
                    satir["kagit"] = "A4"
                    satir["kagit_tahmini"] = bool(buyuk_uyari)

            satir["renk_uyarisi"] = sayac.renk_uyarisi(satir)
            sayac.hesapla(satir, self.fiyatlar)
            ayar_yonetimi.site_fiyati_notu(satir)
            self.tablo.item(satir["iid"], values=satir_degerleri(satir),
                            tags=satir_etiketleri(satir))
        self._toplamlari_guncelle()

    def _toplamlari_guncelle(self):
        """Alt şeritteki genel toplamı ve uyarıları yeniden hesaplar."""
        if not self.satirlar:
            self.toplam_degiskeni.set("Toplam: —")
            self.baski_ozeti_degiskeni.set("")
            self.uyari_degiskeni.set("")
            self._secili_toplami_guncelle()
            return

        sayilan = [s for s in self.satirlar
                   if not s["not"].startswith("HATA")
                   and s["not"] != "desteklenmiyor"]
        hatali = [s for s in self.satirlar if s["not"].startswith("HATA")]
        tahmini = [s for s in self.satirlar if s["not"].startswith("TAHMİNİ")]
        desteklenmeyen = [s for s in self.satirlar
                          if s["not"] == "desteklenmiyor"]
        uyarili = [s for s in self.satirlar
                   if s.get("uyari") or s.get("renk_uyarisi")]

        ozet = sayac.baski_ozeti(self.satirlar)
        # Basılamaz satırlar da toplama girmez (Baskı özeti gibi).
        fiyat = sayac.secili_toplam(self.satirlar)["fiyat"]
        self.toplam_degiskeni.set(
            f"Dosya: {len(self.satirlar)}   |   "
            f"Sayfa: {ozet['sayfa']} "
            f"(renkli {sum(s['renkli'] or 0 for s in sayilan)})   |   "
            f"Yüz: {ozet['yuz']} "
            f"(SB {ozet['siyah_yuz']}, renkli {ozet['renkli_yuz']})   |   "
            f"Yaprak: {ozet['yaprak']}   |   "
            f"A4 iş: {ozet['a4']}, A3 iş: {ozet['a3']}   |   "
            f"Fiyat: {sayac.para(fiyat)} TL")

        # Kasiyer özeti: A4/A3 × SB/renkli × tek/çift yüz ayrı ayrı
        gruplar = sayac.baski_satirlari(self.satirlar, self.fiyatlar)
        self.baski_ozeti_degiskeni.set(
            "Baskı: " + "   |   ".join(
                sayac.baski_satiri_metni(g) for g in gruplar)
            if gruplar else "")

        uyarilar = []
        basilamaz = [s for s in self.satirlar if s.get("basilamaz")]
        if basilamaz:
            uyarilar.append(f"{len(basilamaz)} dosya BASILAMAZ "
                            f"({basilamaz[0]['basilamaz']})")
        if hatali:
            uyarilar.append(f"{len(hatali)} dosya SAYILAMADI (tabloda kırmızı, "
                            f"nedeni 'Not' sütununda)")
        if tahmini:
            uyarilar.append(f"{len(tahmini)} dosyanın sayfası TAHMİNİ "
                            f"(tabloda turuncu)")
        if desteklenmeyen:
            uyarilar.append(f"{len(desteklenmeyen)} dosya desteklenmiyor "
                            f"(toplamlarda yok)")
        if uyarili:
            uyarilar.append(f"{len(uyarili)} dosyada fiyatı etkileyebilecek "
                            f"uyarı var (tabloda sarı, ayrıntı 'Not')")
        self.uyari_degiskeni.set(
            "UYARI: " + " — ".join(uyarilar) if uyarilar else "")
        self._secili_toplami_guncelle()

    def _fiyatlari_oku(self):
        """fiyatlar.json'ı okur; sorunları `self.fiyat_uyarilari`'nda toplar.

        Fiyat dosyası bozuksa program çökmez ama sorun artık sessiz kalmaz.
        """
        self.fiyat_uyarilari = []
        self.fiyatlar = sayac.fiyatlar_yukle(self.fiyat_uyarilari)
        if not any(self.fiyatlar.values()):
            self.fiyat_uyarilari.append(
                "Tüm fiyatlar 0 görünüyor; hesaplanan tutarlar 0 TL olacak. "
                "fiyatlar.json dosyasını kontrol edin.")
        return self.fiyat_uyarilari

    def _fiyat_uyarilarini_goster(self):
        """Fiyat dosyası uyarılarını kalıcı durum satırında ve iletiyle gösterir."""
        if not self.fiyat_uyarilari:
            return
        self.durum_degiskeni.set("FİYAT UYARISI — ayrıntı için iletiye bakın")
        messagebox.showwarning(
            "Fiyat uyarısı",
            "Fiyat dosyasında sorun var:\n\n" +
            "\n".join(f"• {uyari}" for uyari in self.fiyat_uyarilari))

    def _baslangic_uyarilarini_goster(self):
        """ayarlar.json / fiyatlar.json sorunlarını açılışta bir kez gösterir.

        ayarlar.json ilk açılışta normal olarak oluşturulur; yalnız bu
        durum için ileti açmayız (durum satırında söyleriz).
        """
        onemli_ayar = [u for u in self.ayar_uyarilari if "oluşturuldu" not in u]
        if self.fiyat_uyarilari or onemli_ayar:
            satirlar = []
            if onemli_ayar:
                satirlar.append("Ayarlar (ayarlar.json):")
                satirlar.extend(f"• {u}" for u in onemli_ayar)
            if self.fiyat_uyarilari:
                satirlar.append("Fiyatlar (fiyatlar.json):")
                satirlar.extend(f"• {u}" for u in self.fiyat_uyarilari)
            self.durum_degiskeni.set(
                "AYAR/FİYAT UYARISI — ayrıntı için iletiye bakın")
            messagebox.showwarning("Ayar uyarısı", "\n".join(satirlar))
        elif self.ayar_uyarilari:
            self.durum_degiskeni.set(
                "ayarlar.json varsayılanlarla oluşturuldu.")

    def _fiyatlari_uygula(self):
        """Bellekteki fiyatlarla bütün satırları yeniden hesaplar."""
        for satir in self.satirlar:
            satir["renk_uyarisi"] = sayac.renk_uyarisi(satir)
            sayac.hesapla(satir, self.fiyatlar)
            ayar_yonetimi.site_fiyati_notu(satir)
            self.tablo.item(satir["iid"], values=satir_degerleri(satir),
                            tags=satir_etiketleri(satir))
        self._toplamlari_guncelle()

    def fiyatlari_yenile(self):
        """fiyatlar.json yeniden okunur ve tüm fiyatlar yeniden hesaplanır."""
        uyarilar = self._fiyatlari_oku()
        self._fiyatlari_uygula()
        if uyarilar:
            self._fiyat_uyarilarini_goster()
        else:
            self.durum_degiskeni.set("Fiyatlar yeniden okundu.")

    # ------------------------------------------------------------------
    # YAZDIRMA
    # ------------------------------------------------------------------

    def yazicilari_yenile(self):
        """Yazıcıları ARKA PLANDA listeler; pencere donmaz."""
        self.yazdirma_durumu.set("Yazıcılar aranıyor...")
        threading.Thread(target=self._yazici_listesi_isi, daemon=True).start()

    def _yazici_listesi_isi(self):
        """Arka plan: yazıcı adlarını okur (PowerShell yavaş olabilir)."""
        try:
            adlar = yazdir.yazicilari_listele()
        except Exception:
            adlar = []
        self.sonuc_kuyrugu.put(("yazicilar", adlar))

    def _yazicilari_isle(self, adlar):
        """Yazıcı listesini kutuya doldurur; ayarlardaki yazıcıyı seçer."""
        self.yazici_kutusu["values"] = adlar
        if not adlar:
            self.yazici_degiskeni.set("")
            self.yazdirma_durumu.set("Yazıcı bulunamadı.")
            return
        onceki = self.yazici_degiskeni.get()
        istenen = (self.ayarlar.get("renkli_yazici")
                   or self.ayarlar.get("siyah_beyaz_yazici"))
        if onceki in adlar:
            secim = onceki
        elif istenen in adlar:
            secim = istenen
        else:
            secim = adlar[0]
        self.yazici_degiskeni.set(secim)
        self.yazdirma_durumu.set(f"{len(adlar)} yazıcı bulundu.")

    def yazdir(self):
        """Seçili dosyaları, tablodaki ayarlarla seçilen yazıcıya gönderir."""
        if self._yazdirma_suruyor:
            return
        secili = self._secili_satirlar()
        if not secili:
            messagebox.showinfo("Seçim yok",
                                "Önce tablodan yazdırılacak dosyaları seçin.")
            return

        yazici = self.yazici_degiskeni.get()
        if not yazici:
            messagebox.showwarning("Yazıcı yok",
                                   "Önce bir yazıcı seçin (Yazıcıları Yenile).")
            return
        if yazdir.sanal_yazici_mi(yazici):
            messagebox.showwarning(
                "Sanal yazıcı",
                f"'{yazici}' kâğıda basmayan bir sanal yazıcı (PDF/XPS/"
                f"OneNote/Faks). Program bunlara baskı göndermez.\n\n"
                f"Listeden gerçek bir yazıcı seçin.")
            return

        hazir, atlanan, basilamazlar = [], [], []
        for satir in secili:
            if (satir["sayfa"] is None
                    or satir["not"] == "desteklenmiyor"
                    or satir["not"].startswith("HATA")):
                atlanan.append(satir["dosya"])
            elif satir.get("basilamaz"):
                basilamazlar.append(satir["dosya"])
            else:
                hazir.append(satir)

        if not hazir:
            ek = ""
            if basilamazlar:
                ek = ("\n\nBasılamaz olarak işaretli: "
                      f"{', '.join(basilamazlar[:5])}")
            messagebox.showwarning(
                "Yazdırılamaz",
                "Seçili dosyaların hiçbiri yazdırılabilir değil "
                "(sayılıyor, hatalı, desteklenmiyor ya da basılamaz)." + ek)
            return

        # SumatraPDF yoksa hiçbir şey basılmaz: renk/çift yüz/kâğıt/kopya
        # ayarlarını garanti eden başka yol yok.
        if not yazdir.sumatra_bul(self.ayarlar.get("sumatra_yolu")):
            messagebox.showwarning(
                "Yazdırma kapalı",
                "SumatraPDF bulunamadığı için baskı yapılamaz.\n\n"
                "SumatraPDF.exe'yi programın yanına (fotokopi-sayac "
                "klasörüne) koyun. Renk, çift yüz, kâğıt ve kopya ayarları "
                "ancak SumatraPDF ile garanti edilebilir.")
            return

        ozet = sayac.baski_ozeti(hazir)
        gruplar = sayac.baski_satirlari(hazir, self.fiyatlar)
        mesaj = (f"{len(hazir)} dosya yazdırılacak.\n\n" + "".join(
            f"• {sayac.baski_satiri_metni(g)}\n" for g in gruplar) +
            f"\nYüz: {ozet['yuz']} "
            f"(siyah-beyaz {ozet['siyah_yuz']}, renkli {ozet['renkli_yuz']})\n"
            f"Yaprak: {ozet['yaprak']}\n"
            f"A4 iş: {ozet['a4']}, A3 iş: {ozet['a3']}\n"
            f"Yazıcı: {yazici}\n")
        if atlanan:
            mesaj += (f"\nAtlanacak {len(atlanan)} dosya var "
                      f"(hatalı/desteklenmiyor): "
                      f"{', '.join(atlanan[:5])}"
                      f"{'...' if len(atlanan) > 5 else ''}\n")
        if basilamazlar:
            mesaj += (f"\nBasılamaz {len(basilamazlar)} dosya atlanacak "
                      f"(çevirici yok): {', '.join(basilamazlar[:5])}"
                      f"{'...' if len(basilamazlar) > 5 else ''}\n")
        tekrar = [s for s in hazir if s.get("basildi")]
        if tekrar:
            mesaj += (f"\nDİKKAT: {len(tekrar)} dosya daha önce basıldı "
                      f"olarak işaretlenmiş. İkinci kez basılırsa müşteriden "
                      f"iki kez ücret alınır/çıktı iki kez çıkar: "
                      f"{', '.join(s['dosya'] for s in tekrar[:5])}"
                      f"{'...' if len(tekrar) > 5 else ''}\n")
        # Renkli iş siyah-beyaz yazıcıya gidiyorsa ayrıca sor
        renkli_var = any(s["renkli_yuz"] > 0 for s in hazir)
        renkli_yazici = self.ayarlar.get("renkli_yazici", "")
        sb_yazici = self.ayarlar.get("siyah_beyaz_yazici", "")
        renkli_yanlis = bool(renkli_var and sb_yazici
                             and yazici == sb_yazici
                             and yazici != renkli_yazici)
        if renkli_yanlis:
            mesaj += (f"\nDİKKAT: Seçili yazıcı siyah-beyaz yazıcı olarak "
                      f"tanımlı ('{sb_yazici}') ama işte renkli sayfa var.\n")
        if not messagebox.askyesno("Yazdır", mesaj):
            return
        if renkli_yanlis:
            if not messagebox.askyesno(
                    "Renkli iş siyah-beyaz yazıcıya",
                    f"İşte renkli sayfa var ama seçili yazıcı siyah-beyaz "
                    f"yazıcı:\n{sb_yazici}\n\n"
                    f"Renkli çıktı alınamaz. Yine de bu yazıcıya gönderilsin "
                    f"mi?"):
                return
        if tekrar:
            if not messagebox.askyesno(
                    "Daha önce basıldı",
                    "Bu dosyalardan bazıları daha önce basıldı olarak "
                    "işaretlenmiş.\n\nYine de yazdırılsın mı?"):
                return

        self._yazdirma_suruyor = True
        self.yazdir_dugmesi.config(state="disabled")
        self.yazdirma_durumu.set("Yazdırma hazırlanıyor...")
        is_parcacigi = threading.Thread(
            target=self._yazdirma_isi, args=(hazir, yazici), daemon=True)
        is_parcacigi.start()

    def _yazdirma_isi(self, satirlar, yazici):
        """Arka planda: her dosyayı PDF'e çevirip yazıcıya gönderir."""
        basarili = 0
        hatalar = []
        ayar_zorlanmadi = False
        basarilan_iidler = []
        sumatra = yazdir.sumatra_bul(self.ayarlar.get("sumatra_yolu"))
        try:
            for sira, satir in enumerate(satirlar, 1):
                self.sonuc_kuyrugu.put(
                    ("yazdirma",
                     f"{sira}/{len(satirlar)} hazırlanıyor: {satir['dosya']}"))
                try:
                    # Sayım hangi PDF'ten yapıldıysa baskı da ondan yapılır
                    pdf_yolu = satir.get("pdf_yolu") or yazdir.pdfe_cevir(
                        satir["tam_yol"], self.gecici_klasor.name,
                        self.soffice_yolu)
                    basarili_mi, mesaj, zorlandi = yazdir.pdf_yazdir(
                        pdf_yolu, yazici, satir, sumatra)
                except yazdir.YazdirmaHatasi as e:
                    basarili_mi, mesaj, zorlandi = False, str(e), True
                except Exception as e:
                    self.yerel.hata_kaydet("yazdirma", e)
                    basarili_mi = False
                    zorlandi = True
                    mesaj = f"beklenmeyen sorun ({type(e).__name__}: {e})"
                # Her baskı denemesi loga yazılır (kim, ne, hangi ayar, sonuç)
                try:
                    self.yerel.baski_kaydet(yerel_kayit.baski_kaydi(
                        satir, yazici, basarili_mi, mesaj))
                except OSError:
                    pass  # log yazılamadı diye baskı sonucu değişmez
                if basarili_mi:
                    basarili += 1
                    basarilan_iidler.append(satir.get("iid"))
                    if not zorlandi:
                        ayar_zorlanmadi = True
                else:
                    hatalar.append(f"{satir['dosya']}: {mesaj}")
        finally:
            self.sonuc_kuyrugu.put(
                ("yazdirma_bitti",
                 (basarili, len(satirlar), hatalar, ayar_zorlanmadi,
                  basarilan_iidler)))

    def _yazdirma_bitti(self, basarili, toplam, hatalar, ayar_zorlanmadi,
                        basarilan_iidler=()):
        """Yazdırma bitince düğmeyi açar ve sonucu gösterir."""
        self._yazdirma_suruyor = False
        self.yazdir_dugmesi.config(state="normal")
        # Başarıyla gönderilen satırları "basıldı" işaretle
        for satir in self.satirlar:
            if satir.get("iid") in set(basarilan_iidler):
                satir["basildi"] = True
                if satir.get("sunucu_id"):
                    satir["durum"] = "Basıldı"
                    self.yerel.guncelle(satir["sunucu_id"], durum="basildi")
                self.tablo.item(satir["iid"],
                                values=satir_degerleri(satir),
                                tags=satir_etiketleri(satir))
        if basarilan_iidler:
            self._toplamlari_guncelle()
        self.yazdirma_durumu.set(f"Yazdırma: {basarili}/{toplam} gönderildi")
        if hatalar:
            messagebox.showerror(
                "Yazdırma sorunu",
                f"{basarili}/{toplam} dosya gönderildi.\n\n"
                "Gönderilemeyenler:\n" + "\n".join(hatalar[:15]) +
                ("\n..." if len(hatalar) > 15 else ""))
        else:
            messagebox.showinfo(
                "Yazdırma",
                f"{basarili}/{toplam} dosya yazıcıya gönderildi.")

    # ------------------------------------------------------------------
    # CSV KAYDETME VE KAPANMA
    # ------------------------------------------------------------------

    def csv_kaydet(self):
        """Sonucu Excel'de düzgün açılan CSV'ye yazar.
        ('sayılıyor...' durumundaki satırlar da böylece kaydedilir.)"""
        if not self.satirlar:
            messagebox.showinfo("Boş", "Önce dosya ekleyin.")
            return
        yol = filedialog.asksaveasfilename(
            title="CSV olarak kaydet", defaultextension=".csv",
            initialfile="sayac_sonuc.csv", filetypes=[("CSV dosyası", "*.csv")])
        if not yol:
            return
        try:
            with open(yol, "w", newline="", encoding="utf-8-sig") as dosya:
                yazici = csv.writer(dosya, delimiter=";")
                yazici.writerow(sayac.SUTUNLAR)
                for satir in self.satirlar:
                    yazici.writerow(satir_degerleri(satir))
        except OSError as e:
            messagebox.showerror(
                "CSV kaydedilemedi",
                f"Dosya yazılamadı:\n{yol}\n\n{e}\n\n"
                "Dosya Excel'de açıksa kapatıp yeniden deneyin.")
            self.durum_degiskeni.set("CSV kaydedilemedi.")
            return
        self.durum_degiskeni.set(f"CSV kaydedildi: {yol}")

    def qr_cikti(self):
        """Dükkana asılacak QR kodu yazdırılabilir HTML olarak hazırlar.

        QR, dükkânın kendi müşteri sayfasına gider (siteden alınan
        `/d/<kod>` adresi). Ana adres (`sunucu_adresi`) kullanılmaz: o,
        başka (varsayılan) dükkânın sayfası olabilir.
        """
        adres = self.dukkan_sayfasi
        giris_var = bool((self.ayarlar.get("sunucu_anahtari") or "").strip())
        engel = qr_engeli(adres, giris_var)
        if engel:
            messagebox.showwarning("QR kod", engel)
            return
        hedef = yerel_kayit.veri_klasoru().parent / "qr_kod.html"
        try:
            qr_kod.qr_yaz(adres, hedef)
        except (OSError, ValueError) as e:
            messagebox.showerror("QR kod", f"QR sayfası yazılamadı:\n{e}")
            return
        try:
            webbrowser.open(hedef.as_uri())
        except Exception:
            pass
        messagebox.showinfo(
            "QR kod hazır",
            f"QR sayfası açıldı:\n{hedef}\n\n"
            f"QR'ı okutan müşteri şu sayfaya gider:\n{adres}\n\n"
            "Tarayıcıda Ctrl+P ile kâğıda basıp dükkana asabilirsiniz.")

    def pencereyi_kapat(self):
        """Pencere kapanırken arka plan sayıcısına dur sinyali yollar."""
        soru = kapanis_uyarisi(self._yazdirma_suruyor)
        if soru and not messagebox.askyesno("Yazdırma sürüyor", soru):
            return
        self.is_kuyrugu.put(None)
        self._senkron_dur.set()  # sunucu yoklaması dursun
        self.yerel.basilan_dosyalari_temizle()  # basılan yerel kopyalar silinsin
        try:
            self.gecici_klasor.cleanup()
        except Exception:
            pass
        self.kok.destroy()


def main():
    # tkinterdnd2 kuruluysa sürükle-bırak destekli pencere açarız
    if SURUKLE_BIRAK_VAR:
        kok = TkinterDnD.Tk()
    else:
        kok = tk.Tk()
    Uygulama(kok)
    kok.mainloop()


if __name__ == "__main__":
    main()
