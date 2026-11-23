# -*- coding: utf-8 -*-
r"""YAZDIRMA — dosyayı PDF'e çevirip yazıcıya gönderme.

Kural: baskı HER ZAMAN PDF'ten yapılır. Word, PowerPoint ve resimler önce
geçici bir PDF'e çevrilir; böylece tek bir baskı yolu kalır.

Yazıcıya gönderme:
  - SumatraPDF bulunursa: `-print-settings` ile renk, çift yüz, kâğıt,
    kopya ve sıralama ayarları ZORLANIR.
  - SumatraPDF yoksa: **baskı yapılmaz.** Ayarları garanti edemeyen bir
    yola düşmek "yanlış baskı olmaz" kuralına aykırıdır. Çağıran tarafa
    neyin eksik olduğu söylenir.

Bu modül pencere açmaz; test edilebilir düz fonksiyonlar içerir.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import sayac

RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
OFIS_UZANTILARI = {".doc", ".docx", ".ppt", ".pptx"}


class YazdirmaHatasi(Exception):
    """Dosya yazdırma için hazırlanamadığında fırlatılır."""


# ---------------------------------------------------------------------------
# YAZICI LİSTESİ
# ---------------------------------------------------------------------------

def _komut_cikisi(komut, zaman_asimi=20):
    """Bir komutu çalıştırıp standart çıktısını döndürür; hata olursa None.

    Çıktı UTF-8 okunur; Türkçe karakterli yazıcı adları bozulmaz.
    """
    try:
        sonuc = subprocess.run(komut, capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=zaman_asimi,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    if sonuc.returncode != 0:
        return None
    return sonuc.stdout


def yazicilari_ayikla(metin):
    """Komut çıktısındaki yazıcı adlarını temiz bir listeye çevirir.

    Boş satırlar, başlıklar ve tekrarlar atılır. Test edilebilir.
    """
    adlar = []
    for satir in (metin or "").splitlines():
        ad = satir.strip()
        if not ad:
            continue
        if ad.lower() == "name":       # wmic başlığı
            continue
        if ad not in adlar:
            adlar.append(ad)
    return adlar


def yazicilari_listele():
    """Bilgisayardaki yazıcı adlarını döndürür (boş liste: bulunamadı)."""
    cikti = _komut_cikisi([
        "powershell", "-NoProfile", "-Command",
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        "Get-Printer | Select-Object -ExpandProperty Name",
    ])
    adlar = yazicilari_ayikla(cikti)
    if adlar:
        return adlar
    # wmic çıktısı UTF-16'dır; ayrı okunur
    try:
        sonuc = subprocess.run(
            ["wmic", "printer", "get", "name"],
            capture_output=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return []
    metin = sonuc.stdout.decode("utf-16-le", errors="replace") \
        if sonuc.returncode == 0 else None
    return yazicilari_ayikla(metin)


# ---------------------------------------------------------------------------
# YAZDIRMA AYARLARI (SumatraPDF)
# ---------------------------------------------------------------------------

def sumatra_ayarlari(satir, yatay=False):
    """Satırın baskı ayarlarını SumatraPDF'in -print-settings metnine çevirir.

    Örnek: 'duplexlong,fit,monochrome,paper=A4,3x'

    'fit' sayfayı oranı bozulmadan kâğıda sığdırır. Yatay (enine) PDF'ler
    çift yüzde kısa kenardan çevrilir; aksi halde arka yüz baş aşağı çıkar.
    """
    parcalar = []
    if satir.get("baski") == "Çift Yüz":
        parcalar.append("duplexshort" if yatay else "duplexlong")
    else:
        parcalar.append("simplex")
    parcalar.append("fit")
    parcalar.append("color" if satir.get("renk_modu") == "Renkli"
                    else "monochrome")
    kagit = satir.get("kagit") or "A4"
    parcalar.append(f"paper={kagit}")
    try:
        kopya = int(satir.get("kopya") or 1)
    except (TypeError, ValueError):
        kopya = 1
    kopya = max(1, kopya)
    # Kopya sayısı 1 olsa da açıkça gönderilir: komutta yoksa SumatraPDF,
    # PDF'in kendi baskı tercihindeki (/ViewerPreferences NumCopies) ya da
    # sürücünün varsayılan kopya sayısını kullanır.
    parcalar.append(f"{kopya}x")
    if kopya > 1:
        # Kopyalar sayfa sayfa değil, dosya dosya çıksın
        parcalar.append("collate")
    return ",".join(parcalar)


def sayfa_yonu(pdf_yolu):
    """PDF'in çoğunlukla yatay (enine) olup olmadığını söyler.

    Ölçü okunamazsa False döner; sistem tahmin yürütmez, uzun kenar
    varsayılanıyla devam eder.
    """
    try:
        with open(pdf_yolu, "rb") as dosya:      # bozuk dosyada gürültü çıkmasın
            if not dosya.read(5).startswith(b"%PDF"):
                return False
        from pypdf import PdfReader
        okuyucu = PdfReader(str(pdf_yolu))
        yatay = 0
        toplam = 0
        for sayfa in okuyucu.pages:
            kutu = sayfa.mediabox
            genislik, yukseklik = float(kutu.width), float(kutu.height)
            if genislik <= 0 or yukseklik <= 0:
                continue
            # Sayfanın /Rotate değeri görünen yönü değiştirir
            try:
                dondurme = int(sayfa.get("/Rotate", 0) or 0) % 360
            except Exception:
                dondurme = 0
            if dondurme in (90, 270):
                genislik, yukseklik = yukseklik, genislik
            toplam += 1
            if genislik > yukseklik:
                yatay += 1
        return toplam > 0 and yatay * 2 > toplam
    except Exception:
        return False


def sumatra_bul(ayar_yolu=None):
    """SumatraPDF.exe'yi arar: ayarlarda seçilen yol, ortam değişkeni,
    program klasörü, PATH, yaygın yollar."""
    if ayar_yolu and os.path.isfile(ayar_yolu):
        return ayar_yolu
    ortam = os.environ.get("SUMATRAPDF")
    if ortam and Path(ortam).is_file():
        return ortam

    # Uygulamanın (veya EXE'nin) yanında taşınabilir SumatraPDF olabilir
    kok = (Path(sys.executable).parent if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parent)
    for aday in (kok / "SumatraPDF.exe", kok / "SumatraPDF" / "SumatraPDF.exe"):
        if aday.is_file():
            return str(aday)

    yol = shutil.which("SumatraPDF.exe") or shutil.which("SumatraPDF")
    if yol:
        return yol

    for aday in (r"C:\Program Files\SumatraPDF\SumatraPDF.exe",
                 r"C:\Program Files (x86)\SumatraPDF\SumatraPDF.exe",
                 str(Path.home() / "AppData/Local/SumatraPDF/SumatraPDF.exe")):
        if os.path.isfile(aday):
            return aday
    return None


# ---------------------------------------------------------------------------
# PDF'E ÇEVİRME
# ---------------------------------------------------------------------------

def resmi_pdfe_yaz(resim_yolu, hedef):
    """Resmi (çok sayfalı TIFF dahil) tek bir PDF dosyasına yazar.

    Saydam arka plan beyaz kâğıt gibi doldurulur; aksi halde PNG'nin
    saydam alanları baskıda simsiyah çıkar.
    """
    from PIL import Image
    with Image.open(resim_yolu) as resim:
        kareler = []
        try:
            toplam = int(getattr(resim, "n_frames", 1))
        except Exception:
            toplam = 1
        for i in range(toplam):
            resim.seek(i)
            kareler.append(sayac.beyaz_zemine_oturt(resim).copy())
        kareler[0].save(hedef, "PDF", save_all=True, append_images=kareler[1:])
    return hedef


def _word_ile_pdf(ofis_yolu, hedef):
    """Word dosyasını Microsoft Word (COM) ile PDF'e çevirir.

    Makro çalıştırma kapalıdır (AutomationSecurity = 3). Dosya salt-okunur
    açılır; yalnızca PDF olarak kaydedilir.
    """
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    uygulama = None
    try:
        uygulama = win32com.client.DispatchEx("Word.Application")
        uygulama.Visible = False
        uygulama.DisplayAlerts = 0
        try:
            uygulama.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
        except Exception:
            pass
        belge = uygulama.Documents.Open(
            str(ofis_yolu), ReadOnly=True, AddToRecentFiles=False,
            ConfirmConversions=False)
        try:
            # 17 = wdFormatPDF
            belge.SaveAs2(str(hedef), FileFormat=17)
        finally:
            belge.Close(False)
        return hedef
    except Exception as e:
        raise YazdirmaHatasi(f"Microsoft Word dosyayı PDF'e çeviremedi: {e}")
    finally:
        if uygulama is not None:
            try:
                uygulama.Quit()
            except Exception:
                pass
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


def _powerpoint_ile_pdf(ofis_yolu, hedef):
    """PowerPoint dosyasını Microsoft PowerPoint (COM) ile PDF'e çevirir.

    Makro çalıştırma kapalı, dosya salt-okunur ve penceresiz açılır.
    """
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    uygulama = None
    try:
        uygulama = win32com.client.DispatchEx("PowerPoint.Application")
        uygulama.DisplayAlerts = 1  # ppAlertsNone
        try:
            uygulama.AutomationSecurity = 3
        except Exception:
            pass
        sunum = uygulama.Presentations.Open(
            str(ofis_yolu), ReadOnly=True, Untitled=False, WithWindow=False)
        try:
            # 32 = ppSaveAsPDF
            sunum.SaveAs(str(hedef), 32)
        finally:
            sunum.Close()
        return hedef
    except Exception as e:
        raise YazdirmaHatasi(
            f"Microsoft PowerPoint dosyayı PDF'e çeviremedi: {e}")
    finally:
        if uygulama is not None:
            try:
                uygulama.Quit()
            except Exception:
                pass
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


def _ofis_kullanilabilir():
    """Microsoft Office (COM) bu bilgisayarda kullanılabilir mi?"""
    try:
        import win32com.client  # noqa: F401
        return True
    except ImportError:
        return False


def ofis_cevirici_adi(soffice_yolu=None):
    """Hangi çeviricinin kullanılacağını söyler: 'Microsoft Office' /
    'LibreOffice' / None. Sıra: önce Office, sonra LibreOffice.
    Test edilebilir; dosya açmaz."""
    if _ofis_kullanilabilir():
        return "Microsoft Office"
    if soffice_yolu or sayac.libreoffice_bul():
        return "LibreOffice"
    return None


def _office_ile_pdf(ofis_yolu, hedef):
    if ofis_yolu.suffix.lower() in (".doc", ".docx"):
        return _word_ile_pdf(ofis_yolu, hedef)
    if ofis_yolu.suffix.lower() in (".ppt", ".pptx"):
        return _powerpoint_ile_pdf(ofis_yolu, hedef)
    raise YazdirmaHatasi(f"Bu dosya Office ile çevrilemiyor: {ofis_yolu.suffix}")


def _libreoffice_ile_pdf(ofis_yolu, hedef, soffice_yolu):
    gecici = Path(tempfile.mkdtemp(prefix="sayac_cevir_"))
    try:
        sonuc = subprocess.run(
            [soffice_yolu, "--headless", "--convert-to", "pdf",
             "--outdir", str(gecici), str(ofis_yolu)],
            capture_output=True, timeout=300,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        cikan = gecici / (ofis_yolu.stem + ".pdf")
        if sonuc.returncode != 0 or not cikan.exists():
            raise YazdirmaHatasi("LibreOffice dosyayı PDF'e çeviremedi.")
        shutil.move(str(cikan), str(hedef))
        return hedef
    finally:
        # Geçici çıktı klasörü her durumda silinir (zamanla birikmesin).
        shutil.rmtree(gecici, ignore_errors=True)


def ofisi_pdfe_cevir(ofis_yolu, hedef, soffice_yolu=None):
    """Word/PowerPoint dosyasını PDF'e çevirir.

    Sıra: önce Microsoft Office, olmazsa/başaramazsa LibreOffice.
    """
    ofis_yolu = Path(ofis_yolu)
    if soffice_yolu is None:
        soffice_yolu = sayac.libreoffice_bul()

    ofis_hatasi = None
    if _ofis_kullanilabilir():
        try:
            return _office_ile_pdf(ofis_yolu, hedef)
        except YazdirmaHatasi as e:
            if not soffice_yolu:
                raise
            ofis_hatasi = e  # Office başaramadı; LibreOffice'i deneyeceğiz

    if soffice_yolu:
        try:
            return _libreoffice_ile_pdf(ofis_yolu, hedef, soffice_yolu)
        except YazdirmaHatasi as e:
            if ofis_hatasi is not None:
                raise YazdirmaHatasi(
                    f"{ofis_hatasi} (LibreOffice yedeği de başarısız: {e})")
            raise

    if ofis_hatasi is not None:
        raise ofis_hatasi
    raise YazdirmaHatasi(
        "Word/PowerPoint dosyasını PDF'e çevirmek için LibreOffice ya da "
        "Microsoft Office gerekli; ikisi de bulunamadı.")


def pdfe_cevir(yol, hedef_klasor, soffice_yolu=None):
    """Herhangi bir desteklenen dosyayı baskıya hazır PDF'e çevirir.

    PDF zaten PDF'tir; resim ve Office dosyaları geçici klasöre çevrilir.
    Aynı isim çakışmasın diye her dosya kendi alt klasörüne yazılır.
    """
    yol = Path(yol)
    if yol.suffix.lower() == ".pdf":
        return yol

    alt_klasor = Path(hedef_klasor) / f"{yol.stem}_{abs(hash(str(yol.resolve()))) % 10**8}"
    alt_klasor.mkdir(parents=True, exist_ok=True)
    hedef = alt_klasor / (yol.stem + "_baski.pdf")

    if yol.suffix.lower() in RESIM_UZANTILARI:
        return resmi_pdfe_yaz(yol, hedef)
    if yol.suffix.lower() in OFIS_UZANTILARI:
        if soffice_yolu is None:
            soffice_yolu = sayac.libreoffice_bul()
        return ofisi_pdfe_cevir(yol, hedef, soffice_yolu)
    raise YazdirmaHatasi(f"Bu dosya türü yazdırılamıyor: {yol.suffix}")


# ---------------------------------------------------------------------------
# YAZICIYA GÖNDERME
# ---------------------------------------------------------------------------

# Kâğıda basmayan, dosyaya kaydeden "yazıcılar". SumatraPDF sessiz modda
# kaydetme penceresi açamadığı için bunlara baskı hep başarısız olur.
_SANAL_YAZICI_PARCALARI = ("print to pdf", "xps document writer", "onenote",
                           "fax", "faks", "pdf")


def sanal_yazici_mi(ad):
    """Yazıcı adı kâğıda basmayan bir sanal yazıcı mı? (PDF, XPS, OneNote, Faks)"""
    ad = (ad or "").lower()
    return bool(ad) and any(p in ad for p in _SANAL_YAZICI_PARCALARI)


def sumatra_hata_metni(cikti):
    """SumatraPDF çıktısından kendi iç kayıt satırlarını (ParseFlags…) atar."""
    satirlar = [s.strip() for s in (cikti or "").splitlines()]
    return "\n".join(s for s in satirlar
                     if s and not s.startswith("ParseFlags"))


def pdf_yazdir(pdf_yolu, yazici, satir, sumatra_yolu=None):
    """PDF'i yazıcıya gönderir.

    Dönüş: (basarili, mesaj, ayarlar_zorlandi)

    SumatraPDF yoksa baskı YAPILMAZ: ayarları garanti edemeyen bir yola
    düşmek yanlış baskı üretebilir. Çağıran taraf eksik aracı kullanıcıya
    söyler.
    """
    if sumatra_yolu is None:
        sumatra_yolu = sumatra_bul()

    if not sumatra_yolu:
        return (False,
                "SumatraPDF bulunamadı. Baskı yapılmadı: renk, çift yüz, "
                "kâğıt ve kopya ayarları ancak SumatraPDF ile garanti "
                "edilebilir. SumatraPDF.exe'yi programın yanına koyun.",
                False)

    komut = [
        sumatra_yolu, "-print-to", yazici,
        "-print-settings", sumatra_ayarlari(satir, sayfa_yonu(pdf_yolu)),
        "-silent", str(pdf_yolu),
    ]
    try:
        sonuc = subprocess.run(komut, capture_output=True, text=True,
                               timeout=300,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"SumatraPDF çalıştırılamadı: {e}", True
    if sonuc.returncode == 0:
        return True, "SumatraPDF'e gönderildi (ayarlar uygulandı).", True
    ayrinti = sumatra_hata_metni((sonuc.stderr or "") + "\n"
                                 + (sonuc.stdout or ""))
    return (False,
            f"SumatraPDF '{yazici}' yazıcısına basamadı (kod {sonuc.returncode})"
            + (f": {ayrinti}" if ayrinti else
               ". Yazıcı açık ve bağlı mı, adı doğru mu bakın."), True)
