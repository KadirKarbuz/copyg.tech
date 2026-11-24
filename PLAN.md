# PLAN — Fotokopi Dükkanı Self Servis Sistemi

Son güncelleme: 2026-11-19

## Hedef

Dükkanı tek kişinin idare edebileceği hale getirmek (bugün 3 kişi çalışıyor).

Müşteri dosyasını kendisi gönderir ve nasıl çıkacağını kendisi seçer. Çalışan
ödemeyi alır, onaylar; iş doğru makineden, doğru ayarla çıkar.

Üç kural, öncelik sırasıyla:

1. **Yanlış baskı olmaz.** Çöpe giden kâğıt yok.
2. **Ödemeden baskı olmaz.** Çalışan onaylamadan hiçbir iş kâğıda değmez.
3. **Hızlı ve az konuşmalı.** Müşteri soru sormadan işini gönderir.

## Sistem bir bakışta

    Müşterinin telefonu ──QR kod──> Yükleme sayfası ──> Dükkan programı ──> Yazıcı
                                    (internette, VPS)   (çalışan onaylar)

| Adım | Kim | Ne olur |
|---|---|---|
| 1 | Müşteri | QR kodu okutur ya da adresi internetten açar, dosyalarını seçer |
| 2 | Müşteri | Her dosya için ayrı ayrı seçer: renkli/siyah-beyaz, tek/çift yüz, A4/A3, kopya |
| 3 | Müşteri | "Gönder"e basar, sıra numarasını görür |
| 4 | Sistem | Dosyayı dükkandaki programa indirir; sayfaları ve renkli sayfaları sayar |
| 5 | Çalışan | İşi tabloda görür, gerekirse ayarı değiştirir, kasada ödemeyi alır |
| 6 | Çalışan | "Yazdır"a basar; iş seçilen ayarlarla makineye gider |

Müşteri ayarlara dokunmazsa: siyah-beyaz, tek yüz, A4, 1 kopya.

Üç parça var:

- **Yükleme sayfası:** VPS'te çalışır. Müşterinin gördüğü tek şey budur.
- **Dükkan programı:** bugünkü sayaç programının devamıdır; makinelere bağlı
  bilgisayarda çalışır. Çalışanın gördüğü tek ekran budur.
- **Yazıcılar:** aşağıda.

Dükkan programı şarttır: internetteki bir sayfa, dükkanın içindeki yazıcıya
doğrudan ulaşamaz. Program aradaki köprüdür.

## Teknik kararlar

| Konu | Karar |
|---|---|
| Müşteri sayfası | HTML ve CSS; dosya seçme ve dil değiştirme için biraz JavaScript |
| Sayfanın arkası | VPS'te çalışan küçük bir sunucu programı (Python); yüklenen dosyayı o teslim alır |
| Dükkan programı | Python ile yazılır, **EXE olarak paketlenir**. Dükkan bilgisayarına Python kurulmaz |
| Dükkana giden paket | Tek klasör: EXE + SumatraPDF + `fiyatlar.json` |
| Yazdırma | PDF, SumatraPDF aracılığıyla Windows'taki yazıcı sürücüsüne gönderilir |
| Word/PowerPoint → PDF | Bilgisayardaki Microsoft Office ya da LibreOffice ile |

**Site neden yalnızca HTML/CSS değil.** HTML ve CSS sayfayı gösterir ama
yüklenen dosyayı teslim alamaz; bunu VPS'teki sunucu programı yapar. Müşteri
de çalışan da o programı görmez. HTML ve CSS ayrı dosyalarda durur; görünüm,
koda dokunmadan değiştirilebilir.

**Bilgisayar yazıcıyla nasıl konuşuyor.** Program yazıcıyla doğrudan konuşmaz:

    Program → SumatraPDF → Windows → Konica sürücüsü → (PCL ya da PostScript) → makine

Sayfayı ve ayarları makinenin diline çeviren Konica'nın sürücüsüdür; dükkandaki
"asıl ayar" penceresi de bu sürücünün penceresidir. Program yalnızca hangi
yazıcıya, hangi ayarla (tek/çift yüz, renk, kâğıt, kopya) basılacağını söyler.
Bu yüzden programın hangi dille yazıldığı yazıcı için fark etmez.

**Neden Python.** PDF sayfa sayma, renk kontrolü ve Word/PowerPoint okuma için
hazır kütüphaneler var; aynı sayma kodu hem sitede hem dükkanda çalışabilir.
Başka dile geçmek, çalışan ve testli kodu baştan yazmak demek; kazancı bunu
karşılamıyor.

**Sonra karar verilecek.** Çalışanın ekranını da tarayıcıya taşımak (aynı
program arkada çalışır, ekran HTML/CSS olur). Sürüm 2 bitince konuşulacak.

## Dükkan ve makineler

| Makine | Ne basar | Plandaki yeri | Durum |
|---|---|---|---|
| Konica Minolta bizhub C750i | Renkli ve siyah-beyaz, A4 ve A3 | Sürüm 1–3 | Çalışıyor |
| Konica Minolta, büyük siyah-beyaz | Yalnızca siyah-beyaz | Sürüm 1–3 | Model ⏳ öğrenilecek |
| DNP DS40 | Fotoğraf ve vesikalık | Sonraya bırakıldı | Çalışıyor |
| Poster makinesi | Poster | Plan dışı | Bozuk |

Makinelerde arızalı ya da çalışmayan özellikler var. Sistem bir özelliğin
çalıştığını varsaymaz; hangilerinin çalıştığı dükkan denemesinde not edilir.

### Konica Minolta bizhub C750i (renkli)

Bilgiler üreticinin veri sayfasından ve kullanım kılavuzundan (bkz. Kaynaklar).

- **Tür:** A3 renkli lazer; yazıcı, fotokopi ve tarayıcı bir arada.
- **Hız (A4):** siyah-beyaz 75, renkli 70 sayfa/dakika. A3'te 37 ve 35.
- **Kâğıt boyutu:** A6'dan SRA3'e kadar. A4 ve A3'ün ikisini de basar.
- **Kâğıt ağırlığı:** 52–300 g/m². Otomatik çift yüz yalnızca 52–256 g/m².
- **Yazıcı dilleri:** PCL 6, PCL 5c, PostScript 3, XPS.
- **Bağlantı:** ağ kablosu (Ethernet) ve USB.
- **Doğrudan dosya basma (Direct Print):** PDF, JPEG, TIFF ve Word/Excel/
  PowerPoint dosyalarını sürücü olmadan da kabul eder.
- **Zımba, delgeç, kitapçık:** yalnızca ek sonlandırıcı takılıysa var.
  Dükkandaki makinede takılı mı: ⏳.

| Tepsi | Kapasite | Boyut | Ağırlık |
|---|---|---|---|
| Tepsi 1 | 500 yaprak | A6–A3 | 52–256 g/m² |
| Tepsi 2 | 500 yaprak | A5–SRA3 | 52–256 g/m² |
| Tepsi 3 | 1.500 yaprak | A5–A4 | 52–256 g/m² |
| Tepsi 4 | 1.000 yaprak | A5–A4 | 52–256 g/m² |
| Elle besleme | 150 yaprak | A6–SRA3 | 60–300 g/m² |

Bunların plana etkisi:

- A3 yalnızca Tepsi 1, Tepsi 2 ya da elle beslemeden çıkar. A3 kâğıdın hangi
  tepside durduğu dükkanda öğrenilecek.
- 256 g/m²'den kalın kâğıt (kalın kuşe) otomatik çift yüz basılamaz ve
  yalnızca elle besleme tepsisine konur. Kuşe işleri bu yüzden ilk üç sürümde yok.
- Siyah-beyaz bir iş bu makineye giderse program renk ayarını açıkça
  "siyah-beyaz" gönderir; kararı makineye bırakmaz.

### Konica Minolta, büyük siyah-beyaz makine

- **Model:** ⏳ bilinmiyor (makinenin ön yüzündeki etikette yazar).
- **Öğrenilecekler:** A3 basıyor mu, otomatik çift yüzü çalışıyor mu,
  bilgisayarda hangi adla kurulu.
- Model öğrenilince özellikleri bu bölüme C750i gibi yazılacak.

### DNP DS40 (fotoğraf ve vesikalık)

- **Tür:** boya süblimasyon (ısıyla aktarım) fotoğraf yazıcısı; rulo kâğıt ve
  şerit kullanır.
- **Çözünürlük:** 300 × 300 ya da 300 × 600 dpi.
- **Baskı boyutları:** 10×15, 13×18, 15×20 ve 15×23 cm. Hangisinin çıkacağı
  takılı ruloya bağlıdır.
- **Rulo kapasitesi:** 10×15 ruloda 400, 13×18 ruloda 230 baskı.
- **Hız:** 10×15 baskı yaklaşık 7–9 saniye (kaynaklar farklı değer veriyor).
- **Yüzey:** parlak ya da mat.
- **Bağlantı:** yalnızca USB. Ağdan ulaşılamaz; programın çalıştığı
  bilgisayara takılı olmalıdır.

Plana etkisi: A4/A3 belge basmaz, yalnızca fotoğraf işlerinde kullanılır.
Vesikalıkta fotoğrafların kâğıda dizilmesi gerekir; dükkanda bugün bunun nasıl
yapıldığı öğrenilecek. Bu iş sonraya bırakıldı.

## Kâğıt, seçenekler ve fiyat

- **Kâğıt:** normal, kuşe parlak, kuşe mat.
- **Boyut:** A4 ve A3 (A3'ün fiyatı farklı).
- **Dört baskı seçeneği,** her birinin fiyatı ayrı: tek yüz siyah-beyaz,
  çift yüz siyah-beyaz, tek yüz renkli, çift yüz renkli.
- **Fiyat kasada alınır:** barkod okutularak, elle. Sistem kasanın yerini
  almaz; kasiyere doğru **sayıları** verir. Örnek:
  `A4 · siyah-beyaz · çift yüz · 24 yüz / 12 yaprak · 1 kopya`.
- **Elle yapılan işler:** spiral cilt, vesikalık, teslim.

## Müşteriler

- Çoğu Doğu Akdeniz Üniversitesi öğrencisi. Dosyalar çoğunlukla okulun ders
  sitesinden (LMS) inen PDF, PowerPoint ve Word.
- Diller: Türkçe, İngilizce, Rusça, Farsça, Arapça.
- Bir kısmı dosyayı telefonda bulmakta zorlanıyor; yükleme sayfası buna göre
  tasarlanır (Sürüm 2'deki üç kolaylık).

## Sürümler

Her sürüm tek başına denenebilir. **Sürüm 3 bitince dükkanda, makinelere bağlı
bilgisayarda denenir.**

### Aşama 0 — Sayacı sağlamlaştır — ✅ TAMAM (2026-11-12)

Çift yüz fiyatı yaprak başına; sessiz hatalar görünür; sütun kayması düzeldi;
`test_hesap.py` (19 test).

- ⏳ Açık: EXE'de `pywin32`/`cryptography` eksik.

### Sürüm 1 — Programdan yazdırma — 🔧 kod tamam, deneme bekliyor (2026-11-15)

**Amaç:** Dosya programa girdikten sonra başka hiçbir pencere açmadan,
seçilen ayarlarla yazıcıdan çıkması.

Yapılacaklar (✅ yapıldı, ◐ kısmen, ⏳ bekliyor):

1. ✅ Tabloda her dosya için dört ayar: renkli/siyah-beyaz, tek/çift yüz, A4/A3,
   kopya. Birden çok dosya seçilip birlikte değiştirilebilir.
2. ✅ A4 mü A3 mü, PDF'in sayfa ölçüsünden otomatik önerilir.
3. ✅ Bilgisayarda kurulu yazıcılar listelenir; çalışan yazıcıyı seçer.
4. ✅ "Yazdır" düğmesi: iş, o ayarlarla seçilen yazıcıya gider.
5. ✅ Word ve PowerPoint önce PDF'e çevrilir; baskı hep PDF'ten yapılır.
   Dosya eklenirken bir kez çevrilir; sayfa, renk ve ölçü aynı PDF'ten okunur.
   LibreOffice ya da Microsoft Office (makro çalıştırmadan) kullanılır.
   Çevrilemeyen dosya basılamaz olarak işaretlenir, nedeni gösterilir.
6. ✅ Sayfa `fit` ile oranı bozulmadan kâğıda sığdırılır; yatay PDF'te çift
   yüz kısa kenardan (`duplexshort`) çevrilir (`yazdir.sayfa_yonu`).
7. ✅ Renkli seçilmiş ama dosyada renkli sayfa yoksa program uyarır
   (`sayac.renk_uyarisi`).
8. ✅ Basılan satır "BASILDI" olur (yeşil); aynı iş ikinci kez basılmadan
   önce program ayrıca sorar.
9. ✅ Kasiyer için sayım özeti: her seçenek (A4/A3 × SB/renkli × tek/çift yüz)
   ayrı satır; tek yüzde yüz, çift yüzde yaprak. Onay penceresinde ve alt
   toplamların altında görünür.
10. ✅ Otomatik testler: `test_hesap` (56) + `test_yazdir` (17) = 73, hepsi
    geçiyor (2026-11-15).

Teknik yol: baskı, SumatraPDF aracılığıyla Windows'ta kurulu yazıcı sürücüsüne
gönderilir (`yazdir.py`). Dükkanda güvenilen "asıl ayar" penceresi de aynı
sürücünün penceresidir. SumatraPDF, EXE ile aynı klasörde durur.

Sürüm 1 bitmeden düzeltilecekler (2026-11-15 incelemesi) — hepsi Bölüm 1'de
kapatıldı:

- ✅ **Karışık dosyada fiyat.** Varsayılan: yalnız gerçekten renkli sayfalar
  renkli fiyattan. Tüm dosyayı renkli saymak için `fiyatlar.json` →
  `dosya_tamami_renkli: true`.
- ✅ **SumatraPDF yoksa baskı kapalı.** "printto" yedeği kaldırıldı; eksik araç
  açıkça söyleniyor.
- ✅ **Yatay sayfada çift yüz.** Kısa kenardan çevirme + `fit`; `/Rotate`
  dikkate alınıyor.
- ✅ **Sayım ve baskı aynı PDF'ten.** Office dosyası eklenirken bir kez
  çevrilir; sayfa, renk, ölçü ve baskı aynı PDF'ten.
- ✅ **Gereksiz sarı uyarı.** Letter ve 16:9 sessizce A4.
- ✅ **Kasiyer özeti.** Seçenek seçenek yüz/yaprak (madde 9).
- ✅ **Yazıcı listesi.** UTF-8 okuma + arka planda yükleme; `ayarlar.json`'daki
  yazıcı seçilir; renkli iş SB yazıcıya giderse ayrı sorulur.

Gerçek yazıcıyla yapılmış bir deneme kaydı henüz yok (SumatraPDF yok).

**Bitince:** Dosyayı programa atarsınız, ayarı seçersiniz, "Yazdır"a
basarsınız, kâğıt çıkar.

**Deneme:** Bu bilgisayarda, herhangi bir yazıcıyla ya da "PDF'e yazdır" ile.
Çift yüz ve renk ayarının gerçekten tuttuğu ancak gerçek makinede görülür;
o kontrol Sürüm 3'teki dükkan denemesindedir.

### Sürüm 2 — Yükleme sayfası ve QR kod — 🔧 kod tamam, VPS bekliyor (2026-11-15)

**Amaç:** Müşterinin dosyasını, kimseye bir şey sormadan gönderebilmesi.

Yapılacaklar:

1. ✅ Tek büyük "Dosya Seç" düğmesi; birden çok dosya seçilebilir.
2. ✅ Her dosyanın yanında kendi ayarları: renkli/siyah-beyaz, tek/çift yüz,
   A4/A3, kopya.
3. ✅ "Gönder" → ekranda sıra numarası. Kayıt, isim, telefon numarası yok.
4. ✅ Üç kolaylık:
   - **Resimli yönlendirme:** dosyayı indir → düğmeye bas → dosyaya dokun.
   - **Beş dil:** telefonun diline göre açılır; Farsça ve Arapçada sayfa
     sağdan sola dizilir.
   - **Yapamayan müşteri:** dosyayı çalışana verir; çalışan programa elle
     ekler, iş aynı sıraya girer (program tarafı Bölüm 3'te).
5. ✅ Basılamayan dosya (tanınmayan tür, şifreli PDF) müşteriye hemen
   söylenir. ZIP açılır; içindeki basılabilir dosyalar ayrı ayrı listelenir.
6. ✅ Güvenlik: dosya boyutu, adet, ZIP açılmış boyutu ve saatlik istek
   sınırı; yol kaçışı ve şifreli ZIP engeli; toplam depolama sınırı.
   Dosyalar program indirir indirmez sunucudan silinir; yedek olarak 24
   saatte otomatik silme de var. Sayfada not: "Dosyanız dükkana ulaşınca
   sunucudan silinir; yalnızca baskı için kullanılır." **HTTPS kaldı:** alan
   adı ve sertifika VPS gününde.

Teknik yol: sayfa HTML ve CSS ile yazılır (ayrı dosyalarda), üstüne biraz
JavaScript gelir. Dosyayı küçük Python sunucusu teslim alır (`sunucu/`).

**Bitince:** Telefondan QR kodu okutup dosya yüklersiniz; dosya VPS'e ulaşır
ve sıra numarası görünür.

**Deneme:** Yerelde tarayıcıyla yapıldı (sayfa, diller, yükleme, ZIP, red).
Kendi telefonunuzla mobil internetten deneme VPS gününe kalıyor.

**Sizden gereken:** VPS'e erişim ve bir alan adı (HTTPS için).

### Sürüm 3 — Bağlantı ve dükkan denemesi — 🔧 kod tamam (2026-11-16)

**Amaç:** Sayfadan gelen işin kendiliğinden programa düşmesi ve onayla basılması.

Yapılacaklar:

1. ✅ Program sunucuyu birkaç saniyede bir yoklar; yeni işi indirir, sıra
   numarası ve müşterinin ayarlarıyla tabloya ekler.
2. ✅ İş "bekliyor"/"Yeni" durumunda durur. Çalışan "Yazdır"a basmadan
   basılmaz.
3. ✅ Program indirdiğini doğrular doğrulamaz işi sunucudan siler (kullanıcı
   kararı: dosyalar sunucuda durmayacak). Silme başaramazsa sonraki
   yoklamada yeniden dener; aynı iş iki kez tabloya düşmez. Basılan işin
   yerel dosyası program kapanınca temizlenir; baskı `baski_kayitlari.log`
   dosyasına yazılır.
4. ✅ Dükkana asılacak QR kod çıktısı: pencerede "QR Kod Çıktısı" düğmesi
   yazdırılabilir HTML hazırlar. **Telefonla okutma VPS gününde denenmeli.**
5. ◐ Program EXE olarak paketlendi (2026-11-16, PyInstaller) ve açılışı
   denendi; `fotokopi-sayac-tasinabilir/` güncellendi. Kalanlar: `pywin32`
   ve `cryptography` bu bilgisayarda kurulu değil (ağdan indirme yapılmadı);
   paket bunlar olmadan çalışıyor ama Word kesin sayımı ve AES şifreli PDF
   desteklenmiyor. SumatraPDF.exe dükkan günü elle konacak. 2026-11-17:
   `sayac_gui.spec` içine `win32com.client`, `pythoncom`, `pywintypes`,
   `ayar_yonetimi`, `ayarlar_penceresi` eklendi; **yeniden derleme, kurulum
   izni bekliyor** (ağdan `pywin32` ve `cryptography` indirmek gerekir).
6. ✅ Üst üste indirilemeyen iş tabloda "Sunucudan alınamadı" olarak görünür;
   yeniden deneme 60 sn ile başlar, her hatada ikiye katlanır (en çok 10 dk).
   Ayrıca sunucu dosya adları bütün alfabelerde korunur (Türkçe, Arapça,
   Rusça, Farsça, Çin…); 16b düzeltme paketi VPS'e gönderilecek.

**Bitince:** Müşteri telefondan gönderir, iş ekranınıza düşer, ödemeyi alıp
"Yazdır"a basarsınız.

**Dükkan denemesi.** Her satır birer kez basılır ve işaretlenir:

| Deneme | C750i | Siyah-beyaz Konica |
|---|---|---|
| A4, siyah-beyaz, tek yüz | ☐ | ☐ |
| A4, siyah-beyaz, çift yüz | ☐ | ☐ |
| A4, renkli, tek yüz | ☐ | — |
| A4, renkli, çift yüz | ☐ | — |
| A3, siyah-beyaz, tek yüz | ☐ | ☐ (A3 basıyorsa) |
| A3, renkli, tek yüz | ☐ | — |
| 3 kopya | ☐ | ☐ |
| Yatay sayfa (slayt), çift yüz | ☐ | ☐ |
| Word ve PowerPoint dosyası | ☐ | ☐ |
| Telefondan yüklenen dosya | ☐ | ☐ |

Her baskıda bakılacaklar: doğru makineden çıktı mı, yüz ve kopya sayısı doğru
mu, çift yüzde arka yüz ters mi, kenarlar kesilmiş mi, renk seçildiği gibi mi.
Tutmayan her satır bir sonraki sürümün ilk işi olur.

Yedek yol: bir ayar sürücüden geçmezse, PDF'i C750i'nin kendi "Direct Print"
özelliğiyle göndermek denenir.

### Sürüm 4 — Ayarlar penceresi ve çok dükkân — 🔧 kod tamam (2026-11-17)

**Amaç:** Ayarları JSON dosyasına elle dokunmadan programın içinden
değiştirmek; aynı siteye bağlanan birden çok dükkanı ayırt etmek.

Yapılacaklar:

1. ✅ "Ayarlar" penceresi (sekmeli): Fiyatlar, Yazıcılar, Sunucu, Hizmetler,
   Görünüm, Araçlar. Değişiklikler kaydedilince program yeniden başlatılmadan
   uygulanır; fiyat değişince tablo yeniden hesaplanır.
2. ✅ Fiyatlarda her alanın yanında birimi yazar; boş, negatif ve sayı olmayan
   değer kaydedilmez. "25 sayfa çift yüz, yarısı renkli" örnek hesabı gösterilir.
3. ✅ Yazıcılar elle yazılmaz; Windows'taki kurulu yazıcı listesinden seçilir.
4. ✅ Sunucu sekmesi: adres, dükkan anahtarı, yoklama süresi ve "Bağlantıyı
   dene". Anahtar hiçbir yere — çıktıya, günlüğe, siteye giden veriye —
   yazılmaz; yalnız `ayarlar.json` içinde durur.
4b. ✅ **Dükkan girişi (2026-11-17 sözleşmesi):** e-posta + şifre ile
   `POST /api/program/giris`; sunucu cihaza özel anahtar döndürür ve anahtar
   `ayarlar.json`a yazılır. Şifre hiçbir yerde saklanmaz. "Çıkış yap"
   `POST /api/program/cikis` gönderir ve anahtarı temizler. Giriş yokken
   program tam çalışır; yalnız yoklama kapalıdır ve alt satır "Siteden dosya
   almak için giriş yapın" yazar. Girişten hemen sonra fiyatlar siteye
   gönderilir; hizmetler site panelinden okunup `ayarlar.json`a yazılır.
   Hizmetler siteye yalnız Ayarlar'da değiştirilip kaydedilince gönderilir.
   401/403'te yoklama durur, neden kullanıcıya gösterilir.
5. ✅ Hizmetler: anahtarlar tam olarak `sb, renkli, tek, cift, A4, A3, foto`;
   dükkan açık/kapalı ve en çok 200 karakterlik duyuru. Kaydedilince siteye
   gönderilir.
6. ✅ Çok dükkân: anahtar dükkana ve cihaza özeldir; girişte dükkan adı durum
   satırında görünür. Fiyat değişiminde `PUT /api/dukkan/fiyatlar` (dört fiyat
   + `dosya_tamami_renkli` + `a3_carpani`), hizmet değişiminde
   `PUT /api/dukkan/hizmetler` gönderilir. Hata sessiz kalmaz; birkaç kez
   yeniden denenir.
7. ✅ Siteden gelen işte müşterinin seçimleri (kopya, tek/çift yüz, renk,
   kâğıt) satırın ilk ayarı olur; program yine kendi sayar. Sitenin tahmin
   fiyatı programın hesabından farklıysa Not sütununda yazar.
8. ✅ Ayarların doğrulama ve atomik yazma mantığı arayüzden ayrıldı
   (`ayar_yonetimi.py`); uçlar yerel sahte sunucuyla gerçek sözleşmeye göre
   denendi. Toplam test sayısı 190.
9. ✅ Word/PowerPoint → PDF sırası: önce Microsoft Office, olmazsa
   LibreOffice. Araç yolları Ayarlar → Araçlar sekmesinden elle seçilebilir.
10. ✅ A3 çarpanı: `fiyatlar.json` içinde `a3_carpani` (yoksa 2); 0 ve negatif
    reddedilir; A3 satırının tutarı çarpanla çarpılır. Kasa özeti ve CSV bu
    tutarı gösterir.

**Bitince:** Dükkan sahibi fiyatı, yazıcıyı, duyuruyu programın içinden
değiştirir; site her dükkanın kendi fiyat ve hizmetlerini görür.

**Kalan:** Canlı siteyle gerçek giriş denemesi dükkan sahibinde; sunucudaki
`/api/dukkan/*` uçlarının canlıda çalıştığı henüz doğrulanmadı. Ayarlar
penceresi gerçek kullanıcıyla denenmedi.

### Sürüm 1.0 öncesi düzeltme planı — 🔧 başladı (2026-11-19)

**Amaç:** 19 Kasım incelemesinde bulunan sorunları kapatmak; sonra dükkân
denemesi ve 1.0. Yeni özellik yok. Görevler, kararlar ve kartlar:
`gorevler/BENIOKU.md`.

Fazlar:

0. ◐ Hazırlık: ✅ kurallar ve görev kartları (C0); ⏳ VPS'te test ortamı
   (D0).
1. ◐ Kritik: ✅ kopya sayısı her baskıda (C2), ✅ pencere donmasın (C4),
   ✅ QR dükkânın kendi adresine (C1), ✅ basılmamış site işini silme
   güvenliği (C5), ✅ siteden gelen işi tek bilgisayar alır (C3) —
   `main`'de, canlıya kurulum bekliyor; ⏳ eski anahtar ve varsayılan
   dükkân kapanır (V1, VPS ajanında).
2. ✅ Önemli: küçük renk kuralı (C6), "Gönder" taramayı beklemesin (C7),
   şifre sıfırlama komutu (C8), yöneticiye iki adımlı doğrulama (C9) —
   `main`'de; D1–D4 — kod bitti, birleştirme bekliyor. Hepsi canlıya
   kurulum bekliyor.
3. ✅ Küçük düzeltmeler ve belgeler: D5–D13 — kod bitti, birleştirme
   bekliyor.
4. ⏳ Sunucu bakımı: V2–V6.
5. ⏳ Paket ve dükkân denemesi: SumatraPDF, Windows testleri ve EXE, paket
   0.9, uçtan uca prova, Sürüm 3'teki 10 satırlık baskı tablosu.

**1.0 kapısı:** bütün görevler bitti; baskı tablosu iki Konica'da doğru;
dükkân bir tam gün kayıp ya da yanlış baskı olmadan çalıştı.

## Sonraya bırakılanlar

Sürüm 3 dükkanda oturmadan başlanmaz:

- Otomatik makine seçimi (siyah-beyaz iş → siyah-beyaz makine, renkli → C750i).
- Kâğıt türü (kuşe parlak/mat) ve tepsi seçimi.
- Bir kâğıda birden çok sayfa (slaytlar için 2, 4, 6'lı) ve sayfa aralığı.
- Baskı öncesi kontroller (çözünürlük, boş sayfa) ve müşteriye önizleme.
- Hazır ders notları bölümü: öğrenci dosya yüklemeden dersi seçer.
- Kitap işleri: spiral cilt "elle yapılan iş" olarak sıraya eklenir.
- Vesikalık ve fotoğraf (DS40).
- Müşteriye "hazır" bildirimi, süre tahmini, sitede ödeme.
- Çalışansız tam self servis.

Plandan çıkarılanlar: WhatsApp ile dosya alma (yerini yükleme sayfası aldı) ve
fiyat kataloğu (fiyat kasada alınıyor).

## 1.0 sonrası: yapay zekâ ile dosya işleri (OpenAI)

Karar (kullanıcı, 2026-11-24): dosyalarla ilgili dört iş yapay zekâyla
yapılacak; sağlayıcı **OpenAI API**. Sürüm 1.0 (P1–P5) bitmeden başlanmaz.

**Neden sunucuda yerel model yok:** VPS'te boş bellek ~620–730 MB (Minecraft
ile paylaşılıyor), ekran kartı yok. Küçük yerel modeller yavaş, Türkçesi
zayıf; bellek dolarsa işletim sistemi copyg'yi kapatabilir. Model OpenAI'nin
sunucusunda çalışır; copyg yalnız istek gönderir, yanıtı alır.

**Görevler (bu sırayla):**

| Kod | İş | Nerede | Ne gönderilir |
|---|---|---|---|
| Y1 | Yapay zekâ katmanı: tek ve ince bir bağlantı modülü (sağlayıcı değişirse yalnız o değişir), anahtar okuma, zaman aşımı, hata ve maliyet kaydı, aç/kapa ayarı | Program + sunucu | — |
| Y2 | Baskı öncesi kontrol: bulanık/eğri tarama, kenarda kesilecek yazı, boş sayfa, yanlış yön için uyarı (Not sütunu) | Dükkân programı, sayım sırasında | Sayfaların küçük resimleri |
| Y3 | Ayar önerisi: belge türüne göre (ödev, sunum, kimlik, fotoğraf) yüz, kâğıt, renk, sayfa düzeni önerisi | Müşteri sayfası, göndermeden önce | Tarayıcının çizdiği ilk birkaç sayfanın küçük resmi |
| Y4 | Müşteriye dosya yardımı: dosya hakkında kısa soru-yanıt | Müşteri sayfası | Dosyanın bilgileri (sayfa, renk, ayar); içerik yalnız izinle |
| Y5 | Ek hizmet: çeviri, yazım düzeltme, özet (dükkânın ücretli hizmeti) | Dükkân programı, "Çevir / Düzelt" düğmesi | Belgenin tamamı, yalnız müşteri isterse |

**Gizlilik kuralları (hepsi için):**

- Müşteri sayfasında açık onay kutusu ("Dosyam yapay zekâ ile kontrol
  edilsin"); işaretlenmezse dosya hiçbir yere gitmez.
- Kontrol ve öneri için belgenin tamamı değil, yalnız küçük sayfa resimleri.
- Gönderilen hiçbir şey copyg'de saklanmaz; OpenAI'nin API veri saklama
  koşulları kurulumdan önce okunur ve dükkân sahiplerine açıkça yazılır.
- API anahtarı depoya girmez; sunucuda ve programda gizli ayar olarak durur.

**Gerekenler ve açık kararlar:**

- `platform.openai.com` üzerinde API hesabı ve anahtar (ChatGPT aboneliği
  API için geçmez; faturalama ayrı, kullanım başına).
- Model seçimi uygulama başlarken OpenAI'nin güncel model ve fiyat
  sayfasından yapılır: görsel okuyabilen bir model gerekir. Zor işlerde
  (Y5) güçlü model; basit işlerde (Y2, Y3) gerçek dosyalarda kalitesi
  ölçülüp tutarsa daha ucuz model.
- Maliyet aylık aboneliğe mi dahil, Y5 ayrı mı ücretlendirilir: kullanıcı
  karar verecek.
- Her iş başlamadan önce kartı `gorevler/` altına yazılır; önce test kuralı
  geçerli (yapay zekâ yanıtları testlerde sahte yanıtla denenir, gerçek
  istek atılmaz).

## Açık sorular

1. **Bir kısmı renkli olan dosyada kasada nasıl fiyat alınıyor?** Yalnızca
   renkli sayfalar mı renkli fiyattan, yoksa dosyanın tamamı mı?
   **Cevap (2026-11-19):** Yalnız gerçekten renkli sayfalar renkli fiyattan;
   çift yüzde her yüz kendi fiyatını öder; sayfanın %0,5'inden azı renkliyse
   siyah-beyaz sayılır (görev C6). Fiyatları her dükkân kendisi belirler.
2. Siyah-beyaz Konica'nın modeli nedir? A3 basıyor mu?
3. Dükkan bilgisayarında Windows'un hangi sürümü var ve yazıcılar hangi adla
   kurulu? ("Yazıcılar ve tarayıcılar" listesindeki adlar.)
4. O bilgisayarda Microsoft Office (Word ve PowerPoint) kurulu mu? Kuruluysa
   LibreOffice gerekmez. **Cevap (2026-11-19):** Dükkânda Microsoft Office var.
5. Yükleme sayfası için alan adı var mı? **Cevap (2026-11-19):** Alan adı:
   copyg.tech (kurulu).
6. Makinelerde çalışmayan özellikler hangileri? (çift yüz, tepsi, zımba)
7. C750i'de A3 kâğıt hangi tepside duruyor? **Cevap (2026-11-19):**
   Tepsiler değişiyor; tepsi seçimi 1.0'dan sonraya bırakıldı.

1. soru Sürüm 1'i etkiler. Diğerleri Sürüm 3'teki dükkan denemesine kadar
bekleyebilir.

## Çalışma kuralları

- Bu klasörde dosya değiştiren her oturum, bitirmeden `PROJE_HARITASI.md`
  dosyasını günceller: değişiklik günlüğüne bir satır ve "Şu anki durum"
  bölümü. Kuralların tamamı o dosyanın başında ve `CLAUDE.md` içindedir.
- Oturum bitmeden testler çalıştırılır. Program açılmaz ya da yarım halde
  bırakılacaksa bu, "Şu anki durum"a yazılır.
- Para ve baskı ayarı hesaplayan kod testsiz değiştirilmez.
- Emin olunmayan durumda sistem tahmin yürütmez; müşteriye ya da çalışana sorar.
- Makine bilgisi kaynağı gösterilerek yazılır; bilinmeyen bilgi tahmin
  edilmez, ⏳ ile işaretlenir.

## Kaynaklar

- bizhub C750i veri sayfası (Konica Minolta, Nisan 2021):
  https://praxi.gr/homepage/wp-content/uploads/2022/02/bizhub-C750i-datasheet_1.pdf.pdf
- bizhub C750i ürün sayfası:
  https://www.konicaminolta.eu/digital-workplace/printing-devices-discontinued/bizhub-c750i
- bizhub C750i kullanım kılavuzu, Direct Print:
  https://manuals.konicaminolta.eu/bizhub-C750i/EN/contents/id01-_104677980.html
- DNP DS40 özellikleri:
  https://imagingspectrum.com/products/dnp-ds40-dye-sub-printer-ds40
  https://www.bhphotovideo.com/c/product/770287-REG/Dnp_DS40_DS_40_Professional_Photo.html
  https://www.adorama.com/dnpds40.html
- SumatraPDF komut satırından yazdırma seçenekleri:
  https://www.sumatrapdfreader.org/docs/Printing.md
