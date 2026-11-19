# VPS ajanı — görev listesi ve kurallar

Bu dosya copyg.tech sunucusundaki ajanın (DeepSeek) iş listesidir.
`gorevler/DEEPSEEK.md` listesiyle **aynı anda çalıştırılmaz**; bu liste
bitip raporu verilmeden öbürüne başlanmaz. Kullanıcı sana
"`gorevler/VPS.md` dosyasını oku ve oradaki kartları sırayla yap" dediğinde
başla. Kartları aşağıdaki **sırayla** yap, sonunda **tek bir rapor** yaz.

Önce `VPS_KURULUM.md`'yi oku (sunucuda ne nerede).

## Sıra

| Sıra | Kart | Konu |
|---|---|---|
| 1 | `V6.md` | Minecraft'ı durdur (bellek boşalsın) |
| 2 | `V1.md` | Eski anahtar ve varsayılan dükkân kapanır; deneme hesapları silinir |
| 3 | `V2.md` | Müşteri dosyası içeren eski yedekler silinir |
| 4 | `V3.md` | Her gece veritabanı yedeği |
| 5 | `V5.md` | Dışarıdan sağlık kontrolü için doğrulama |
| 6 | `V4.md` | Saat dilimi, takas alanı, Traefik, yeniden başlatma (**en son**) |

## Kesin kurallar

- **Gizli değer yazma:** `ayarlar.json` içindeki anahtarı, şifre özetlerini,
  e-posta adreslerini rapora, ekrana ya da commit'e yazma. Dükkânları
  rapora yalnız `id` ve `ad` ile yaz.
- **Silmeden önce yedek:** V1'de veritabanı yedeği alınmadan hiçbir satır
  silinmez. Silinen her dosya ve kayıt rapora yazılır.
- **Kod değiştirme:** `/opt/copyg/v4/sunucu/*.py` ve `site/` dosyalarını elle
  düzenleme. Kod yalnız depodan, `VPS_KURULUM.md` → "Depodan canlıya kurulum"
  adımlarıyla kurulur (bu listede kod kurulumu yok).
- **Depo:** `/root/copyg-repo` `main` dalında kalır. Belge değişikliği için
  ayrı çalışma ağacı kullan:

      git -C /root/copyg-repo fetch origin
      git -C /root/copyg-repo worktree add -b vps/bakim /root/copyg-vps origin/main

  Yalnız `VPS_KURULUM.md` ("Kayıt" bölümüne tarihli satırlar),
  `PROJE_HARITASI.md` (günlüğe bir satır) ve `gorevler/RAPOR_VPS.md`
  değişir. Commit + `git push -u origin vps/bakim`.
- **DeepSeek ile çakışma:** DeepSeek de bu sunucuda çalışıyor olabilir.
  Yeniden başlatma (V4) yalnız başka Claude Code oturumu çalışmıyorsa yapılır
  (`pgrep -fa claude` çıktısında senden başka süreç yoksa). Varsa
  yeniden başlatmayı yapma, raporda "ertelendi" yaz.
- **Takılırsan** kendi kararını verme: o kartı yarım bırakma (yaptığını geri
  al ya da tutarlı bir noktada bırak), rapora yaz, sıradakine geç.

## Kullanıcının yapacakları (ajan yapamaz)

- **Hostinger otomatik yedeği:** Hostinger paneli → VPS → Yedekler
  (Backups) → otomatik yedeği aç.
- **Dışarıdan izleme (V5):** UptimeRobot gibi ücretsiz bir serviste hesap aç,
  "Keyword" türünde izleme ekle: adres `https://copyg.tech/api/saglik`,
  anahtar kelime `tamam`, aralık 5 dakika, bildirim telefonuna. ("HTTP"
  türünü seçme: sunucu HEAD isteğine 501 döner.)

## Rapor

Bütün kartlar bitince `gorevler/RAPOR_VPS.md` (çalışma ağacında) oluştur,
commit + push et. Biçim:

    # VPS raporu — <tarih>
    | Kart | Sonuç | Ne yapıldı (kısa) | Doğrulama çıktısı |
    |---|---|---|---|
    ## Silinenler (V1, V2): her biri ayrı satır
    ## Bellek: V6 öncesi ve sonrası `free -m`
    ## Yeniden başlatma sonrası kontrol komutları (V4)
    ## Takıldığım yerler

V4'te yeniden başlatma en son adımdır; raporu ondan **önce** push et.
