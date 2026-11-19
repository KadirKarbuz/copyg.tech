# copyg.tech — 2026-11-16b düzeltme sürümünü VPS'e yükleme

Yalnızca **`sunucu.py`** değişiyor. `ayarlar.json`, site dosyaları ve gizli
anahtar olduğu gibi kalır.

Bu sürüm neyi düzeltiyor:

1. **`X-Dosya-Adi` başlığı Türkçe harflerde çökertiyordu:** Adında İ, ı, ş,
   ğ geçen işler indirilirken sunucu hata verip Caddy 502 dönüyordu. Başlık
   artık `quote()` ile yüzde kodlanıyor; program indirdikten sonra çözüyor.
2. **Latin dışı alfabelerdeki dosya adları bozuluyordu:** "Документ для
   печати.pdf" gibi adlar "_ _ _.pdf" oluyordu. Artık bütün yazı
   sistemlerinin harfleri ve rakamları korunuyor (Çin, Arap, Fars, Kiril,
   Yunan…). Yol ayırıcıları (`/ \`), kontrol karakterleri ve dosya adına
   zararlı işaretler `_` olmaya devam ediyor; `../` kaçışı engelli.

## 1. Dosyaları gönder (kendi bilgisayarınızda)

    scp -r surum-2026-11-16b root@187.126.31.128:/tmp/copyg-yeni-b

## 2. VPS'te yükle

    sudo systemctl stop copyg
    cd /opt/copyg/sunucu

    # Yedek (geri dönmek için)
    sudo tar czf /root/copyg-once-b-$(date +%F-%H%M).tgz .

    # Yeni dosya; ayarlar.json'a DOKUNULMAZ
    sudo install -o copyg -g copyg -m 644 /tmp/copyg-yeni-b/sunucu.py .

    sudo systemctl start copyg
    sleep 2
    systemctl status copyg --no-pager

Sağlık kontrolü:

    curl -s https://copyg.tech/api/saglik       # {"durum": "tamam"}

Dosyanın canlıdaki özeti şu olmalı:

    99c5297e…  (sha256.txt içindeki tam değer)

## 3. Doğrulama (VPS'te)

    journalctl -u copyg -n 30

Telefondan adında Türkçe ya da Kiril harf geçen bir PDF yükleyin
(ör. "Отчёт за март.pdf"), dükkan programıyla indirin. Beklenen: 502 yok,
program dosyayı doğru adla kaydediyor, iş sunucudan siliniyor.

## Geri dönüş

    sudo systemctl stop copyg
    cd /opt/copyg/sunucu
    sudo tar xzf /root/copyg-once-b-YYYY-MM-DD-HHMM.tgz
    sudo systemctl start copyg

Yedek klasörün tamamını alır (`ayarlar.json` dahil). Bu sürüm ayarları
değiştirmediği için geri dönüşte anahtar aynı kalır.
