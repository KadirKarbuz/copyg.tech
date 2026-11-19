# VPS KURULUMU — copyg.tech

Bu dosya, VPS'te yapılanların kaydıdır. Kaynak: VPS'teki Claude oturumunun
2026-11-15/16 tarihli kurulum raporu. Bu bilgisayardan VPS görülemez; aşağıdaki
her şey o rapora dayanır.

Son güncelleme: 2026-11-16

## Durum

- **https://copyg.tech çalışıyor.** Kurulum raporundaki doğrulama listesinin
  tamamı geçti.
- **Çalışan kod 2026-11-16 sürümü** (`VPS_GUNCELLEME_2026-11-16.txt` ile
  yüklendi). Değişmeyen dosyalar (`uygulama.js`, `stil.css`, `__init__.py`)
  ilk kurulumdaki haliyle duruyor.
- **Dükkan programı henüz bağlanmadı.** Anahtar programın `ayarlar.json`
  dosyasına yazılınca bekleyen işler çekilip sunucudan silinecek.
- **2026-11-16b düzeltme paketi hazır, VPS'e henüz gönderilmedi.** Yalnızca
  `sunucu.py` değişiyor (dosya adı başlığı ve Latin dışı adlar). Ayrıntı
  aşağıda.
- **Gizli anahtar bu dosyaya bilerek yazılmadı.** VPS'te
  `/opt/copyg/sunucu/ayarlar.json` içindedir. Dükkan programının
  `ayarlar.json` dosyasına adres (`https://copyg.tech`) ile birlikte yazılacak.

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

## 2026-11-16b düzeltme sürümü (hazır, gönderilmedi)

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
