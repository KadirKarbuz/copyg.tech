# VPS raporu — 2026-11-22

Yapan: VPS'teki Claude Code (kartlar sırayla: V6, V1, V2, V3, V5, V4).

| Kart | Sonuç | Ne yapıldı (kısa) | Doğrulama çıktısı |
|---|---|---|---|
| V6 | Tamam | Yalnız ölçüm; Minecraft'a dokunulmadı | `minecraft`, `copyg-v4`, `caddy`: active |
| V1 | Tamam | Servis durdu (~10 sn), yedek alındı, deneme dükkânları/işler/anahtarlar/sayaç/günlük silindi, `eski_anahtar_gecerli=false`, `gizli_anahtar` boş, `ana_sayfa_varsayilan_dukkan=false` | `/api/saglik` tamam; `/` tanıtım (2 eşleşme); `/api/sayfa` 404; yanlış anahtarla `/api/isler` 401; `/yonetim` 200 |
| V2 | Tamam | `/root` altındaki 3 eski yedek ve sürüm 3 veri dosyaları silindi | `ls`/`find` müşteri verisi göstermiyor; `/api/saglik` tamam |
| V3 | Tamam | `/usr/local/sbin/copyg-yedek` + `copyg-yedek.service/.timer` kuruldu, bir kez çalıştırıldı | `integrity_check` ok; dükkân 1, yönetici 1 (canlıyla aynı); sonraki çalışma 2026-11-23 01:30 UTC |
| V5 | Tamam | Sağlık ucu ve sertifika denetlendi | GET `{"durum": "tamam"}`; HEAD 501; sertifika bitişi 2027-02-13 20:23 GMT |
| V4 | Tamam (yeniden başlatma yok) | TZ zaten vardı; 2 GB takas açıldı; Traefik `restart=no` | `TZ=Asia/Famagusta`; `/swapfile 2G`; restart policy `unless-stopped` → `no` |

## Silinenler (V1, V2)

V1 — veritabanı (yedek: `/var/backups/copyg/copyg-V1-once-20261122-2247.db`,
`ayarlar-V1-once-20261122-2247.json`):
- dükkân id 2 "Hako" (askıda)
- dükkân id 3 "Dynosis" (askıda)
- `isler`: 1 satır; `program_anahtar`: 1 satır; dükkân oturumları; `sayac`, `gunluk` tabloları
- Kalan: dükkân id 1 "copyg" (varsayılan satır), yönetici 1
- İş dosyası klasörleri: `veri/dosyalar/824c9e2dd1664cfda060c56fb9a44099`, `veri/dosyalar/d2`; `veri/gecici` içi

V2:
- `/root/copyg-gecis-once-2026-11-17-1538.tgz` (746 B)
- `/root/copyg-once-b-2026-11-17-1504.tgz` (19 698 B)
- `/root/copyg-yedek-v3-veri-2026-11-17-1524.tgz` (746 B)
- `/opt/copyg/sunucu/veri/isler.json`, `sayac.json` (dosyalar/ ve gecici/ zaten boştu)
- `/root/copyg-once-*.tgz` ve `/root/copyg-v4-kod-once-*.tgz` yoktu; `/root/copyg-v4/sunucu/veri` yoktu.

## Bellek (V6)

Önce (takas yokken):

    Mem: total 3915  used 3295  free 172  buff/cache 678  available 619
    Swap: 0
    copyg-v4 MemoryCurrent=107450368 (~102 MB)  MemoryMax=419430400 (400 MB)

Sonra (V4'ten sonra): available 727 MB, Swap 2047 MB (0 kullanılıyor).
Bellek sıkışık; Minecraft çoğunu kullanıyor. Takas alanı bunun için açıldı.

## Yeniden başlatma için hazırlık notu (V4)

Yapılmadı. Kullanıcının seçeceği saatte (Minecraft oyuncuları ~1 dk düşer):

    systemctl reboot
    # açıldıktan sonra:
    systemctl is-active caddy copyg-v4 copyg-yedek.timer minecraft   # hepsi active
    docker ps --format '{{.Names}}'                                    # traefik yok
    swapon --show                                                     # /swapfile
    curl -s https://copyg.tech/api/saglik                             # tamam

Hatırlatma: 3 Aralık 2026'dan sonra `systemctl disable copyg`; eski
`/opt/copyg/sunucu` kodu arşivlenip kaldırılabilir.

## Takıldığım yerler

- Yok. Notlar:
  - `/opt/copyg/v4/sunucu/veri/` içinde 16 Kasım aktarımından kalan
    `isler.json.aktarildi` (2 B) ve `sayac.json.aktarildi` (33 B) duruyor;
    kartlarda yoktu, dokunmadım (içerik boş/sayaç).
  - Varsayılan dükkân satırı (id 1) kartın dediği gibi kaldı; ayarla kapalı.
  - Yönetici girişini denemedim: **kullanıcı yönetici girişinin çalıştığını doğrulamalı.**
  - Kullanıcının işleri: Hostinger otomatik yedeğini açmak; UptimeRobot
    izlemesi — tür **Keyword** (HTTP değil, HEAD 501 döner),
    `https://copyg.tech/api/saglik`, kelime `tamam`, 5 dakika.
