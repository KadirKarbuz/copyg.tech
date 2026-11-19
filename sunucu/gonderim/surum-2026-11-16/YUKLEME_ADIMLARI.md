# copyg.tech — 2026-11-16 sürümünü VPS'e yükleme

Bu sürüm neyi düzeltiyor:

1. **Büyük dosya / bellek sorunu (Açık sorun 1):** Yükleme artık belleğe
   alınmıyor; gövde 64 KB'lık tamponla okunup dosyalar doğrudan geçici diske
   yazılıyor. ZIP de parça parça açılıyor. İndirme de parça parça gönderiliyor.
   50 MB'lık yükleme 400 MB bellek tavanının altında kalmalı.
2. **IP sınırı herkesi tek kişi sayıyordu (Açık sorun 2):** Caddy'nin
   eklediği `X-Forwarded-For` başlığının son değeri (yalnızca yerel
   bağlantıdan geldiğinde) gerçek müşteri adresi sayılıyor. Böylece saatlik
   istek sınırı müşteri başına işliyor.
3. **Toplam depolama sınırı yoktu (Açık sorun 3):** `toplam_depolama_limiti_mb`
   eklendi (varsayılan 2048 MB). Sınır aşılırsa yükleme 507 ile reddediliyor;
   ZIP açıldıktan sonra da yeniden denetleniyor.
4. **Sayfadaki gizlilik yazısı:** beş dilde "Dosyanız dükkana ulaşınca
   sunucudan silinir; yalnızca baskı için kullanılır." oldu.

Bu sürümde `ayarlar.json` **gönderilmez ve değiştirilmez**. VPS'teki gizli
anahtar ve diğer değerler olduğu gibi kalır. `toplam_depolama_limiti_mb`
VPS'teki dosyada yoksa kod varsayılanı (2048 MB) kullanır.

## 1. Dosyaları gönder (kendi bilgisayarınızda)

`sürüm-2026-11-16` klasörünün içeriğini VPS'te geçici bir klasöre kopyalayın:

    scp -r surum-2026-11-16 root@187.126.31.128:/tmp/copyg-yeni

## 2. VPS'te yükle

    sudo systemctl stop copyg
    cd /opt/copyg/sunucu

    # Yedek (geri dönmek için)
    sudo tar czf /root/copyg-once-$(date +%F).tgz .

    # Yeni dosyalar; ayarlar.json'a DOKUNULMAZ
    sudo install -o copyg -g copyg -m 644 /tmp/copyg-yeni/sunucu.py .
    sudo install -o copyg -g copyg -m 644 /tmp/copyg-yeni/site/index.html site/
    sudo install -o copyg -g copyg -m 644 /tmp/copyg-yeni/site/diller.js site/

    sudo systemctl start copyg
    sleep 2
    systemctl status copyg --no-pager

Sağlık kontrolü:

    curl -s https://copyg.tech/api/saglik       # {"durum": "tamam"}

## 3. Doğrulama (VPS'te)

    journalctl -u copyg -n 30
    curl -s https://copyg.tech/ | grep -o "dükkana ulaşınca sunucudan silinir"

Sayfayı telefondan açıp 30-50 MB'lık bir PDF yükleyin. Beklenen: yükleme
başarılı, servis öldürülmemiş (`systemctl status copyg` "active"), müşteri
sıra numarasını görür. Bellek tavanı için:

    systemctl show copyg -p MemoryMax

## 4. Saatlik sınırı geri çekmek (isteğe bağlı, önerilir)

Gerçek IP okunduğu için geçici olarak 600 yapılan sınır düşürülebilir.
`/opt/copyg/sunucu/ayarlar.json` içinde:

    "saatlik_ip_limiti": 60

Sonra: `sudo systemctl restart copyg`

## Geri dönüş

    sudo systemctl stop copyg
    cd /opt/copyg/sunucu
    sudo tar xzf /root/copyg-once-YYYY-MM-DD.tgz
    sudo systemctl start copyg

Yedek klasörün tamamını alır (`ayarlar.json` dahil). Bu sürüm ayarları
değiştirmediği için geri dönüşte anahtar aynı kalır.
