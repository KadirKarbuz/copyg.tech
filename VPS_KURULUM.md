# VPS KURULUMU — copyg.tech

Bu dosya, VPS'te yapılanların kaydıdır. Kaynak: VPS'teki Claude oturumunun
2026-11-15/16 tarihli kurulum raporu. Bu bilgisayardan VPS görülemez; aşağıdaki
her şey o rapora dayanır.

Son güncelleme: 2026-11-22

## Durum

- **https://copyg.tech çalışıyor; sürüm 4 (çok dükkân) yayında** —
  2026-11-17 15:38 UTC'den beri. Caddy 127.0.0.1:8766'ya (`copyg-v4.service`,
  `/opt/copyg/v4/sunucu`) gidiyor. Kaynak bu depodaki `sunucu/`; canlıya
  kurulum depodaki `main`'den yapılır (aşağıda "Depodan canlıya kurulum").
- **Eski `copyg.service` (sürüm 3, port 8765) durduruldu**, silinmedi;
  geri dönüş için hazır (aşağıda).
- **Dükkân programı e-posta/şifreyle giriş yapar** (`POST /api/program/giris`)
  ve cihaza özel bir anahtar alır; anahtar programın `ayarlar.json`una
  kendiliğinden yazılır, şifre kaydedilmez. Elle anahtar yazmak gerekmez.
- **Depoda canlıdakinden yeni kod var (2026-11-22):** Faz 1, Faz 2 ve D1–D13
  sunucu değişiklikleri `main`'e girdikçe "Depodan canlıya kurulum"
  adımlarıyla yüklenmeli. VPS bakım görevlerinin (`gorevler/V*.md`) sonucu
  VPS ajanının kendi raporundadır.
- **Gizli değerler bu dosyaya bilerek yazılmaz.**

## Sunucu

| Konu | Değer |
|---|---|
| Sağlayıcı | Hostinger (alan adından anlaşılan) |
| İşletim sistemi | Ubuntu 24.04.5 LTS |
| Python | 3.12.3 (`/usr/bin/python3`) |
| Disk | 44 GB boş |
| Bellek | 3,9 GB toplam, swap yok; yaklaşık 500–640 MB boş |
| IP | 187.126.31.128 (IPv6: 2a02:4780:7e:cabe::1) |
| DNS | `copyg.tech` ve `www.copyg.tech` bu sunucuya çözülüyor |
| SSH | Port 22 |
| Aynı sunucudaki diğer servis | Minecraft (`minecraft.service`, port 25565, yaklaşık 2,6 GB bellek) |

## Ne kuruldu

- **Uygulama:** `/opt/copyg/sunucu` (7 dosya). Sahibi `copyg` adlı kabuksuz
  sistem kullanıcısı; `ayarlar.json` yalnızca ona açık.
- **Servis:** `/etc/systemd/system/copyg.service`
  - `/usr/bin/python3 /opt/copyg/sunucu/sunucu.py` çalıştırır.
  - Çökerse yeniden başlar; açılışta kendiliğinden başlar.
  - `TZ=Asia/Famagusta` (sıra numarası dükkan saatiyle gece yarısı sıfırlanır).
  - Bellek tavanı 400 MB.
  - Sıkılaştırılmış: yalnızca `veri/` klasörüne yazabilir.
- **Caddy 2.11.9** (resmî apt deposundan): `/etc/caddy/Caddyfile`
  - HTTPS'i yapar, istekleri `127.0.0.1:8765`'e aktarır.
  - Sertifika Let's Encrypt, 13 Şubat 2027'ye kadar geçerli; Caddy kendisi yeniler.
  - Erişim kaydı tutulmuyor (müşteri IP adresi saklanmıyor).
  - İstek gövdesi sınırı 60 MB. `www.copyg.tech` ana adrese yönleniyor.
- **Güvenlik duvarı (ufw) etkin:** 22, 80, 443 ve 25565 açık; 443 ayrıca UDP
  olarak da açık (HTTP/3). 8765 dışarıya kapalı.
- **Traefik durduruldu, silinmedi.** Sağlayıcının hazır şablonundan gelen,
  hiçbir siteye hizmet etmeyen bir Docker konteyneriydi
  (`/docker/traefik/docker-compose.yml`) ve 80/443'ü tutuyordu.
- **Not dosyası:** `/opt/copyg/GUNCELLEME.md` (yeni sürüm adımları, geri dönüş).

## VPS'teki ayarlar (`/opt/copyg/sunucu/ayarlar.json`)

Bu klasördeki `sunucu/ayarlar.json`'dan farkları:

| Ayar | VPS'teki değer |
|---|---|
| `dinleme_adresi`, `port` | `127.0.0.1`, `8765` (değişmedi) |
| `gizli_anahtar` | 64 karakterlik rastgele değer |
| `sayfa_url` | `https://copyg.tech` |
| `saatlik_ip_limiti` | 600 (geçici, aşağıya bakın) |

Yeni sürüm gönderilirken VPS'teki `ayarlar.json`'ın **üzerine yazılmaz**.

## Açık sorunlar

1. **Büyük dosyalar başarısız oluyordu — ÇÖZÜLDÜ (2026-11-16).** VPS'te
   45 MB yükleme başarılı, tepe bellek 60 MB. Yeni kod yüklemeyi belleğe almadan, 64 KB'lık
   tamponla doğrudan geçici diske yazıyor; ZIP de parça parça açılıyor.
   VPS'e yüklendikten sonra 50 MB'lık yükleme yeniden ölçülmeli. Eski
   durum (düzeltmeden önce) şöyleydi: uygulama yüklemeyi bellekte işliyor
   ve dosya boyutunun yaklaşık 12 katı bellek kullanıyordu. 400 MB tavanla
   ölçülen:

   | Yükleme | Sonuç |
   |---|---|
   | 20 MB | Başarılı, tepe 258 MB |
   | 30 MB | Başarılı, tepe 380 MB |
   | 36 MB | Servis öldürüldü, müşteri 502 aldı |
   | 49 MB | Servis öldürüldü, müşteri 502 aldı |

   Servis her seferinde 3 saniyede geri geldi. Bellek tavanı yükseltilmeli
   diye düşünülmüştü; **artık gerekmiyor** (yeni kod belleğe almıyor).
   `dosya_limiti_mb` 50 olarak kalabilir.
2. **Yükleme sınırı herkesi tek kişi sayıyordu — ÇÖZÜLDÜ (2026-11-16).**
   `saatlik_ip_limiti` yeniden 60. Gerçek müşteri adresi Caddy'nin
   `X-Forwarded-For` başlığından okunuyor (yalnızca yerel bağlantıdan
   gelen isteklerde güvenilir). Yükleme sonrası `saatlik_ip_limiti` tekrar
   60'a indirilebilir; 600 yalnızca geçiciydi.
3. **Toplam depolama sınırı yoktu — ÇÖZÜLDÜ (2026-11-16).** VPS'te 2048 MB. `toplam_depolama_limiti_mb` (varsayılan 2048 MB);
   sınır aşılırsa yükleme 507 ile reddedilir, ZIP açıldıktan sonra da
   yeniden denetlenir.
4. **Dışarıdan erişim — çalışıyor.** Kullanıcı telefondan yükleme yaptı
   (2026-11-16, sıra 4).
5. **Yeniden başlatma (reboot) denenmedi.** Traefik'in açılışta kapalı
   kaldığı görülmedi; açılırsa Caddy ile 80/443 için çakışır.
6. **Gizli anahtar iki yerde daha geçiyor:** VPS'te Claude Code oturum
   kaydında (`/root/.claude` altında) ve kurulum raporunun yapıştırıldığı
   sohbette. İstenirse anahtar yenilenir: VPS'te `ayarlar.json` içinde
   değiştirilir, servis yeniden başlatılır, yeni değer dükkan programına yazılır.
7. **Sağlayıcı panelinden tek tıkla uygulama kurulursa** Traefik yeniden
   açılabilir ve Caddy ile çakışır.
8. **Yedekte müşteri dosyaları ve gizli anahtar var.** 2026-11-16
   güncellemesinden önce alınan yedek `/root/copyg-once-<tarih-saat>.tgz`.
   Yeni sürüm sorunsuz çalıştığı görülünce silinmeli; yoksa müşteri
   dosyaları 24 saatten uzun saklanmış olur.
9. **Sayfa yazısı ile davranış henüz uyuşmuyor.** Sayfa "dükkana ulaşınca
   silinir" diyor; sunucu ise yalnızca dükkan programı silerse ya da 24 saat
   dolunca siliyor. Program bağlanınca uyuşacak. Güncelleme sırasında iki
   müşteri işi bekliyordu (15 Kasım 23:25 ve 16 Kasım 01:24).
10. **Latin dışı dosya adları — kodda düzeltildi, VPS'e gönderilecek.**
    `YASAL_AD` yalnızca Latin/Türkçe harflere izin veriyordu; "Документ для
    печати.pdf" "_ _ _.pdf" oluyordu. Yeni kod bütün yazı sistemlerinin
    harflerini korur; yol ayırıcıları ve kontrol karakterleri yine `_` olur.
    16b paketiyle yüklenecek.
11. **Canlıdaki `sunucu.py` özeti ile buradaki kopya uyuşmuyor.** VPS'te
    acil düzeltme sonrası özet `ff16609e…` bildirildi; buradaki dosya aynı iki
    değişiklik uygulandıktan sonra `04d7cb61…` çıktı (dosya = 16 Kasım sürümü
    + tam olarak bu iki satır). Yani VPS'teki kopyada bu ikisinden başka en az
    bir fark var (muhtemelen düzeltme sırasında biçim/yorum değişikliği).
    16b paketi yüklenince her iki taraf da `99c5297e…` olacak; asıl kabul
    ölçütü bu olmalı.

## Sık gereken komutlar (VPS'te)

    systemctl status copyg            servis çalışıyor mu
    systemctl restart copyg           servisi yeniden başlat
    journalctl -u copyg -n 50         son kayıtlar
    curl -s https://copyg.tech/api/saglik     {"durum": "tamam"} dönmeli

Traefik'i geri açmak (Caddy'yi kapatır):

    systemctl disable --now caddy
    cd /docker/traefik && docker compose start

## Kodun yeni sürümünü göndermek

Adımlar VPS'te `/opt/copyg/GUNCELLEME.md` içinde yazılı. Özet: yeni dosyalar
`/opt/copyg/sunucu` altına konur, `ayarlar.json`'a dokunulmaz, servis yeniden
başlatılır, sağlık kontrolü yapılır.

## 2026-11-16 sürümü (VPS'e yüklendi)

Dosyalar:

    sunucu/gonderim/copyg-surum-2026-11-16.zip
    sunucu/gonderim/surum-2026-11-16/   (açılmış hâli + sha256.txt)

Pakette yalnızca değişen dosyalar var: `sunucu.py`, `site/index.html`,
`site/diller.js` ve `YUKLEME_ADIMLARI.md`. **`ayarlar.json` pakette yok**;
VPS'teki dosya olduğu gibi kalır (gizli anahtar korunur).

Kodda yapılanlar:

- Yükleme ve ZIP açma artık parça parça diske yazıyor (bellek sorunu, açık
  sorun 1).
- `X-Forwarded-For` ile gerçek müşteri IP'si (açık sorun 2).
- `toplam_depolama_limiti_mb` (açık sorun 3).
- Gizlilik yazısı beş dilde "dükkana ulaşınca silinir" oldu.

VPS'teki adımlar `YUKLEME_ADIMLARI.md` içinde; özet: servisi durdur, yedek
al, üç dosyayı kopyala, servisi başlat, sağlık + 50 MB yükleme denemesi.

## 2026-11-16b düzeltme sürümü (VPS'e yüklendi, 2026-11-17)

Dosyalar:

    sunucu/gonderim/copyg-surum-2026-11-16b.zip
    sunucu/gonderim/surum-2026-11-16b/   (açılmış hâli + sha256.txt)

Pakette yalnızca `sunucu.py` ve yükleme adımları var; `ayarlar.json` ve site
dosyaları değişmiyor. Canlıya çıkınca beklenen özet: `99c5297e…`.

Kodda yapılanlar:

- `X-Dosya-Adi` başlığı `quote()` ile yüzde kodlanıyor (VPS'teki acil
  düzeltmenin aynısı; artık asıl kopyada da var).
- `dosya_adi_temizle` bütün yazı sistemlerinin harflerini/rakamlarını korur;
  birleşik işaretler, boşluk, `. _ -` kalır. Yol ayırıcıları ve kontrol
  karakterleri `_` olur; `../` ve sürücü harfi kaçışı engelli.
- `X-Dosya-Adi` için Türkçe, Arapça, Rusça ve Farsça adlarla yükle-indir
  testi eklendi (bayt bayt aynı içerik, başlık çözülünce aynı ad).

## Sürüm 4 — çok dükkanlı site (yayında, 2026-11-17 15:38 UTC)

Kaynak: GitHub deposu `KadirKarbuz/copyg.tech` → `sunucu/` (VPS'te
`/root/copyg-repo`, deploy key `~/.ssh/copyg_repo_deploy`, yazma izinli).
Eski çalışma kopyası `/root/copyg-v4/sunucu` artık kaynak değildir. Kurulu kopya
`/opt/copyg/v4/sunucu`, servis `/etc/systemd/system/copyg-v4.service`
(copyg.service'in aynısı; yollar `/opt/copyg/v4/...`, port 8766).
`/opt/copyg/v4/sunucu/ayarlar.json` canlı ayarların kopyasıdır (yalnız
`port` 8766); canlı `ayarlar.json`'a dokunulmadı.

### Ne değişti

- Dükkan sahibi `/kayit` sayfasında kaydolur (ad, e-posta, şifre, telefon,
  adres). Hesap `bekliyor` durumunda başlar; onaylanmadan `/d/<kod>`,
  QR ve program anahtarı çalışmaz.
- Yönetici paneli `/yonetim`: bekleyen kayıtları onayla/reddet, dükkanı
  askıya al/yeniden aç, dükkan listesi, bugünkü iş ve bekleyen iş sayısı.
- Dükkan paneli `/panel`: açık/kapalı, kısa duyuru, hizmetler (sb, renkli,
  tek, cift, A4, A3, foto), QR (indir/yazdır), bağlantı, programdan gelen
  fiyatlar (salt okunur), program anahtarı oluştur/yenile.
- Müşteri sayfası `https://copyg.tech/d/<kod>`: dosya seç → önizle ve
  ayarla → fiyatı gör → gönder → sıra numarası. PDF sayfaları tarayıcıda
  pdf.js ile çizilir, renk taraması tarayıcıda yapılır, tahmini fiyat anında
  güncellenir; "Kesin tutarı dükkan onaylar" notu görünür. "Gönder" taramayı
  beklemez: taraması bitmemiş dosyada yarım renk listesi gönderilmez
  (siyah-beyaz seçimde sayfa sayısı gider ve tahmin kesindir; renkli seçimde
  tahmin verilmez, fiyatı dükkân programı hesaplar). Renk kuralı programla
  aynıdır: renkli alan %0,5'i geçmezse sayfa siyah-beyaz.
- Ana sayfa `/` geçiş süresince **varsayılan dükkanın** (eski tek dükkan)
  yükleme sayfasıdır; eski QR'lar çalışmaya devam eder.
- Veri SQLite'ta: `veri/copyg.db`. Dosyalar `veri/dosyalar/d<id>/<iş>/`.
  Varsayılan dükkanın dosyaları eski yerinde (`veri/dosyalar/<iş>/`).
  İlk açılışta `isler.json` ve `sayac.json` aktarılır,
  `*.aktarildi` adıyla saklanır.
- Şifreler `hashlib.scrypt` (n=2^14, r=8, p=1, 16 bayt tuz); program
  anahtarları ve oturum jetonları yalnız SHA-256 özetiyle tutulur.
  Oturum çerezi `__Host-oturum` (HttpOnly; Secure; SameSite=Lax; 12 saat).
  Panel/yönetim değişiklikleri `X-CSRF` başlığı ister; giriş/kayıt yalnız
  JSON kabul eder. 15 dakikada IP ve e-posta başına 10 hatalı giriş, IP
  başına saatte 5 kayıt.
- **Yönetici için iki adımlı doğrulama (C9, isteğe bağlı).** Açıksa
  `POST /api/hesap/giris` şifre doğruysa `kod` alanını da ister (telefondaki
  doğrulama uygulamasının 6 haneli kodu, TOTP/RFC 6238, 30 sn, ±1 adım).
  Kod yoksa 401 `{"kod_gerekli": true, "kod_yanlis": false}`; yanlışsa 401
  `{"kod_gerekli": true, "kod_yanlis": true}` ve hatalı giriş sayılır. Aynı
  kod iki kez geçmez. Dükkân girişi değişmedi. Gizli anahtar `yonetici`
  tablosunda (`totp_gizli`, `totp_son_adim`); sütunlar açılışta eklenir.
- Yeni sınırlar (ayarlar.json'a eklenmedi, varsayılanlar geçerli):
  `dukkan_depolama_limiti_mb` 512, `dukkan_saatlik_yukleme_limiti` 300,
  `eski_anahtar_gecerli` true, `ana_sayfa_varsayilan_dukkan` true,
  `oturum_saati` 12, `giris_deneme_limiti` 10, `kayit_saatlik_limiti` 5.
- Eski korumaların hepsi aynen duruyor (imza, ZIP yol kaçışı ve şişme,
  ad temizleme, `quote()` başlık, 24 saat silme, X-Forwarded-For, toplam
  depolama). Ek olarak CSP, nosniff, Referrer-Policy: no-referrer
  (dükkan kodu başka sitelere sızmasın), X-Frame-Options: DENY.
- QR saf Python ile üretilir (`qrkod.py`, ek paket yok).

### Program için API sözleşmesi (son hâli)

Kimlik: `X-Anahtar: <dükkan anahtarı>`. Anahtar panelden oluşturulur ve
yalnız o anda bir kez gösterilir (veritabanında özeti var; sonradan
görülemez, yalnız yenilenir). Eski `gizli_anahtar` geçiş süresince
varsayılan dükkandır (`eski_anahtar_gecerli: false` ile kapanır). Askıdaki
ya da onaysız dükkanın anahtarı 401 alır. Başka dükkanın işi her uçta 404.

| Uç | Açıklama |
|---|---|
| `GET /api/isler[?durum=bekliyor]` | Yalnız o dükkanın işleri; yanıtta `is_alici` (bu cihaz iş alan mı) ve `alici_cihaz`. İş almayan cihaza liste boş gelir |
| `GET /api/is/<id>/dosya` | Dosya; ad `X-Dosya-Adi` başlığında yüzde-kodlu. Eski yol `GET /api/dosya/<id>` de çalışır. İş almayan cihaza 409 |
| `DELETE /api/is/<id>` | İşi ve dosyasını siler (dükkânın her cihazından serbest) |
| `POST /api/is/<id>/durum` | `{"durum": "bekliyor"\|"basildi"\|"iptal"}`. Eski yol `POST /api/durum/<id>` de çalışır |
| `GET /api/dukkan` | `{ad, kod, sayfa, acik, duyuru, hizmetler, fiyatlar, fiyat_zamani, is_alici, alici_cihaz}`. `sayfa` dükkânın müşteri sayfasıdır (`/d/<kod>`); programın QR'ı bunu kullanır |
| `PUT /api/dukkan/fiyatlar` | fiyatlar.json içeriği; `tek_yuz`, `tek_yuz_renkli` (YÜZ başına), `cift_yuz`, `cift_yuz_renkli` (YAPRAK başına) 0 veya üstü sayı, `dosya_tamami_renkli` true/false; eksik/negatif/metin → 400. Fazla alanlar yok sayılır. Yalnız iş alan cihazdan; öteki cihaza 409 |
| `PUT /api/dukkan/hizmetler` | Kısmi: `{"acik": bool, "duyuru": "≤200", "hizmetler": {"renkli": false, ...}}`; panel ile aynı veri |
| `POST /api/program/giris` | `{"eposta", "sifre", "cihaz"}` (anahtarsız). Onaylı dükkan → 200 `{"anahtar", "dukkan"}` (`dukkan` içinde `is_alici`, `alici_cihaz`); her girişte bu cihaza özel YENİ anahtar. Onaysız → 403 `{"durum": "bekliyor"\|"reddedildi"\|"askida"}`. Yanlış → 401. Giriş sınırı (15 dk'da 10 hata) burada da geçerli |
| `POST /api/program/cikis` | `X-Anahtar` ile; o anahtarı siler. Sonra 401 |
| `GET /api/program/surum` | İndirme sayfası için `{hazir, surum, dosya, sha256, boyut, tarih}` |

Anahtarlı uçlarda: bilinmeyen anahtar 401; bilinen anahtar ama dükkan
askıda/reddedildi → 403 `{"durum": ...}` (hemen, önbellek yok). Panelde
"Bağlı cihazlar" listesi (cihaz adı, bağlanma, son kullanım) ve tek tek
"Bağlantıyı kes" var; panelden elle cihaz anahtarı da üretilebilir.

**İş alan bilgisayar (2026-11-19, C3).** Bir dükkânda siteden gelen işi
tek cihaz alır (`program_anahtar.is_alir`). Dükkânda iş alan yoksa (ilk
bağlanan ya da iş alanın bağlantısı kesilmiş) ilk soran cihaz iş alan olur.
Panelde "İşleri bu bilgisayar alsın" ile değiştirilir
(`POST /api/panel/cihaz/<id>/alici`, oturum + CSRF). Fiyatların kaynağı da
iş alan cihazdır; öteki cihazlar fiyatı siteden alır. Eski veritabanına
`is_alir` sütunu açılışta kendiliğinden eklenir.

`GET /api/isler` her işte: `id, sira, tarih, olusturma, ad, dosya, boyut,
kopya, baski (tek|cift), renk_modu (sb|renkli), kagit (A4|A3),
sayfa_tahmini (int|null), renkli_sayfalar (liste|null), tahmini_fiyat
(sayı|null), ayar, kaynak, durum`. `sayfa_tahmini`/`renkli_sayfalar`
tarayıcının bildirdiğidir; program başlangıç ayarı olarak alır ama kendi
sayımını yapar. `tahmini_fiyat` sunucuda yeniden hesaplanır (tarayıcının
fiyatına güvenilmez).

`fiyatlar` ayrıca isteğe bağlı `a3_carpani` alır (yoksa 2; 0, negatif,
metin → 400). A3 tahmini = A4 tutarı × a3_carpani.

Fiyat kuralı (`sunucu.fiyat_hesapla` = `site/fiyat.js fiyatHesapla`):
siyah-beyazda renkli yüz yok; renklide yalnız renkli sayfalar renkli
fiyattan (`dosya_tamami_renkli` ya da renk bilgisi yoksa hepsi); tek yüz
yüz başına; çift yüz yaprak fiyatı/2 yüz başına, yalnız dolu yüzler sayılır
(son yaprağın boş yüzü ücretsiz); sonuç × kopya, kuruşa yarım-yukarı
yuvarlanır. A3'te tutar a3_carpani ile çarpılır (kopyadan önce). Fiyat yoksa ya da
sayfa sayısı bilinmiyorsa (Word/PowerPoint, ZIP içeriği) `null` → "fiyat
dükkanda hesaplanır".
Renk (programla aynı): sayfa pdf.js ile 72 dpi × 0.5 ölçekte çizilir;
gri = Pillow convert("L") = (R*299 + G*587 + B*114)/1000, Pillow'un
tamsayı biçimi `(R*19595 + G*38470 + B*7471 + 0x8000) >> 16`; bir pikselde
R, G, B ile gri arasındaki en büyük fark > 20 ise sayfa renkli. Test, JS
sonucunu gerçek Pillow 10.2 çıktısıyla karşılaştırır.

### Testler

    cd /root/copyg-repo && COPYG_NODE=/root/copyg-v4/araclar/node.sh \
        python3 -m unittest sunucu.test_sunucu sunucu.test_dukkan

102 test, hepsi geçiyor, atlanan yok: eski 50 + 52 yeni (dükkan ayrımı,
onay akışı, 25 sayfa ve A3 fiyat örnekleri, JS–Python fiyat eşitliği
(~1800 durum), JS renk kuralı = Pillow, kapalı hizmet/dükkan, CSRF, giriş
sınırı, program girişi/çıkışı/cihaz kesme, askıdaki dükkan anahtarı,
anahtar/şifre özeti, QR geri okuma, indirme sayfası, beş dilde anahtar
eşitliği, eski veri aktarımı).

Araçlar (`/root/copyg-v4/araclar`, sisteme kurulmadı): node v26.13.1
(nodejs.org SHASUMS256 doğrulandı; `libatomic1` Ubuntu paketinden yalnız
bu klasöre açıldı, `node.sh` ile çalışır), pdfjs-dist 6.5.438 (npm sha512
integrity doğrulandı). Sunucuya giden pdf.js: `site/vendor/pdfjs/`
(legacy build, cmaps, standard_fonts, wasm; quickjs/eval kopyalanmadı).

### Depodan canlıya kurulum (her kod değişikliğinde)

    cd /root/copyg-repo && git pull
    COPYG_NODE=/root/copyg-v4/araclar/node.sh python3 -m unittest sunucu.test_sunucu sunucu.test_dukkan
    tar -C /opt/copyg/v4 -czf /root/copyg-v4-kod-once-$(date +%F-%H%M).tgz \
        --exclude=sunucu/veri --exclude=sunucu/ayarlar.json --exclude=sunucu/program sunucu
    install -o copyg -g copyg -m 644 sunucu/sunucu.py sunucu/qrkod.py sunucu/__init__.py /opt/copyg/v4/sunucu/
    rsync -a --delete --chown=copyg:copyg --chmod=D750,F644 sunucu/site/ /opt/copyg/v4/sunucu/site/
    systemctl restart copyg-v4 && curl -s https://copyg.tech/api/saglik

`ayarlar.json`, `veri/` ve `program/` canlıda kalır; depodan kopyalanmaz.
Kurulan commit'i not etmek için: `git -C /root/copyg-repo log -1 --oneline`.

### Bakım komutları (sürüm 4)

Komutlar servis kullanıcısıyla çalıştırılır (veritabanı dosyaları `copyg`
kullanıcısına aittir; root ile çalışınca yeni dosyalar root'a geçebilir).
Şifreler ekrana yazılmaz, hiçbir yere kaydedilmez (yalnız scrypt özeti).

    cd /opt/copyg/v4/sunucu
    sudo -u copyg python3 sunucu.py yonetici-ekle               # yönetici aç / şifresini değiştir
    sudo -u copyg python3 sunucu.py dukkan-sifre <eposta>       # dükkân şifresini sıfırla
    sudo -u copyg python3 sunucu.py yonetici-2fa <eposta>       # yönetici iki adımlı doğrulamayı aç
    sudo -u copyg python3 sunucu.py yonetici-2fa <eposta> --kapat   # kapat (telefon kaybolursa)

`dukkan-sifre`: yeni şifre iki kez sorulur (en az 10 karakter). Dükkânın
açık panel oturumları kapanır; programdaki cihaz anahtarları geçerli kalır,
dükkânın iş alması durmaz. Servisi durdurmak gerekmez.

`yonetici-2fa`: uç birimde bir QR ve gizli anahtar çıkar; telefondaki
doğrulama uygulamasıyla (Google Authenticator, Microsoft Authenticator,
Aegis...) okutulur, uygulamanın gösterdiği kod girilir. Kod tutmazsa hiçbir
şey kaydedilmez. Açıldıktan sonra yönetici girişi şifreden sonra kodu da
ister. Gizli anahtar ekranda göründüğü için komut başkasının göremeyeceği
bir oturumda çalıştırılmalı; ekran görüntüsü paylaşılmamalı.

### Programı indir sayfası

`https://copyg.tech/program` herkese açık. Paket yokken "Yakında" yazar.
Paket yüklemek için (EXE + fiyatlar.json + örnek ayarlar.json içeren zip):

    install -o copyg -g copyg -m 644 copyg-program-1.0.0.zip /opt/copyg/v4/sunucu/program/
    printf '{"surum": "1.0.0", "dosya": "copyg-program-1.0.0.zip"}' > /opt/copyg/v4/sunucu/program/surum.json
    chown copyg:copyg /opt/copyg/v4/sunucu/program/surum.json

SHA-256'yı sunucu kendisi hesaplar ve sayfada gösterir; servis yeniden
başlatılmaz.

### Hâlâ denenmemiş olanlar

- Sayfalar gerçek bir tarayıcıda/telefonda açılmadı (sunucuda tarayıcı
  yok). JS sözdizimi node ile, fiyat ve renk kuralları testle denetlendi;
  pdf.js'in tarayıcıda çizimi ve QR'ın telefonla okutulması denenmedi.
- Yönetici hesabı 2026-11-17'de kullanıcı tarafından açıldı.

### Geçiş (yapıldı: 2026-11-17 15:38:29–15:38:31 UTC)

    systemctl stop copyg
    tar -C /opt/copyg/sunucu -czf /root/copyg-gecis-once-$(date +%F-%H%M).tgz veri ayarlar.json
    chmod 600 /root/copyg-gecis-once-*.tgz
    systemctl stop copyg-v4
    cp -a /opt/copyg/sunucu/veri/isler.json /opt/copyg/sunucu/veri/sayac.json /opt/copyg/v4/sunucu/veri/ 2>/dev/null
    cp -a /opt/copyg/sunucu/veri/dosyalar/. /opt/copyg/v4/sunucu/veri/dosyalar/
    chown -R copyg:copyg /opt/copyg/v4/sunucu/veri
    systemctl start copyg-v4
    sed -i 's/reverse_proxy 127.0.0.1:8765/reverse_proxy 127.0.0.1:8766/' /etc/caddy/Caddyfile
    systemctl reload caddy
    curl -s https://copyg.tech/api/saglik
    systemctl enable copyg-v4

Geçiş sonrası denetim (15:39 UTC): `/api/saglik` tamam; `/`, `/kayit`,
`/giris`, `/program` 200; eski anahtarla `/api/isler` 200 (bekleyen iş
yoktu), `/api/dosya/<id>` anahtarı kabul etti (iş olmadığı için 404, 401
değil — dükkan programına sahte iş düşmesin diye deneme dosyası
yüklenmedi); anahtarsız 401. Yedek: `/root/copyg-gecis-once-2026-11-17-1538.tgz`,
`/root/Caddyfile-gecis-once-2026-11-17-1538`.

### Geri dönüş

    sed -i 's/reverse_proxy 127.0.0.1:8766/reverse_proxy 127.0.0.1:8765/' /etc/caddy/Caddyfile
    systemctl reload caddy
    systemctl start copyg

Sürüm 3'ün verisi `/opt/copyg/sunucu/veri` içinde dokunulmadan kalır.
Geçişten sonra sürüm 4'e gelen işler geri dönüşte sürüm 3'te görünmez.
Yedekler: `/root/copyg-once-b-2026-11-17-1504.tgz` (16b öncesi kod +
veri + ayarlar), `/root/copyg-yedek-v3-veri-2026-11-17-1524.tgz` (veri +
ayarlar). İkisinde de gizli anahtar var (root, 600). Açık sorun 8'deki
gibi müşteri dosyası içerebilirler; iş bitince silinmeli.


## Kayıt

- 2026-11-15/16 — VPS'teki Claude — İlk kurulum: uygulama, `copyg.service`,
  Caddy, ufw; Traefik durduruldu. Doğrulama listesi geçti.
- 2026-11-16 — Bu bilgisayar — Açık sorunlar 1-3 kodda düzeltildi, sayfa
  metni güncellendi, VPS sürüm paketi hazırlandı (gönderim/deneme VPS
  gününde).
- 2026-11-16 — VPS'teki Claude — 2026-11-16 sürümü yüklendi (`sunucu.py`,
  `site/index.html`, `site/diller.js`; özetler tuttu). `ayarlar.json`:
  `toplam_depolama_limiti_mb` 2048 eklendi, `saatlik_ip_limiti` 600 → 60.
  45 MB yükleme başarılı, tepe bellek 60 MB. Servis iki kez birkaç saniye
  durdu. Güncelleme öncesi yedek `/root` altında (açık sorun 8).
- 2026-11-16 03:25 — VPS'teki Claude — Acil düzeltme doğrudan VPS'te yapıldı:
  `sunucu.py` içinde `X-Dosya-Adi` başlığı `quote(...)` ile kodlanıyor (adında
  İ, ı, ş, ğ olan dosyalar indirilirken sunucu çöküyor, Caddy 502 dönüyordu).
  Canlıdaki özet `ff16609e…`. Yedek: `/root/copyg-sunucu.py-once-20261116-002534`.
  Bekleyen iki müşteri dosyası indirilebilir oldu. **Bu düzeltme bilgisayardaki
  asıl kopyaya ayrıca işlenmeli**; sonraki VPS güncellemesi asıl kopyadan
  yapılacak. Açık: Arapça/Rusça/Farsça dosya adları sunucuda `_` oluyor
  (`YASAL_AD`).
- 2026-11-16 — Bu bilgisayar — VPS düzeltmesi asıl `sunucu.py`'ye işlendi
  (`quote`, `X-Dosya-Adi`). `YASAL_AD` kaldırıldı; dosya adı temizliği bütün
  alfabeleri koruyor. Türkçe/Arapça/Rusça/Farsça adlarla yükle-indir testi
  eklendi (sunucu testleri 50). 16b paketi hazırlandı (özet `99c5297e…`);
  VPS'e gönderilmedi.
- 2026-11-17 — VPS'teki Claude — 16b yüklendi (zip içindeki sha256.txt
  tuttu, `99c5297e…`; önce kopyada 50/50 test). Sürüm 4 (çok dükkan)
  yazıldı: 90 test (1 atlandı: node yok). `/opt/copyg/v4`'te 8766'da
  çalışıyor; Caddy'ye bağlanmadı. pdf.js indirilemedi, JS denenmedi,
  yönetici hesabı açılmadı.
- 2026-11-17 15:38 UTC — VPS'teki Claude — A3 çarpanı, Pillow renk kuralı,
  program girişi/çıkışı + cihaz başına anahtar, Programı indir sayfası
  eklendi; pdf.js 6.5.438 yerleştirildi. 102 test geçti. Sürüm 4 yayına
  alındı (Caddy → 8766); denetimler geçti, geri dönülmedi.
- 2026-11-22 22:47 UTC — VPS'teki Claude — `gorevler/VPS.md` kartları
  (V6, V1, V2, V3, V5, V4) yapıldı; ayrıntı `gorevler/RAPOR_VPS.md`.
  Eski anahtar ve varsayılan dükkân kapandı, deneme dükkânları (id 2, 3) ve
  işleri silindi (önce yedek `/var/backups/copyg/*-V1-once-*`). `/root`
  altındaki veri içeren 3 eski yedek ve sürüm 3 müşteri verisi silindi.
  Gece yedeği: `copyg-yedek.timer` 01:30 UTC, 7 gün. 2 GB `/swapfile`,
  swappiness 10. Traefik konteyneri `restart=no`. Yeniden başlatma yapılmadı.
- 2026-11-23 19:02 UTC — VPS'teki Claude — `main` `00904c1` canlıya kuruldu
  (Faz 1, Faz 2, D1–D13). 141 sunucu testi geçti. Yedek: veritabanı
  `copyg-20261123-1902.db`, kod `/root/copyg-v4-kod-once-2026-11-23-1902.tgz`.
  Denetimler geçti; ayrıntı `gorevler/RAPOR_KURULUM.md`.
- 2026-11-24 22:49 UTC — VPS'teki Claude — `main` `bfc4043` (PR #8) canlıya
  kuruldu. 143 sunucu testi geçti. Yedek: veritabanı `copyg-20261124-2249.db`,
  kod `/root/copyg-v4-kod-once-2026-11-24-2249.tgz`. `/api/saglik` tamam;
  `/`, `/giris`, `/kayit` 200; traceback 0; canlı kod depoyla aynı.
