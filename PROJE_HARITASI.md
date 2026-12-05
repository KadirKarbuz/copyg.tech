# PROJE HARİTASI — önce bunu oku

Bu dosya, projeye yeni giren kişi ya da yapay zeka modeli için kısa özettir.
Tüm kodu okumadan önce burayı oku. Yol haritası ve kararlar: `PLAN.md`.

Son güncelleme: 2026-11-19

## Kurallar (her oturum için)

1. **Başlarken:** bu dosyayı, sonra `PLAN.md` içinde üzerinde çalışacağın
   sürümü oku.
2. **Bitirirken,** bu klasörde tek bir dosyayı bile değiştirdiysen:
   - "Değişiklik günlüğü"nün **en üstüne** bir satır ekle.
   - "Şu anki durum" bölümünü güncelle.
   - Etkilenen bölümleri düzelt: "Dosyalar", "Nasıl çalışır", "Bilinen sorunlar".
   - Biten sürüm maddesini `PLAN.md` içinde işaretle.
3. **Testler:** bitirmeden hepsini çalıştır (komut aşağıda). Kalan test varsa
   düzelt ya da "Şu anki durum"a yaz.
4. **Yarım iş:** program açılmaz ya da yarım halde kalacaksa bunu "Şu anki
   durum"a açıkça yaz.
5. Para ve baskı ayarı hesaplayan kod testsiz değiştirilmez. **Önce test,
   sonra düzeltme:** hata önce onu yakalayan bir testle yeniden üretilir.
   Mevcut test silinmez, zayıflatılmaz, atlanmaz. Diğer çalışma kuralları
   `PLAN.md` sonundadır.

6. **Depo (GitHub `KadirKarbuz/copyg.tech`, özel):** `main`'e yalnız proje
   sahibi birleştirir. Her ajan kendi dalında çalışır: Claude `claude/...`,
   DeepSeek `deepseek/duzeltmeler`, VPS ajanı `vps/bakim`. PR'ı Claude açar;
   DeepSeek'in işini Claude inceler ("onaylıyorum" yazmadan birleştirilmez).
   Canlı sunucuya kurulum `main`'den yapılır (VPS'te depo `/root/copyg-repo`
   hep `main`'de kalır; ajanlar ayrı çalışma ağacı kullanır; kurulu kopya
   `/opt/copyg/v4`). Gizli değerler (`ayarlar.json`, anahtar, şifre),
   `sunucu/veri/`, `*.db`, program paketi ve yedekler depoya girmez; commit
   öncesi `git diff --cached` gizli bilgi için taranır.

7. **Düzeltme planı (1.0'a kadar, 2026-11-19 kabul):** yalnız
   `gorevler/BENIOKU.md`'deki işler yapılır; yeni özellik eklenmez.
   DeepSeek ve VPS ajanı kendi listelerini (`gorevler/DEEPSEEK.md`,
   `gorevler/VPS.md`) sırayla bitirip tek rapor verir; Claude her adımda
   proje sahibinin izniyle ilerler.

Günlük satırı biçimi: `tarih — kim — ne değişti (hangi dosyalar)`.
Yalnızca okuma yapan oturum satır eklemez.

## Şu anki durum (2026-11-22)

Tek güncel liste; aşağıdaki maddeler eski durum notlarının yerine geçer.

- **Düzeltme planı (2026-11-19).** 19 Kasım incelemesinin bulguları 35
  göreve bağlandı; kartlar ve kararlar `gorevler/` (`BENIOKU.md`). Faz 0,
  Faz 1 (C1–C5) ve Faz 2'nin Claude işleri (C6–C9) `main`'de (PR #2, #3).
  **D1–D13 bitti, PR bekliyor** (22 Kasım kararıyla DeepSeek yerine Claude
  yaptı): ZIP içindekiler ayrı sayılır ve eski `/api/yukle` kapanır (D1),
  seçili işlerin toplamı (D2), eski yerel kayıt budaması (D3), site notu
  HATA'yı silmez (D4), LibreOffice geçici klasörü (D5), yazdırma sürerken
  kapatma sorusu (D6), panelde A3 çarpanı (D7), "foto" gizli (D8), resimli
  adımlar (D9), elle eklenen işe E-numarası (D10), `hata.log` (D11),
  kullanım notları (D12), belge tutarlılığı (D13); `main`'de (PR #4).
  **VPS listesi (V1–V6) bitti** (2026-11-22, `gorevler/RAPOR_VPS.md`): eski
  anahtar ve varsayılan dükkân kapandı, deneme hesapları ve eski müşteri
  verisi silindi, gece yedeği (01:30 UTC, 7 gün), 2 GB takas. Canlıya
  kurulum yapıldı (`00904c1`, `gorevler/RAPOR_KURULUM.md`). Hostinger yedeği
  ve UptimeRobot izlemesi kullanıcı kararıyla şimdilik ertelendi. P1: sayım
  evde; gerçek baskı dükkânda (kullanıcının bilgisayarında yazıcı yok).
  Bekleyen: P1 baskı, P2–P5.
- **Testler (2026-11-22): 343, hepsi geçiyor** (test_hesap 86, test_yazdir
  21, test_baglanti 27, test_ayarlar 34, test_dukkan 34, sunucu.test_sunucu
  53, sunucu.test_dukkan 88; JS testleri için `COPYG_NODE`). Program sanal
  ekranda açıldı (QR, silinenler, Ayarlar kaydı, seçili toplam, E-numarası,
  Tk hatasının `hata.log`a yazılması); müşteri, giriş ve panel sayfaları
  Chromium'da yerel sunucuyla denendi. Gerçek yazıcı ve Windows denemesi
  yapılmadı.
- **Canlıya kurulum gerekiyor:** `main`'deki sunucu dosyaları (Faz 1, Faz 2,
  D1, D7, D8, D9: `sunucu.py`, `site/panel.*`, `site/diller.js`,
  `site/fiyat.js`, `site/uygulama.js`, `site/giris.html`, `site/hesap.js`,
  `site/index.html`, `site/stil.css`). Yeni veritabanı sütunları açılışta
  kendiliğinden eklenir. D1'den sonra `ana_sayfa_varsayilan_dukkan` false
  iken eski `/api/yukle` 404 döner (V1 bunu false yapar). Program paketi
  (EXE) P-adımlarında yenilenir; renk kuralı sitede ve programda aynı anda
  değişmeli.
- **Site sürüm 4 yayında; kaynağı artık bu depodaki `sunucu/`.** copyg.tech
  `copyg-v4.service` ile `/opt/copyg/v4/sunucu` altından çalışıyor (Caddy →
  127.0.0.1:8766). 2026-11-19'da depodaki `sunucu/` canlı sürüm 4 koduyla
  değiştirildi (pdf.js 6.5.438 `sunucu/site/vendor/pdfjs/` dahil). Sunucu
  ayrıntıları, API sözleşmesi, geçiş/geri dönüş: `VPS_KURULUM.md`.
- **Program ⇄ site sözleşmesi sürüm 4.** Giriş `POST /api/program/giris`
  (e-posta + şifre + cihaz adı) cihaza özel anahtar döndürür; anahtar
  `ayarlar.json`a yazılır, **şifre hiçbir yere kaydedilmez**. Çıkış
  `POST /api/program/cikis`. Giriş yokken program tam çalışır; yoklama kapalı
  ve alt satır "Siteden dosya almak için giriş yapın" der. 401/403'te yoklama
  durur, neden gösterilir.
- **Fiyatlar programdan yönetilir.** Açılışta ve fiyat değişince
  `PUT /api/dukkan/fiyatlar` gönderilir (dört fiyat + `dosya_tamami_renkli` +
  `a3_carpani`; metin alanı yok).
- **Hizmetler/açık/duyuru için site paneli kaynaktır.** Program açılışta ve
  girişten sonra `GET /api/dukkan` ile bunları okur ve `ayarlar.json`a yazar;
  Ayarlar → Hizmetler sekmesi bu değerleri gösterir. Siteye
  `PUT /api/dukkan/hizmetler` yalnız kullanıcı Ayarlar'da hizmetleri değiştirip
  kaydettiğinde gider; açılışta gönderilmez.
- **A3 fiyatı.** `fiyatlar.json` → `a3_carpani` (yoksa 2); A3 tutarı A4 tutarı
  × çarpan; 0/negatif reddedilir. Kasa özeti ve CSV bu tutarı gösterir.
- **Adres kuralı.** Şema yazılmamış adrese `https://` eklenir. Girişte
  `http://` yalnız `127.0.0.1`/`localhost` için kabul edilir; başka http
  adreste "Güvenli olmayan adres" hatası verilir.
- **Ayarlar penceresi.** Fiyatlar (örnek hesap + A3), Yazıcılar (Windows
  listesi), Sunucu (adres, e-posta/şifre girişi, çıkış, yoklama, bağlantı
  denemesi), Hizmetler (7 hizmet + açık/kapalı + duyuru), Görünüm (yazı,
  tema, sütunlar), Araçlar (SumatraPDF/LibreOffice/Office yolu).
  Kaydetme atomik; bilinmeyen anahtarlar korunur; program kapanmadan uygulanır.
- **Çalışan program.** Sayım, renk kontrolü, dosya başına kopya/tek-çift
  yüz/renk/A4-A3, toplam ve CSV, "BASILDI" işareti, siteden iş indirme
  (indir → doğrula → sunucudan sil), QR kod çıktısı, Office→LibreOffice PDF
  çevirme. Gerçek yazıcıya baskı SumatraPDF olmadığı için bu bilgisayarda
  denenmedi; LibreOffice kurulu, Microsoft Office kurulu değil.
- **Testler:** `python -m unittest test_hesap test_yazdir test_baglanti
  test_ayarlar test_dukkan sunucu.test_sunucu` → **197 test**, hepsi geçiyor
  (2026-11-18). Dağılım: test_hesap 66, test_yazdir 17, test_baglanti 14,
  test_ayarlar 25, test_dukkan 25, sunucu 50. **2026-11-19:** sunucu
  testleri 102'ye çıktı (`sunucu.test_sunucu` 50 + `sunucu.test_dukkan` 52;
  VPS'te geçti; JS testleri için `node` gerekir, `COPYG_NODE` ile verilir).
  Program testleri VPS'te `pypdf`/`pypdfium2` olmadığı için çalışmadı; en son
  Windows'ta 2026-11-18'de geçmişti.
- **EXE ve paket (2026-11-18).** PyInstaller 6.22.3 ile `sayac_gui.spec`
  derlendi (yaklaşık 29 MB, `pywin32` + `cryptography` dahil);
  `dist/sayac_gui.exe` ve kaynak program açılış denemesinde çökmedi.
  `fotokopi-sayac-tasinabilir/` ve `.zip` yeni EXE ile yenilendi; içindeki
  `ayarlar.json`da anahtar ve şifre alanı boştur. Gizli anahtar yalnız
  kökteki `ayarlar.json`da durur.
- **Kurulu Python paketleri:** `pywin32 312`, `cryptography 50.0.2`,
  `cffi 2.1.1`, `pycparser 3.12`.
- **Bekleyenler:** dükkan sahibinin canlı siteye gerçek girişi ve fiyatların
  sitede görünmesinin doğrulanması; SumatraPDF ile gerçek baskı; Office COM
  yolunun Office'li makinede denenmesi; QR kodun telefondan okutulması.
  Baskı doğruluğu ayrı bir görev olarak sonraya bırakıldı.
- **Belgeler:** dışarıya gösterilecek özet `belgeler/GENEL_RAPOR.pdf`;
  sunucunun ayrıntılı özeti `belgeler/copyg-tech-sunucu-ozeti.pdf`.

## Temizlik planı (2026-11-17, İPTAL EDİLDİ)

**Kullanıcı kararı: bu plan uygulanmayacak.** Dosyalar taşınmadı, klasör
düzeni olduğu gibi kalıyor. Aşağıdaki hedef düzen yalnızca tarihî kayıttır;
yeni oturumlar buna göre taşıma yapmamalıdır.

Amaç: kullanıcının takip edebileceği düzen. **Tek ana not dosyası bu dosyadır**;
diğer notlar `belgeler/` altına gider. Hedef düzen:

    fotokopi-sayac/
      PROJE_HARITASI.md      tek ana dosya (özet, durum, günlük)
      CLAUDE.md              yapay zekâ için kısa yönerge
      program/               dükkan programı
        sayac.py  sayac_gui.py  yazdir.py  qr_kod.py
        sunucu_istemci.py  sunucu_senkron.py  yerel_kayit.py
        ayarlar.json  fiyatlar.json  sayac_gui.spec
        KULLANIM.txt  KURULUM_NOTU.txt
        program_verisi/      gelen müşteri dosyaları (dokunma)
        testler/             test_hesap.py  test_yazdir.py  test_baglanti.py
      sunucu/                yerel deneme/test kopyası (canlı kod VPS'te)
        gonderim/            eski gönderim paketleri (artık kullanılmıyor)
      dagitim/               dükkana gidecek klasör ve .zip
      belgeler/              PLAN.md  VPS_KURULUM.md  GENEL_RAPOR.pdf
                             copyg-tech-sunucu-ozeti.pdf  GUNLUK_ARSIVI.md
      arsiv/                 artık kullanılmayanlar

Kurallar:

1. Önce bütün testleri çalıştır; sayıyı not et. Sonunda aynı sayı geçmeli.
2. Hiçbir şeyi silme; kullanılmayanı `arsiv/` altına taşı. İstisna:
   `__pycache__/`, `build/`, `dist/` yeniden üretilir, silinebilir.
3. `arsiv/` adayları: `VPS_PROMPT.txt`, `VPS_GUNCELLEME_2026-11-16.txt`,
   `renk_testi.py`, `test_ekleme.py`, `sayac_sonuc.csv`, `qr_kod.html`,
   `sunucu/gonderim/` altındaki 2026-11-16 (ilk) paket.
4. `ayarlar.json` içindeki `sunucu_anahtari` değerini yazdırma, günlüğe ya da
   başka dosyaya kopyalama. `program_verisi/` müşteri dosyasıdır: içeriğini
   açma, arşive taşıma; yalnızca klasörüyle birlikte yeni yerine taşı.
5. Taşıma sonrası içe aktarmaları, `sayac_gui.spec` yollarını, programın
   `ayarlar.json` / `fiyatlar.json` / `program_verisi` / `SumatraPDF.exe`
   aradığı yolları ve `KULLANIM.txt`'yi düzelt. Program hem `python` ile hem
   EXE olarak yanındaki dosyaları bulmalı.
6. Bu dosyanın günlüğünde 15 Kasım ve öncesini `belgeler/GUNLUK_ARSIVI.md`'ye
   taşı; "Şu anki durum"u tek ve güncel bir listeye indir; "Dosyalar"
   tablosunu yeni düzene göre yaz.
7. Bitince: testler, programın açılışı, günlüğe bir satır.

## Proje nedir

Fotokopi dükkanı için self servis sipariş sistemi: müşteri dosyasını bir web
sayfasından gönderir, dükkandaki program sayar, çalışan onaylayıp yazdırır.
Bugün yalnızca dükkan programı var. Dil: Python 3.13, arayüz: tkinter,
hedef: Windows. Dükkan, makine ve müşteri bilgileri ile teknik kararlar
`PLAN.md` içindedir.

## Dosyalar

| Dosya | Ne işe yarar |
|---|---|
| `PLAN.md` | Hedef, makineler, teknik kararlar, sürümler, açık sorular |
| `PROJE_HARITASI.md` | Bu dosya: özet, şu anki durum, günlük |
| `VPS_KURULUM.md` | VPS'te (copyg.tech) ne kurulduğu, oradaki ayarlar ve açık sorunlar |
| `VPS_PROMPT.txt` | Depoda yok (bilerek dışarıda; `.gitignore`). Eski VPS kurulum promptuydu |
| `araclar/paket_yap.ps1` | Windows'ta program paketini tek komutla derler: test → EXE → klasör (EXE, fiyatlar.json, notlar, SumatraPDF) → ZIP + SHA-256; yalnız temiz `main`'den |
| `gereksinimler-test.txt` | Program testleri için Python paketleri ve sürümleri (`pip install -r`) |
| `belgeler/` | Eski tarihli PDF raporlar; hangisinin eski olduğu `belgeler/BENIOKU.md`'de |
| `gorevler/` | Düzeltme planı (1.0'a kadar): `BENIOKU.md` özet ve kararlar; DeepSeek (`DEEPSEEK.md`, `D0`–`D13`) ve VPS ajanı (`VPS.md`, `V1`–`V6`) görev kartları; ajan raporları |
| `CLAUDE.md` | Yapay zeka oturumları için kısa yönerge; bu dosyaya yönlendirir |
| `sayac.py` | Çekirdek: sayfa sayma, renk kontrolü, kâğıt ölçüsü, fiyat, baskı özeti, komut satırı sürümü |
| `yazdir.py` | Yazdırma: PDF'e çevirme, yazıcı listesi, SumatraPDF ile baskı |
| `sayac_gui.py` | Pencereli sürüm; `sayac.py` ve `yazdir.py` fonksiyonlarını kullanır; Ayarlar düğmesi, tema/yazı/sütun uygulama, sunucu bildirimi |
| `ayar_yonetimi.py` | Ayarların/fiyatların doğrulanması, atomik yazılması, bilinmeyen anahtarların korunması, örnek fiyat, siteye gönderilecek paketler, `tahmini_fiyat` karşılaştırması (pencere açmaz) |
| `ayarlar_penceresi.py` | Sekmeli tkinter Ayarlar penceresi: Fiyatlar, Yazıcılar, Sunucu, Hizmetler, Görünüm, Araçlar |
| `sunucu/sunucu.py` | **Canlı sürüm 4 kaynağı** (VPS'e buradan kurulur): müşteri sayfası, dükkan kaydı/onayı, panel, yönetim, program uçları, SQLite (`veri/copyg.db`) |
| `sunucu/ayarlar.ornek.json` | Örnek ayar (anahtar boş); `ayarlar.json` adıyla kopyalanır. `ayarlar.json` depoya girmez |
| `sunucu/site/` | Sayfalar (`index`, `kayit`, `giris`, `panel`, `yonetim`, `program`, `tanitim`), `ortak.js`, `fiyat.js` (fiyat + renk kuralı, Python ile birebir; gönderim bilgisi ve "Gönder" düğmesi kuralı), `diller.js` (5 dil, RTL), `vendor/pdfjs/` (pdf.js 6.5.438) |
| `sunucu/veri/` | Canlıda üretilir (`copyg.db`, `dosyalar/`); depoya girmez |
| `sunucu_istemci.py` | Sunucuyla konuşan küçük istemci: iş listesi, dosya indirme (parça parça), silme; `giris_yap` / `cikis_yap` (cihaz anahtarı), `dukkan_bilgisi`, `fiyatlari_gonder`, `hizmetleri_gonder`; 401/403'te `YetkiHatasi` + `durum` |
| `sunucu_senkron.py` | İndir → doğrula → sunucudan sil akışı; silinemeyeni sonraki yoklamada yeniden dener; üst üste hatada `alinamayan` listesi + artan bekleme |
| `yerel_kayit.py` | Gelen işlerin yerel kopyası (`program_verisi/`) ve `baski_kayitlari.log` |
| `qr_kod.py` | Dış kütüphane olmadan QR üretimi + yazdırılabilir HTML |
| `sunucu/test_sunucu.py`, `sunucu/test_dukkan.py`, `sunucu/qrkod.py` | Sunucu testleri (50 + 84; fiyat/renk/gönderim JS = Python, iş alan bilgisayar, şifre sıfırlama, iki adımlı doğrulama); saf Python QR üretici |
| `test_baglanti.py` | Bağlantı, yerel kayıt, silme tekrarı, hata seyreltme, uçtan uca yükle-indir-sil, QR, silinenler klasörü, iki bilgisayar testleri (20) |
| `sunucu/program/` | Programı indir paketi canlıda buraya konur (zip + `surum.json`, depoya girmez) |
| `fiyatlar.json` | Fiyatlar: `tek_yuz`, `tek_yuz_renkli` YÜZ başına; `cift_yuz`, `cift_yuz_renkli` YAPRAK başına; `dosya_tamami_renkli` (varsayılan `false`); `a3_carpani` (varsayılan 2, 0/negatif reddedilir) |
| `ayarlar.json` | Yazıcı adları, sunucu adresi/anahtarı (gizli; değeri burada yazılmaz, boşsa bağlantı başlamaz), `sunucu_yoklama_saniye`; ayrıca `tema`, `yazi_boyutu`, `gorunen_sutunlar`, `renk_esigi` (artık uygulanmaz; eski dosyalar için okunur), `hizmetler`, `dukkan_acik`, `duyuru`, `sumatra_yolu`, `libreoffice_yolu`. Eksik anahtar varsayılanıyla okunur; bilinmeyen anahtar yazarken korunur |
| `test_hesap.py` | Para, yaprak, renk modu, renk uyarısı, kâğıt kararı, saydamlık, kasiyer özeti, ayarlar, fiyat dosyası, A3 çarpanı, hizmet anahtarı göçü, sütun, CSV, kuyruk, QR engeli, silme uyarısı, küçük renk kuralı (program = site) testleri (80) |
| `test_yazdir.py` | Baskı ayar metni, `collate`, yatay/dikey/`/Rotate` yön, yazıcı listesi, SumatraPDF yoksa baskı reddi, saydam PNG, PDF'e çevirme testleri (19); yazıcıya göndermez |
| `test_ayarlar.py` | Ayar/fiyat doğrulama, atomik yazma, bilinmeyen anahtar koruma, eski sürüm dosyası, örnek hesap, A3 çarpanı, renk eşiği, araç yolu, Office→LibreOffice sırası, site fiyatı notu, site fiyatları (28) |
| `test_dukkan.py` | Yerel sahte HTTP sunucusuyla sözleşme 4: fiyat/hizmet PUT gövdeleri, `GET /api/dukkan`, giriş/çıkış ve `X-Anahtar`, 400/401/403/404/429, https varsayılanı, güvensiz http reddi, sitedeki hizmet ayarlarının korunması, QR adresi, iş alan rolü (34); dış ağa çıkmaz |
| `test_ekleme.py` | Elle çalıştırılan deneme; `..\ornekler` klasörünü ister |
| `renk_testi.py` | PDF'in her sayfası için en büyük renk farkını ve renkli alanın binde oranını yazan teşhis aracı (`R` = renkli sayıldı) |
| `sayac_gui.spec` | PyInstaller ayarı (tek dosya EXE, konsolsuz) |
| `KULLANIM.txt`, `KURULUM_NOTU.txt` | Kullanıcıya yönelik notlar |
| `dist/`, `build/`, `fotokopi-sayac-tasinabilir/`, `.zip` | Derleme çıktıları; elle düzenlenmez |

## Nasıl çalışır

1. Dosyalar toplanır (klasör alt klasörleriyle taranır).
2. Her dosya için `sayac.sayfa_say()` →
   `(sayfa, renkli, yöntem, tahmini_mi, uyari)`:
   - **PDF:** sayfa `pypdf` ile; renk için her sayfa `pypdfium2` ile küçük
     resme çevrilir.
   - **Resim** (jpg, png, tif): 1 sayfa; çok sayfalı TIFF'te kare sayısı.
   - **Word / PowerPoint:** önce PDF'e çevrilir; sıra **önce Microsoft
     Office, olmazsa/başaramazsa LibreOffice**'tir. Çevrilirse sayfa, renk ve
     kâğıt o PDF'ten okunur. Çevirici
     yoksa Word (Word COM → dosya içi bilgi, TAHMİNİ), `.pptx` dosya içi
     slayt sayısı, `.ppt` ise LibreOffice ile sayılır; renk bakılamaz,
     `uyari` yazılır ve satır `BASILAMAZ` olur.
3. Renk kuralı (`resim_renkli_mi`, karar S2): sayfa gri tonlu haliyle
   karşılaştırılır; R, G, B'den biri grisinden `RENK_ESIGI` (20) fazla ayrılan
   piksel renklidir. Renkli piksellerin oranı binde `RENKLI_ALAN_BINDE` (5,
   yani %0,5) değerini **geçerse** sayfa renklidir; kırmızı bir sayfa
   numarası ya da bir iki renkli harf sayfayı renkli yapmaz. Müşteri sayfası
   (`sunucu/site/fiyat.js` → `pikselRenkliMi`) aynı kuralı kullanır; testler
   ikisini karşılaştırır. Eşik sabittir; Ayarlar'daki eşik alanı kaldırıldı
   (`renk_esigi_ayarla` yalnız deneme/teşhis için durur).
4. Kâğıt kararı (`kagit_karari`): PDF'te ilk sayfanın ölçüsü, resimde DPI
   bilgisi. A4/A3 tanınır. A4'e yakın/küçük ölçü (Letter, 16:9 slayt)
   **sessizce A4** sayılır. Yalnız A4'ten belirgin büyük ve A3 olmayan ölçü
   (SRA3 vb.) `A4*` + `uyari` üretir. Office dosyasında ölçü, varsa çevrilmiş
   PDF'ten okunur.
5. Baskı rengi (`renk_modu`): sayım bitince otomatik seçilir — dosyada renkli
   sayfa varsa "Renkli", yoksa "Siyah-Beyaz". Kullanıcı değiştirebilir.
6. `sayac.hesapla(satir, fiyatlar)`:
   - yüz = sayfa × kopya
   - yaprak = tek yüzde yüz; çift yüzde yukarı yuvarlanmış(sayfa / 2) × kopya
   - `renk_modu` "Siyah-Beyaz" ise hiçbiri renkli değil. "Renkli" ise
     **varsayılan olarak yalnız gerçekten renkli sayfalar** renkli fiyattan,
     kalanlar siyah-beyaz fiyattan sayılır; `fiyatlar.json` içindeki
     `dosya_tamami_renkli: true` ise dosyanın tüm yüzleri renkli sayılır.
     Boşsa algılanan renkli sayfa sayısı kullanılır.
   - **tek yüz fiyatı YÜZ, çift yüz fiyatı YAPRAK başınadır.** Çift yüzde
     yaprak fiyatı iki yüze paylaştırılır (fiyat / 2); son yaprağın boş yüzü
     ücretlendirilmez.
   - fiyat = renkli yüz × renkli fiyat + kalan yüz × siyah-beyaz fiyat
7. Kasiyer özeti: `sayac.baski_ozeti` toplamları verir; `sayac.baski_satirlari`
   her seçeneği (A4/A3 × siyah-beyaz/renkli × tek/çift yüz) ayrı satır
   yapar. Tek yüzde sayı **yüz**, çift yüzde **yaprak** (yarım yaprak
   olabilir) cinsindendir. Bu satırlar hem onay penceresinde hem alt
   toplamların altında görünür.
8. Yazdırma (`yazdir.py`), seçili satırlar için ve onay sorularak:
   - `pdfe_cevir`: PDF aynen kullanılır; resim Pillow ile (saydam alan beyaz
     kâğıda oturtulur), Word/PowerPoint **önce Microsoft Office (COM, makro
     kapalı), olmazsa LibreOffice** ile geçici PDF'e çevrilir. Program dosya
     eklenirken Office dosyasını bir kez çevirir; sayım, renk, kâğıt ve
     baskı aynı PDF'ten yapılır. Çevirici yoksa satır tahmini sayılır ve
     `BASILAMAZ` işaretlenir.
   - `pdf_yazdir`: SumatraPDF çağrılır:
     `-print-to <yazıcı> -print-settings "<simplex|duplexlong|duplexshort>,fit,<color|monochrome>,paper=<A4|A3>,<N>x[,collate]" -silent`
     `fit` sayfayı oranı bozulmadan kâğıda sığdırır. Kopya sayısı her zaman
     gider (`1x` dahil): yoksa SumatraPDF PDF'in kendi kopya tercihini ya da
     sürücünün varsayılanını kullanır. Birden çok kopyada `collate` eklenir. PDF çoğunlukla yataysa (enine, `/Rotate` dahil)
     çift yüzde `duplexshort` gönderilir ki arka yüz ters çıkmasın
     (`sayfa_yonu`; ölçü okunamazsa uzun kenar varsayılır).
   - **SumatraPDF yoksa baskı yapılmaz** ("printto" yedeği kaldırıldı);
     "Yazdır"a basınca eksik araç açıkça söylenir.
   - Yazıcı listesi PowerShell `Get-Printer` ile UTF-8 okunur, olmazsa
     `wmic` UTF-16 ile; liste **arka planda** yüklenir, pencere donmaz.
     `ayarlar.json` içindeki yazıcı adı varsa o seçilir.
   - Renkli iş, `ayarlar.json`'da siyah-beyaz yazıcı olarak tanımlı yazıcıya
     gönderiliyorsa ayrıca sorulur.
   - Başarıyla gönderilen satırlar "BASILDI" olur (yeşil); bu renk
     "Uygula" ve "Fiyatları Yenile"den sonra da korunur. Aynı dosya ikinci
     kez seçilirse program ayrıca sorar.
9. Sorunlar sessiz kalmaz: satırda `not` (HATA / TAHMİNİ / desteklenmiyor),
   `uyari` ve `renk_uyarisi` ayrı tutulur; `not_metni` hepsini "Not"
   sütununda birleştirir. `renk_uyarisi`: "Renkli" seçili ama dosyada renkli
   sayfa yoksa kasiyer uyarılır (`sayac.renk_uyarisi`). Fiyat dosyası hataları
   `fiyatlar_yukle(uyarilar)` ile çağırana döner; CSV yazma hatası yakalanır.
10. Sonuç tabloda gösterilir ve CSV'ye yazılır (`;` ayırıcı, `utf-8-sig`).

Sayılamayan dosya programı durdurmaz; "Not" sütununda `HATA: ...` olarak kalır.

## Yükleme sunucusu nasıl çalışır

Sürüm 4 (çok dükkân). Ayrıntı, API sözleşmesi ve bakım komutları:
`VPS_KURULUM.md`.

1. `sunucu/sunucu.py` yalnız standart kütüphaneyle çalışır; ayarları
   `sunucu/ayarlar.json`dan okur (port, sınırlar, `silme_saati` vb.).
   Veriler SQLite'ta: `veri/copyg.db`; dosyalar `veri/dosyalar/d<dükkân>/<iş>/`.
2. Dükkân `copyg.tech/kayit`tan kaydolur; yönetici `/yonetim`den onaylar.
   Dükkân panelinde (`/panel`) açık/kapalı, duyuru, hizmetler, QR, bağlı
   cihazlar ve "işleri bu bilgisayar alsın" seçimi vardır.
3. Müşteri dükkânın sayfasını açar: `/d/<kod>` (QR buraya gider). Sayfa
   dosyaları tarayıcıda tarar, tahmini fiyatı gösterir ve
   `POST /api/d/<kod>/yukle` ile gönderir. Dosya türü, içerik imzası, şifre,
   ZIP güvenliği (yol kaçışı, şişme) denetlenir; bir gönderim tek sıra
   numarası alır (gün başına sıfırlanır).
4. Dükkân programı e-posta/şifreyle giriş yapıp cihaza özel bir anahtar
   alır (`X-Anahtar`); işleri yalnız "iş alan" bilgisayar indirir. İş
   indirilince sunucudan silinir.
5. Arka plan temizliği `silme_saati` (24 saat) geçen işleri, dosyalarını ve
   süresi dolmuş oturumları siler. IP ve dükkân başına gönderim sınırları
   bellekte tutulur; kişisel veri saklanmaz.

## Veri yapısı

Her dosya bir sözlüktür ("satır"): `dosya, tur, sayfa, renkli, kopya, baski,
renk_modu, kagit, kagit_tahmini, yuz, renkli_yuz, yaprak, fiyat, yontem, not,
uyari, renk_uyarisi, basildi` (pencereli sürümde ayrıca `tam_yol`, `iid`,
`pdf_yolu`, `basilamaz`, `sunucu_id`, `site_fiyati`).

Tablo sütunları `sayac.SUTUNLAR` içindedir (15 sütun): Sıra, Durum, Dosya,
Tür, Sayfa, Renkli, Baskı Rengi, Baskı, Kâğıt, Kopya, Yüz, Yaprak, Fiyat,
Yöntem, Not. Ayarlar > Görünüm'den hangilerinin görüneceği seçilir.

## Pencereli sürümün yapısı

- Sayım için tek arka plan iş parçacığı (`_sayici_isi`) dosyaları
  `is_kuyrugu`'ndan alıp sayar.
- Yazdırma ayrı bir iş parçacığında çalışır (`_yazdirma_isi`).
- İkisinin de sonucu `sonuc_kuyrugu` ile ana pencereye döner; `_kuyruk_isle`
  100 ms'de bir işler. Arayüze yalnızca ana iş parçacığı dokunur.
- Aynı dosya iki kez eklenmez (`yol_anahtari`).
- Sunucu işi üst üste indirilemezse `_sunucudan_alinamadi` çağrısı tabloya
  yer tutucu satır koyar (`Durum`: "Sunucudan alınamadı", `Not`: "HATA: sunucudan
  alınamadı"); satırın dosyası yoktur, yazdırmaya seçilirse atlanır. İndirme
  sonradan başarılı olursa `_alinamayan_satiri_kaldir` yer tutucuyu siler.
- Geçici baskı PDF'leri `gecici_klasor` içinde durur; pencere kapanınca silinir.
- **Ayarlar:** "Ayarlar" düğmesi `AyarlarPenceresi`'ni açar. Pencere yalnız
  alanları toplar; doğrulama ve yazma `ayar_yonetimi` içindedir (testli).
  Kaydetmede fiyatlar ve ayarlar sırayla atomik yazılır; sonra
  `Uygulama.ayarlari_uygula` tüm satırları yeniden hesaplar, tema/yazı/sütunu
  uygular, yazıcı ve sunucu ayarları değiştiyse ilgili arka plan
  işini yeniden kurar. Fiyat/hizmet paketi siteye 3 denemeye kadar gönderilir;
  başarısızlık alt durum satırında yazar.
- **Çok dükkan:** Anahtar dükkana özeldir. Açılışta bir kez `GET /api/dukkan`
  sorulur; ad gelirse alt satırda gösterilir. Gelen işin `tahmini_fiyat`
  değeri `site_fiyati` olarak satırda tutulur; sayım sonrası programın fiyatı
  farklıysa Not sütununa yazılır (yeniden hesapta metin birikmez).

## Çalıştırma, test ve derleme

    python sayac_gui.py                          pencereli sürüm
    python sayac.py "KLASOR" --cift --kopya 3    komut satırı
    python -m unittest test_hesap test_yazdir test_baglanti \
        test_ayarlar test_dukkan sunucu.test_sunucu sunucu.test_dukkan
                                                 tüm testler (JS için COPYG_NODE)
    python -m unittest sunucu.test_sunucu        yalnız sunucu testleri
    python sunucu/sunucu.py                      yükleme sunucusu (yerel)
    pyinstaller sayac_gui.spec                   EXE → dist/sayac_gui.exe
    powershell -ExecutionPolicy Bypass -File araclar\paket_yap.ps1 -Surum 2.1.0
                                                 Windows'ta tam paket: test + EXE + ZIP + SHA-256

Test paketleri: `gereksinimler-test.txt`. Python paketleri: `pypdf`, `pypdfium2`, `Pillow`, `olefile`, `tkinterdnd2`,
`pywin32` (312, Word/PowerPoint COM), `cryptography` (50.0.2; `cffi` 2.1.1,
`pycparser` 3.12). Son ikisi 17 Kasım'da kuruldu ve EXE'ye dahil.

Dış araçlar:

- **SumatraPDF:** baskı ayarlarının tutması için gerekir. `SUMATRAPDF` ortam
  değişkeni, programın yanındaki `SumatraPDF.exe`, PATH ve bilinen kurulum
  klasörlerinde aranır.
- **LibreOffice veya Microsoft Office:** Word/PowerPoint'i PDF'e çevirmek
  için (biri yeterli; ikisi de yoksa o dosyalar basılamaz).

Dağıtım kararı: dükkan bilgisayarına Python kurulmaz; program EXE olarak,
SumatraPDF, `fiyatlar.json` ve `ayarlar.json` ile aynı klasörde gider.

## Varsayımlar (karar verirken seçilenler)

- **Sözleşme sürüm 4 (17 Kasım'da kullanıcı verdi; artık varsayım değil).**
  - `POST /api/program/giris` `{"eposta","sifre","cihaz"}` → `anahtar` +
    `dukkan`; anahtar başlıksız gönderilir.
  - `POST /api/program/cikis` anahtarı sunucudan siler; 401 "zaten çıkılmış"
    sayılır.
  - `GET /api/dukkan` → bilgi `dukkan` nesnesinin içinde; 404'te ad boş kalır
    ve bağlantı çalışır sayılır.
  - `PUT /api/dukkan/fiyatlar` gövdesi tam olarak dört fiyat +
    `dosya_tamami_renkli` + `a3_carpani`.
  - `PUT /api/dukkan/hizmetler` gövdesi `{"hizmetler": {sb, renkli, tek,
    cift, A4, A3, foto}, "acik": bool, "duyuru": "..."}`; kısmi güncelleme
    kabul edilir, duyuru 200 karakterde kesilir.
  - Hata gövdesi her yerde `{"basarili": false, "hata": "..."}`. 401 geçersiz
    anahtar; 403 onaysız dükkan (`durum`: `bekliyor` / `reddedildi` /
    `askida`).
  - Gelen iş kaydında müşteri seçimleri `ayar` nesnesindedir (`kopya`,
    `baski`: `cift`/`tek`, `renk`: `renkli`/`sb`, `kagit`: `A4`/`A3`);
    tahmini fiyat `tahmini_fiyat` alanındadır. Bunlar yoksa satır bugünkü
    varsayılanlarla açılır.
  - **Yerel sunucu eski yolları da kabul eder** (`/api/dosya/<id>`,
    `/api/durum/<id>`) ama istemci artık `/api/is/<id>/dosya` ve
    `/api/is/<id>/durum` kullanır. Canlıda sürüm 4 çalışıyor;
    gerçek girişle fiyatların sitede görünmesi doğrulanacak.
- **Ayarlar dosyası ileri sürüm uyumlu:** kaydetmede dosya okunur, yalnız
  pencere alanları güncellenir, bilinmeyen anahtarlar (`_aciklama` dahil)
  olduğu gibi kalır. Eski dosyalarda yeni anahtarlar yoksa varsayılan gelir;
  bozuk değer uyarı üretip varsayılana döner. Ayarlar penceresinin alan
  işleri arayüzde, doğrulama/yazma `ayar_yonetimi`'nde.
- **Renk kuralı sabit ve site ile aynı** (%0,5 alan, piksel farkı 20).
  `ayarlar.json`'daki eski `renk_esigi` okunur ama uygulanmaz; fiyat/sütun/
  tema değişiklikleri anında uygulanır.
- **Office çevirme sırası:** önce Microsoft Office, başaramazsa LibreOffice.
  Bu bilgisayarda LibreOffice kurulu, Microsoft Office yok; sıra birim testle
  (taklitlerle) doğrulandı. LibreOffice ile gerçek dosya çevirisi bu oturumda
  yeniden denenmedi.
- **SumatraPDF indirilmedi.** "Hiçbir yere bağlanma" kuralı gereği ağdan
  indirme yapılmadı; program baskıyı reddediyor. Kullanıcı `SumatraPDF.exe`'yi
  klasöre koyunca baskı açılır.
- **Microsoft Office COM yolu denenmedi.** `pywin32` kurulu olmadığı için
  Office yolu gerçek dosyayla çalıştırılamadı; LibreOffice yedeği kurulu.
  Kod iki yolu da destekler (makro çalıştırmadan).
- **Karışık renk varsayılanı:** "Renkli" seçilince yalnız gerçekten renkli
  sayfalar renkli fiyattan sayılır; tüm dosyayı renkli saymak için
  `fiyatlar.json` → `dosya_tamami_renkli: true`.
- **Kâğıt kuralı:** A4'e yakın/küçük ölçü sessizce A4; yalnız A4'ten belirgin
  büyük ve A3 olmayan ölçü uyarı üretir.
- **Sunucu adresi varsayılanı** `https://copyg.tech`; `sunucu_anahtari`
  yalnız `ayarlar.json`'da durur, değeri hiçbir çıktıya yazılmaz. Anahtar
  artık girişte sunucudan gelir ve Ayarlar → Sunucu'daki e-posta/şifre
  girişiyle alınır; şifre saklanmaz. Anahtar boşsa yoklama başlamaz, alt
  satır "Siteden dosya almak için giriş yapın" yazar. Yerel denemede adres
  `http://127.0.0.1:8765`, sahte anahtar kullanılır.
- **Dosyalar sunucuda durmaz (2026-11-16 kullanıcı kararı):** program
  indirip diske yazdığını doğruladığı anda işi sunucudan siler. Sunucudaki
  24 saatlik temizlik yalnızca yedek güvenlik ağı olarak kalır (silme
  başarısız olduysa).
- **Basılan işin yerel dosyası** program kapanınca silinir; `/program_verisi`
  altındaki kayıt ve `baski_kayitlari.log` kalır. Tablodan çıkarılan sunucu
  işinin yerel kaydı da silinir (sunucuda zaten yok).
- **`POST /api/durum` artık kullanılmıyor:** sunucu işi tutmadığı için
  "basıldı" bildirimi gerekmiyor; uç eski sürümlerle uyum için duruyor.
- **İndirme hatası sayacı bellekte:** `IsSenkronu.hatalar` program kapanınca
  sıfırlanır; yeniden açılışta aynı iş 3 kez daha denenir. Kalıcı sayacın
  faydası az (iş sunucuda 24 saat sonra zaten siliniyor), bu yüzden yerel
  dosyaya yazılmadı.
- **ZWNJ gibi biçim karakterleri** (Farsça `می‌خواهم` içindeki görünmez
  ayırıcı) dosya adında `_` olur; harfler korunur. Kontrol/biçim
  karakterlerinin adlarda tutulmaması güvenlik tercihidir.
- **QR okutma denenmedi:** `qr_kod.py` standarda göre yazıldı ve yapı/RS
  testleri geçiyor, ancak gerçek telefonla okutulmadı. İlk VPS gününde
  telefondan bir kez denenmeli.
- **Sunucu dosyayı açmaz/çevirmez.** Yükleme sunucusu yalnız saklar ve
  teslim eder; sayma/renk/çevirme dükkan programında olur. ZIP açma tek
  istisnadır (müşteri isteği).
- **Sunucu kimlik doğrulaması:** yönetim uçları `X-Anahtar` başlığıyla
  korunuyor; karşılaştırma sabit süreli. Anahtar yalnız ayar dosyasında.

## Bilinen sorunlar

2026-11-15 incelemesi. Aşama 0'da çözülenler günlükte yazılıdır.

1. **Karışık yönlü PDF.** Yön `yazdir.sayfa_yonu` ile PDF çoğunluğuna göre
   seçilir; azınlıktaki yatay sayfalar ters çevrilebilir. Kâğıt ölçüsü
   tanınırsa `paper=` ile zorlanır.
2. **Office çevirisi denenmedi.** Bu bilgisayarda LibreOffice kurulu ama
   Microsoft Office yok; `_word_ile_pdf`, `_powerpoint_ile_pdf` ve "eklerken
   çevir" yolu kod olarak hazır, gerçek dosyayla sınanmadı.
3. **SumatraPDF yok.** Baskı yolu bu bilgisayarda denemedi: `yazdir.pdf_yazdir`
   araç yokken bilinçli olarak reddediyor. Gerçek baskı dükkan denemesinde.
4. **EXE paketi.** 17 Kasım'da `pywin32` + `cryptography` ile yeniden
   derlendi ve açılışı denendi. Yine de gerçek Microsoft Office'li makinede
   Word/PowerPoint COM yolu denenmedi; AES şifreli PDF de gerçek dosyayla
   sınanmadı.
5. **Canlı `/api/dukkan/*` uçları doğrulanmadı.** İstemci sözleşme 4'e göre
   yazıldı ve yerel sahte sunucuyla test edildi; canlı sunucunun bu uçları
   uygulayıp uygulamadığı gerçek girişte görülecek. 401/403'te yoklama
   durur ve neden durum satırında yazar; fiyat/hizmet gönderimi yetki
   hatasında yeniden denenmez.
6. **Gerçek dükkan girişi denenmedi.** Giriş/çıkış akışı yalnız sahte
   sunucuyla test edildi; canlıda gerçek e-posta/şifre denemesi dükkan
   sahibinde. Şifre hiçbir yerde saklanmıyor.
7. **Ayarlar penceresi gerçek kullanıcıyla denenmedi.** Pencere açılışı,
   kaydetme (geçici dosyalara) ve ana pencereye uygulama otomatik açılış
   denemesinde çalıştı; farklı Windows sürümlerinde tema renkleri ve yazıcı
   listesi denenmeli.
8. **Çevrilmiş Office PDF'i diskte.** Program açıkken geçici klasörde durur;
   pencere kapanınca silinir. Satır silinince PDF hemen silinmez (geçici).
9. **Yazıcı adı eşleşmesi.** `ayarlar.json`'daki yazıcı adı Windows'taki adla
   birebir aynı olmalı; eşleşmezse ilk yazıcı seçilir, sessiz kalmaz.

## Henüz olmayanlar

Dükkan sahibinin canlı siteye gerçek girişi ve fiyatların sitede
görünmesinin doğrulanması, QR kodun telefondan okutulması, gerçek
yazıcıyla baskı denemesi (SumatraPDF), Office COM yolunun Office'li
makinede sınanması, iş onayı, kâğıt türü seçimi, süre tahmini, baskı
doğruluğu görevi (ayrı iş). EXE, taşınabilir klasör ve `.zip` 18 Kasım'da
yenilendi.

## Değişiklik günlüğü

Yeni satır en üste. Biçim: `tarih — kim — ne değişti (hangi dosyalar)`.

- 2026-12-05 — Claude — **Paket derleme betiği.** Yeni `araclar/paket_yap.ps1` (Windows/PowerShell): temiz `main` kontrolü, paketler, bütün testler, PyInstaller, paket klasörü (EXE, fiyatlar.json, KULLANIM/KURULUM notları, bulunursa SumatraPDF + lisans notu), ZIP ve SHA-256. `gereksinimler-test.txt` tam sürüm yerine en düşük sürüm (Pillow 10.2.0'ın Python 3.13 için hazır paketi yok). Sitedeki indirme paketi hâlâ 18 Kasım tarihli 2.0.0 (bütün düzeltmelerden önce); 2.1.0 bu betikle derlenecek.
- 2026-11-24 — Claude — **Plan: 1.0 sonrası yapay zekâ ile dosya işleri (OpenAI).** Kullanıcı kararı: dört iş (baskı öncesi kontrol, ayar önerisi, müşteriye dosya yardımı, çeviri/düzeltme ek hizmeti) OpenAI API ile; VPS'te yerel model yok (bellek, ekran kartı yok). Görevler Y1–Y5, gizlilik kuralları, açık kararlar (`PLAN.md`). Kod değişmedi.
- 2026-11-22 — Claude — **Tanıtım ve program sayfaları yeniden tasarlandı** (kullanıcı isteği, 24 Kasım; 1.0 öncesi "yeni özellik yok" kuralına kullanıcının onayladığı istisna). MotionSites eklentisinin yöntemiyle, "Orvante" düzeninden (açık editoryal kahraman, siyah şerit, kaydırınca dolan bildiri, çerçeveli adım paneli); dış kaynak yok (CSP 'self'): fotoğraf yerine telefon → QR → yazıcı SVG sahnesi, sistem yazı tipi. Yeni `sunucu/site/vitrin.css`, `vitrin.js`; `tanitim.html`, `program.html` baştan; `diller.js` 48 anahtar × 5 dil; `sunucu.py` STATIK'e iki dosya. `program.js` değişmedi. Test: `SiteTestleri.test_vitrin_sayfalari`. Chromium'da masaüstü/telefon/Arapça denendi, yatay taşma yok.
- 2026-11-22 — Claude — **Sanal yazıcı uyarısı ve yönetici girişi mesajı.** `yazdir.sanal_yazici_mi` (PDF/XPS/OneNote/Faks): program bunlara baskı göndermez, açık uyarı verir; `yazdir.sumatra_hata_metni` SumatraPDF'in iç `ParseFlags` satırlarını hata metninden atar. Program girişinde yönetici e-postası + doğru şifre: sunucu 401 + `durum: yonetici` döner, program "dükkân hesabıyla girilir" der (`yazdir.py`, `sayac_gui.py`, `ayarlar_penceresi.giris_hata_metni`, `sunucu/sunucu.py`). Testler: `SanalYaziciTestleri` (2), `GirisHataMetniTestleri`, `test_yonetici_hesabiyla_program_girisi_aciklanir`.
- 2026-11-23 — VPS'teki Claude — **`main` `00904c1` canlıya kuruldu** (Faz 1, Faz 2, D1–D13 sunucu değişiklikleri). 141 sunucu testi geçti, denetimler geçti (`gorevler/RAPOR_KURULUM.md`, `VPS_KURULUM.md` Kayıt). Kod değişmedi.
- 2026-11-22 — Claude — **Windows'ta testler: açık veritabanı.** Windows'ta 133 sunucu testi geçici klasör silinirken "dosya kullanımda" (WinError 32) hatası veriyordu; testler veritabanını kapatmıyordu. `Depo.kapat()` eklendi; testler klasörü silmeden önce çağırır (`sunucu/sunucu.py`, `sunucu/test_sunucu.py`, `sunucu/test_dukkan.py`, `test_baglanti.py`). Linux'ta Windows kuralı (açık dosyalı klasör silinmez) taklit edilerek 343 testin geçtiği doğrulandı.
- 2026-11-22 — Claude — **D-listesi kapandı: durum, test sayısı (343), plan işaretleri** (`PROJE_HARITASI.md`, `PLAN.md`).
- 2026-11-22 — Claude — **D13: belge tutarlılığı.** `PROJE_HARITASI.md`: dosya tablosu (`VPS_PROMPT.txt` depoda yok, `gereksinimler-test.txt`, `belgeler/`), "Yükleme sunucusu nasıl çalışır" sürüm 4'e göre yeniden yazıldı, test komutu; `PLAN.md` açık soruların cevapları (1, 4, 5, 7); `VPS_KURULUM.md` "Durum" bugüne göre; yeni `belgeler/BENIOKU.md` (hangi PDF eski) ve `gereksinimler-test.txt`. Ayrıca 22 Kasım kararı: kod listesini (D1–D13) DeepSeek değil Claude yaptı (`gorevler/BENIOKU.md`, `gorevler/DEEPSEEK.md`).
- 2026-11-22 — Claude — **D12: `KULLANIM.txt` ve `KURULUM_NOTU.txt` yeniden yazıldı.** Eski akış (anahtarı elle yazma, fiyatı Not Defteri ile değiştirme) ve kişisel masaüstü yolu kalktı; giriş, Ayarlar sekmeleri, iş alan bilgisayar, QR, E-sıra numarası, seçili toplam, renk kuralı (%0,5), kapatma sorusu, silinenler, `hata.log` anlatıldı (kodla karşılaştırıldı).
- 2026-11-22 — Claude — **D11: program hata günlüğü.** `YerelKayit.hata_kaydet` beklenmeyen hataları `program_verisi/hata.log`a JSON satırı olarak yazar (1 MB'ta `hata.log.1`, hiç hata fırlatmaz, gizli değer yazmaz); sayım, yazdırma, yoklama, pencere mesajı ve Tk geri çağırma hataları bağlandı (`yerel_kayit.py`, `sayac_gui.py`). Testler: `test_baglanti.HataGunluguTestleri` (3); sanal ekranda Tk hatası denendi.
- 2026-11-22 — Claude — **D10: elle eklenen dosyaya yerel sıra numarası.** `YerelKayit.elle_sira_al` günlük E-1, E-2… (`program_verisi/elle_sira.json`, ertesi gün 1'den, kapanıp açılınca sürer); bir kerede eklenen dosyalar aynı numarayı alır (`yerel_kayit.py`, `sayac_gui.dosya_ekle`). Testler: `test_baglanti.ElleSiraTestleri` (3); sanal ekranda denendi.
- 2026-11-22 — Claude — **D9: müşteri sayfasına resimli adımlar.** Numaralı yuvarlakların yerine telefon / ayar / yazıcı çizimleri (eski sayfadan); `data-i18n` artık `<span>` üzerinde (`sunucu/site/index.html`, `stil.css`). Test: `SiteTestleri.test_musteri_sayfasinda_resimli_adimlar`; Chromium'da görüldü.
- 2026-11-22 — Claude — **D8: "Fotoğraf baskısı" arayüzden gizlendi.** Ayarlar → Hizmetler ve dükkân panelinde `foto` anahtarı görünmez; sözleşmede kalır, kaydederken `ayar_yonetimi.hizmetleri_birlestir` mevcut değeri korur (`ayar_yonetimi.py`, `ayarlar_penceresi.py`, `sunucu/site/panel.js`). Testler: `test_ayarlar.HizmetBirlestirmeTestleri` (3), `SiteTestleri.test_panelde_foto_anahtari_gizli`.
- 2026-11-22 — Claude — **D7: panelde A3 çarpanı.** Dükkân panelinin fiyat tablosuna "A3 çarpanı (A4 tutarı ×)" satırı (`sunucu/site/panel.js`, `diller.js` `f_a3` × 5 dil). Test: `SiteTestleri.test_panelde_a3_carpani`.
- 2026-11-22 — Claude — **D6: yazdırma sürerken kapatma sorusu.** `sayac_gui.kapanis_uyarisi`; `pencereyi_kapat` yazdırma sürüyorsa onay ister. Testler: `test_hesap.KapanisTestleri` (2).
- 2026-11-22 — Claude — **D5: LibreOffice geçici klasörü silinir.** `yazdir._libreoffice_ile_pdf` `sayac_cevir_*` klasörünü başarıda da hatada da siler. Testler: `test_yazdir.CevirmeTestleri` (+2).
- 2026-11-22 — Claude — **D4: site fiyatı notu HATA/TAHMİNİ notunu silmez.** `ayar_yonetimi.site_fiyati_notu` temel notu her çağrıda güncel nottan çıkarır, yalnız kendi eklediği metni (`site_notu_eki`) keser; `not_temel` kalktı. Testler: `test_ayarlar.SiteFiyatiTestleri` (+3).
- 2026-11-22 — Claude — **D3: eski yerel iş kayıtları budanır.** `YerelKayit.eskileri_buda` basılmış (ya da silinenlere taşınmış) ve sunucudan silinmiş, 30 günden eski kayıtları ve klasörlerini siler; program açılışında çalışır (`yerel_kayit.py`, `sayac_gui.py`). Test: `test_baglanti.YerelBudamaTestleri`.
- 2026-11-22 — Claude — **D2: seçili işlerin toplamı.** `sayac.secili_toplam` (sayılmamış, HATA, desteklenmiyor ve basılamaz satırlar katılmaz; kuruşa yuvarlanır); programın alt şeridinde "Seçili: N dosya — yüz, yaprak — TL" satırı; genel Fiyat toplamına basılamaz satırlar girmez (`sayac.py`, `sayac_gui.py`). Testler: `test_hesap.SeciliToplamTestleri` (4).
- 2026-11-22 — Claude — **D1: ZIP içindekiler ayrı sayılır; eski yükleme yolu kapanır.** Parça sınırı (`istek_basina_dosya_limiti`) yüklenen parçaları, `zip_icerik_limiti` çıkan yazdırılabilir dosyaları sayar; `ana_sayfa_varsayilan_dukkan` false iken `POST /api/yukle` 404 (`sunucu/sunucu.py`). Testler: `sunucu/test_sunucu` (3), `sunucu/test_dukkan` (1).
- 2026-11-22 — VPS'teki Claude — **V1–V6 sunucu bakımı yapıldı** (`gorevler/RAPOR_VPS.md`, `VPS_KURULUM.md` Kayıt). Eski anahtar/varsayılan dükkân kapandı, deneme hesapları ve eski müşteri verisi silindi, gece yedeği, takas alanı, Traefik açılışta kalkmıyor. Kod değişmedi.
- 2026-11-21 — Claude — **C9: yönetici girişine iki adımlı doğrulama.** `sunucu/sunucu.py`: TOTP (RFC 6238, yalnız standart kütüphane: `totp_kodu`, `totp_adimi_bul`, `totp_gizli_uret`), `yonetici` tablosuna `totp_gizli`/`totp_son_adim` (eski veritabanına açılışta eklenir), girişte kod denetimi (kod yoksa 401 `kod_gerekli`, yanlışsa hatalı giriş sayılır, aynı kod iki kez geçmez), `sunucu.py yonetici-2fa <eposta> [--kapat]` (uç birimde QR, kod onaylanmadan kaydetmez). `site/giris.html` + `hesap.js` kod alanı; `diller.js` 4 anahtar × 5 dil. Testler: `TotpTestleri` (RFC örnekleri, pencere, QR çizimi), `YoneticiIkiAdimTestleri` (11); Chromium'da giriş denendi. `VPS_KURULUM.md` güncellendi.
- 2026-11-21 — Claude — **C8: dükkân şifresi sıfırlama komutu.** `sunucu.py dukkan-sifre <eposta>` (yeni şifre iki kez, en az 10 karakter); `Depo.dukkan_sifre_degistir` dükkânın açık oturumlarını kapatır, cihaz anahtarlarına dokunmaz (`sunucu/sunucu.py`). Testler: `sunucu/test_dukkan.DukkanSifreTestleri` (5). `VPS_KURULUM.md` → "Bakım komutları".
- 2026-11-21 — Claude — **C7: "Gönder" taramayı beklemez.** `sunucu/site/fiyat.js`: `gonderimBilgisi` (taraması süren dosyada yarım renk listesi gitmez; siyah-beyazda sayfa sayısı gider, renklide tahmin yok) ve `gonderDugmesi`; `uygulama.js` bunları kullanır, kart ve toplam sayfa sayısı belli olunca güncellenir; `taraniyor_kisa` anahtarı kalktı (`diller.js`). Ayrıca canlı hata giderildi: pdf.js 6'da `PDFDocumentProxy.destroy()` yok; PDF kartı × ile kaldırılamıyor, "Yeni dosya gönder" çalışmıyordu → `loadingTask.destroy()`. Testler: `sunucu/test_dukkan` (düğme, gönderim bilgisi, pdf.js kapatma); Chromium'da 400 sayfalık PDF ile denendi. `VPS_KURULUM.md` güncellendi.
- 2026-11-21 — Claude — **C6: küçük renk kuralı (program = site).** Renkli piksel oranı %0,5'i (binde 5) geçmeyen sayfa siyah-beyaz sayılır (karar S2); `sayac.resim_renkli_mi` ve `sunucu/site/fiyat.js` `pikselRenkliMi` aynı tamsayı kuralı (`RENKLI_ALAN_BINDE`). Renk eşiği Ayarlar'dan kalktı, program `renk_esigi`ni artık uygulamaz (`ayarlar_penceresi.py`, `sayac_gui.py`). `renk_testi.py` binde oranı da yazar. Testler: `test_hesap.KucukRenkKuraliTestleri` (sınır, sayfa numarası, PDF, JS = Python), `sunucu/test_dukkan` alan testi.
- 2026-11-19 — Claude — **Düzeltme: Minecraft'a dokunulmaz.** S5 kararı ("Minecraft şu anda dursun" = olduğu gibi kalsın) yanlış okunup V6 kartı Minecraft'ı durduracak biçimde yazılmıştı; kullanıcı onaylamadan fark etti, hiçbir şey değişmedi. V6 artık yalnız bellek ölçer; VPS listesine "Minecraft'a dokunma" kuralı; V4'te yeniden başlatma kullanıcının seçeceği saate bırakıldı. DeepSeek listesi kullanıcının Windows bilgisayarında yürütülecek biçimde yazıldı (D0 yeni boş klasöre klon, test komutu, Node isteğe bağlı) (`gorevler/V6.md`, `V4.md`, `VPS.md`, `BENIOKU.md`, `DEEPSEEK.md`, `D0.md`, `D7.md`, `D9.md`).
- 2026-11-19 — Claude — **C3: siteden gelen işi tek bilgisayar alır.** Sunucu: `program_anahtar.is_alir` (eski veritabanına sütun eklenir), ilk soran cihaz iş alan, iş almayana boş liste + `is_alici`/`alici_cihaz`, dosya indirme ve fiyat PUT'u yalnız iş alandan (409), silme serbest, panelde "İşleri bu bilgisayar alsın" (5 dil). Program: rolü okur, durum satırında söyler; fiyat kaynağı iş alan bilgisayar (öteki siteden alır, Ayarlar'da fiyat salt okunur). Testler: sunucu 8, program 7 (iki bilgisayarın eşzamanlı yoklaması dahil) (`sunucu/sunucu.py`, `sunucu/site/panel.*`, `sunucu/site/diller.js`, `sayac_gui.py`, `sunucu_istemci.py`, `sunucu_senkron.py`, `ayar_yonetimi.py`, `ayarlar_penceresi.py`, testler).
- 2026-11-19 — Claude — **C5: basılmamış site işi silinince dosya kaybolmaz.** Ayrı uyarı (`silme_uyarisi`); dosya `program_verisi/silinenler/` (7 gün, açılışta temizlik), kayıt `silindi`; "Silinenler" düğmesi; Listeyi Temizle kasa özetini de sıfırlar (`sayac_gui.py`, `yerel_kayit.py`, `test_baglanti.py`, `test_hesap.py`).
- 2026-11-19 — Claude — **C1: QR dükkânın kendi sayfasına.** `sunucu_istemci.dukkan_sayfasi` (aynı alan adı, https), girişte ve `GET /api/dukkan`'dan alınır; yoksa düğme nedenini söyler (`qr_engeli`); açılışta sunucuya ulaşılamadıysa bağlantı gelince yeniden alınır (`sayac_gui.py`, `sunucu_istemci.py`, `test_dukkan.py`, `test_hesap.py`).
- 2026-11-19 — Claude — **C4: pencere tek hatada donmaz.** `_kuyruk_isle` her mesajı ayrı yakalar (`_mesaji_isle`, `_kuyruk_hatasi`), yeniden zamanlama `finally`'de (`sayac_gui.py`, `test_hesap.py`).
- 2026-11-19 — Claude — **C2: kopya sayısı her baskıda.** `yazdir.sumatra_ayarlari` her zaman `<N>x` (1 dahil, geçersiz kopya 1) (`yazdir.py`, `test_yazdir.py`).
- 2026-11-19 — Claude (ana ajan) — **C0: düzeltme planı depoya yazıldı.** Yeni `gorevler/` klasörü: `BENIOKU.md` (plan özeti, 19 Kasım kararları, 35 görev), `DEEPSEEK.md` + `D0.md`–`D13.md` (DeepSeek kartları), `VPS.md` + `V1.md`–`V6.md` (VPS ajanı kartları). Kurallar güncellendi: dal/PR akışı, ajanların listeyi sırayla bitirip tek rapor vermesi, önce test (`CLAUDE.md`, `PROJE_HARITASI.md`); `PLAN.md`'ye 1.0 öncesi düzeltme planı bölümü. Kod değişmedi; testler: 249, hepsi geçiyor.
- 2026-11-19 — Claude (VPS) — **Depodaki `sunucu/` canlı sürüm 4 koduyla değiştirildi.** `sunucu/sunucu.py`, `qrkod.py`, `test_sunucu.py`, `test_dukkan.py`, `site/` (yeni sayfalar + `vendor/pdfjs/` pdf.js 6.5.438), `ayarlar.ornek.json` (gizli değer yok), `sunucu/.gitignore` (ayarlar.json, veri/, *.db, program paketi, yedekler, loglar dışarıda), `sunucu/program/BENIOKU.md`; eski `sunucu/gonderim/` paketleri kaldırıldı (git geçmişinde duruyor). `VPS_KURULUM.md` güncel belgeyle değiştirildi (API sözleşmesi dahil). Sunucu testleri 102, geçiyor. Kurala depo akışı eklendi (`PROJE_HARITASI.md`, `CLAUDE.md`).
- 2026-11-19 — Claude — `.gitignore` eklendi (GitHub deposu hazırlığı): `ayarlar.json`, `sunucu/ayarlar.json`, `program_verisi/`, `sunucu/veri/`, derleme çıktıları (`build/`, `dist/`, taşınabilir klasör, `.zip`, `.exe`) ve gömülü eski sunucu kodu içeren `VPS_PROMPT.txt` / `VPS_GUNCELLEME_*.txt` depoya girmez. Kod değişmedi.
- 2026-11-18 — Claude — **İnceleme düzeltmeleri: hizmet senkronu, güvenli adres, paket.** `sayac_gui.py`: açılışta/girişte yalnız fiyatlar gönderilir; hizmet/açık/duyuru `GET /api/dukkan` ile okunup `ayarlar.json`a yazılır, siteye yalnız Ayarlar'da hizmet değiştirilip kaydedilince `PUT` gider. `ayar_yonetimi.py`: `site_hizmet_ayarlari` (eksik/bozuk alanları atlar, 200 karakter duyuru). `ayarlar_penceresi.py`: kaydetmede hizmet değişimi karşılaştırılır. `sunucu_istemci.py`: şemasız adres `https://` olur; girişte `http://` yalnız 127.0.0.1/localhost için kabul edilir, değilse "Güvenli olmayan adres" (`guvensiz_http_mi`). `test_dukkan.py`: +7 test (adres, güvensiz http, panelde kapatılan hizmet korunur). "Şu anki durum" tek liste olarak yenilendi: site sürüm 4 (`copyg-v4`, VPS `/root/copyg-v4`), yerel `sunucu/` artık canlı kod değil. EXE yeniden derlendi; `fotokopi-sayac-tasinabilir/` + `.zip` yenilendi (anahtar/şifre boş). Testler: **197**, hepsi geçiyor; EXE ve kaynak program açılışta çökmedi.
- 2026-11-17 — Claude — **Sözleşme 4: fiyat/hizmet gönderimi, dükkan girişi, A3 çarpanı, EXE.** `sunucu_istemci.py`: `giris_yap`/`cikis_yap`, `YetkiHatasi` (`durum`), sözleşme 4 uçları, `basarili:false` denetimi. `ayar_yonetimi.py`: fiyat gövdesi 4 fiyat + `dosya_tamami_renkli` + `a3_carpani`; hizmet gövdesi 7 anahtar + 200 karakter duyuru. `sayac.py`: `a3_carpani` (varsayılan 2, 0/negatif red), A3 tutarına çarpan, 7 hizmet anahtarı + eski anahtar göçü. `ayarlar_penceresi.py` + `sayac_gui.py`: Ayarlar → Sunucu'da e-posta/şifre girişi ve çıkış (şifre saklanmaz), giriş yokken yoklama kapalı ("Siteden dosya almak için giriş yapın"), 401/403'te yoklama durur ve neden gösterilir, girişten sonra fiyat/hizmet gönderimi, A3 alanı. `fiyatlar.json`: `a3_carpani: 2`. `sunucu/sunucu.py`: `/api/is/<id>/dosya` ve `/api/is/<id>/durum` (eski yollar korundu). `test_dukkan.py` sözleşmeye göre yeniden yazıldı (18); `test_hesap.py`/`test_ayarlar.py` A3 ve 7 hizmet testleriyle güncellendi. EXE `pyinstaller sayac_gui.spec` ile derlendi (pywin32 312, cryptography 50.0.2); 12 sn açık kaldı. Testler: **190**, hepsi geçiyor. Canlı siteye yalnız `GET /api/saglik` ile bakıldı; gerçek giriş yapılmadı.
- 2026-11-17 — Claude — **Ayarlar penceresi + çok dükkanlı istemci uçları.** Yeni `ayar_yonetimi.py` (doğrulama, atomik yazma, bilinmeyen anahtar koruma, eski sürüm uyumu, örnek fiyat, `tahmini_fiyat` notu), `ayarlar_penceresi.py` (Fiyatlar/Yazıcılar/Sunucu/Hizmetler/Görünüm/Araçlar), `test_ayarlar.py` (23). `sayac_gui.py`: "Ayarlar" düğmesi, kaydedince anında uygulama, tema/yazı/sütun/renk eşiği, araç yolları, dükkan adı, sitenin tahmini fiyatı Not'ta. `sayac.py`: yeni ayar anahtarları + `renk_esigi_ayarla`, `yazıcı/ayarlar_yukle` test yolu. `sunucu_istemci.py`: `dukkan_bilgisi`, `fiyatlari_gonder`, `hizmetleri_gonder`; `test_dukkan.py` yerel sahte sunucuyla 7 test. `yazdir.py`: çevirme sırası önce Office sonra LibreOffice, elle araç yolu. `sayac_gui.spec`: pywin32 + yeni modüller (derleme izni bekliyor). **Temizlik planı iptal edildi; dosya taşınmadı.** Testler: **168**, hepsi geçiyor; program ve Ayarlar penceresi açılış denemesi geçti. Sunucudaki `/api/dukkan/*` uçları henüz yok; sözleşme "Varsayımlar"da.
- 2026-11-17 — Claude (planlama oturumu) — Durum güncellendi (canlı sistem çalışıyor; açıklar listelendi), "Temizlik planı" bölümü eklendi. `belgeler/GENEL_RAPOR.pdf` (dışarıya gösterilecek genel rapor) ve `belgeler/copyg-tech-sunucu-ozeti.pdf` (VPS'teki ajanın özeti) eklendi. Kod değişmedi.
- 2026-11-16 — Claude — **Sunucu dosya adı düzeltmeleri + indirme hatasında seyreltme.** `sunucu/sunucu.py`: `X-Dosya-Adi` artık `quote()` ile kodlanıyor (VPS'teki canlı düzeltmenin aynısı; eski özet `ff16609e…` ile buradaki kopya uyuşmadı, nedeni `VPS_KURULUM.md` açık sorun 11); `YASAL_AD` kaldırıldı, `dosya_adi_temizle` bütün alfabeleri koruyor (yol/kontrol karakterleri `_`). `sunucu_senkron.py`: aynı iş 3 kez üst üste indirilemezse `alinamayan` listesinde döner, yeniden deneme 60 sn → ikiye katlanarak 10 dk; başarıda sayaç sıfır. `sayac_gui.py`: "Sunucudan alınamadı" yer tutucu satırı (yazdırılamaz, sonradan gerçek işle değişir). Testler: `test_sunucu` 50, `test_baglanti` 14; toplam 138 geçiyor. 16b VPS paketi `sunucu/gonderim/` altında hazır (`99c5297e…`), gönderilmedi.
- 2026-11-16 — Claude — **Bölüm 3 (program ⇄ sunucu bağlantısı) tamam + sunucu düzeltmeleri.** `sunucu_istemci.py` (parça parça indirme), `sunucu_senkron.py` (indir→doğrula→hemen `DELETE /api/is/<id>`; silinemeyeni sonraki yoklamada yeniden dene; `id` ile tekrar engeli), `yerel_kayit.py` (kilit, `sunucudan_silindi`, `bekleyenler`, baskı logu), `sayac_gui.py` (arka plan yoklama, sunucu işini sıra/ayarlarla tabloya ekleme, durum satırı, baskı logu, kapanışta temizlik, "QR Kod Çıktısı"), `qr_kod.py` (dış kütüphane olmadan QR + HTML), `sayac.py` (`sunucu_yoklama_saniye` denetimi; varsayılan adres copyg.tech, anahtar boş), `ayarlar.json` güncellendi. Sunucu: akışlı multipart/ZIP/indirme (bellek sorunu), `X-Forwarded-For` ile gerçek IP, `toplam_depolama_limiti_mb` (507); `sunucu/site/diller.js` + `index.html` beş dilde "dükkana ulaşınca silinir". Testler: `test_sunucu` 47, yeni `test_baglanti` 12; toplam 133 geçiyor. VPS paketi `sunucu/gonderim/` altında hazır, gönderilmedi. EXE PyInstaller ile yeniden derlendi, açılışı denendi; `fotokopi-sayac-tasinabilir/` ve `.zip` güncellendi.
- 2026-11-16 — Claude — `VPS_KURULUM.md` eklendi: sunucu copyg.tech'e kuruldu (VPS'teki ayrı bir Claude oturumu yaptı; Caddy, `copyg.service`, ufw). Açık sorunlar orada: 30 MB üstü yükleme bellek tavanına takılıyor, hız sınırı ön sunucu arkasında herkesi tek sayıyor, toplam depolama sınırı yok. `VPS_PROMPT.txt` eklendi. Kod değişmedi.
- 2026-11-15 — Claude — **Bölüm 2 (yükleme sayfası) tamam, yerelde.** `sunucu/sunucu.py` (standart kütüphane: sayfa servisi, multipart yükleme, imza/şifre kontrolü, ad temizleme, ZIP açma + yol/şişme koruması, adet/boyut/saatlik IP sınırı, günlük sıra, 24 saat silme), `sunucu/ayarlar.json` (tek ayar dosyası), `sunucu/site/` (index.html, stil.css, diller.js 5 dil + RTL, uygulama.js), `sunucu/test_sunucu.py` 28 test. Erken 413'te gövde boşaltma düzeltmesi (Windows bağlantı hatası). VPS kurulumu yapılmadı.
- 2026-11-15 — Claude — **Bölüm 1 (baskı doğruluğu) tamam.** `sayac.py`: saydam PNG beyaz zemine (`beyaz_zemine_oturt`), karışık renkte yalnız renkli sayfalar + `dosya_tamami_renkli` ayarı, `baski_satirlari`/`baski_satiri_metni`/`sayi_metni`, `kagit_karari` (Letter/16:9 sessiz A4), `ayarlar_yukle` (yazıcılar + sunucu). `yazdir.py`: UTF-8 yazıcı listesi, kopyada `collate`, `/Rotate`, saydam resim PDF'i, Microsoft Office çevirisi (`_word_ile_pdf`, `_powerpoint_ile_pdf`), SumatraPDF yoksa baskı reddi. `sayac_gui.py`: eklerken tek kez PDF'e çevirme (`pdf_yolu`, `basilamaz`), onayda/alt satırda kasiyer özeti, `ayarlar.json` yazıcı seçimi + renkli iş uyarısı, arkada yazıcı listesi, yeşil "BASILDI" korunuyor. `test_hesap.py` 56, `test_yazdir.py` 17 test. `fiyatlar.json` yeni anahtar. Pencere + örnek dosyalarla elle denendi.
- 2026-11-15 — Claude — Sürüm 1 tamamlandı: `yazdir.py` (`fit` ölçekleme, yatay PDF'te `duplexshort`, `sayfa_yonu`), `sayac.py` (`renk_uyarisi`, "BASILDI" notu), `sayac_gui.py` (renk uyarısı, "basıldı" işareti + ikinci onay, yeşil satır), `test_hesap.py` 30 test, `test_yazdir.py` 13 test; `test_ekleme.py` kâğıt ölçüsü de yazıyor. Pencere açılışı ve yazıcı listesi denendi (43 test geçiyor). `PLAN.md` ve bu dosya güncellendi.
- 2026-11-15 — Claude — `PLAN.md`: "Teknik kararlar" bölümü (site HTML/CSS, dükkan bilgisayarına Python kurulmaz, yazıcıyla iletişim zinciri, SumatraPDF); Sürüm 1 madde durumları ve düzeltilecekler listesi; açık sorular. `PROJE_HARITASI.md`: "Kurallar" ve "Şu anki durum" bölümleri eklendi; dosyalar, işleyiş ve bilinen sorunlar bugünkü koda göre yenilendi. `CLAUDE.md` eklendi. Kod değişmedi.
- 2026-11-15 — Claude — Sürüm 1 kodu incelendi; testler kodun kopyası üzerinde çalıştırıldı (35/35 geçti). Bulgular "Bilinen sorunlar"da. Kod değişmedi.
- 2026-11-15 — başka bir oturum (günlüğe yazmamıştı; bu satırı inceleyen oturum ekledi) — Sürüm 1 başladı: `yazdir.py` eklendi (PDF'e çevirme, yazıcı listesi, SumatraPDF ile baskı); `sayac.py` (PowerPoint sayımı, A4/A3 önerisi, `renk_modu`, `baski_ozeti`, tablo 13 sütun); `sayac_gui.py` (Renk ve Kâğıt ayarı, yazıcı seçimi, "Yazdır"); `test_hesap.py` 26 teste çıktı; `test_yazdir.py` eklendi (9 test); `test_ekleme.py` güncellendi.
- 2026-11-15 — Claude — `PLAN.md`: makine bilgileri kaynaklarıyla eklendi (bizhub C750i tepsi/kâğıt/hız, DNP DS40); adım adım işleyiş tablosu; her sürüme "amaç / bitince / deneme"; dükkan denemesi kontrol listesi; açık sorular güncellendi. Kod değişmedi.
- 2026-11-15 — Claude — Düzeltme: bu dosya bir önceki kayıtta yanlışlıkla 10 Kasım sürümüyle değiştirilmişti; 12 Kasım içeriği ve günlüğü geri yüklendi (`PROJE_HARITASI.md`).
- 2026-11-15 — Claude — `PLAN.md` yeniden yazıldı: hedef tek kişilik işletme; dükkan bilgileri eklendi; aşamalar 3 sürüme indirildi (yazdırma → yükleme sayfası → bağlantı ve dükkan denemesi); WhatsApp çıkarıldı; fiyat kataloğu ertelendi. Kod değişmedi.
- 2026-11-12 — Claude — **Aşama 0 tamamlandı.** Çift yüz fiyatı yaprak başına (kullanıcı kararı); bozuk/eksik `fiyatlar.json` uyarı veriyor; renk kontrolü ve CSV hataları görünür; "desteklenmiyor" satırı 11 sütun; testler eklendi (`sayac.py`, `sayac_gui.py`, `fiyatlar.json`, `KULLANIM.txt`, `test_hesap.py`, `test_ekleme.py`, `PLAN.md`).
- 2026-11-12 — Claude — `test_hesap.py` eklendi: 19 test (hesap, tablo sütunu, fiyat dosyası, CSV). Para/baskı kodu testsiz değişmiyor kuralı artık uygulanabilir (`test_hesap.py`).
- 2026-11-10 — Claude — `PLAN.md` ve `PROJE_HARITASI.md` eklendi. Kod değişmedi.
- 2026-11-10 — Claude — Kod incelendi, bulgular "Bilinen sorunlar" bölümüne yazıldı. Kod değişmedi.
