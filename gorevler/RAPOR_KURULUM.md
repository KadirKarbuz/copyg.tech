# Kurulum raporu — 2026-11-23

Yapan: VPS'teki Claude Code. Kurulan: `main` → `00904c1` (Merge pull request #5).
Kapsam: Faz 1, Faz 2 ve D1–D13 sunucu değişiklikleri.

## 1. Test
`COPYG_NODE=/root/copyg-v4/araclar/node.sh python3 -m unittest sunucu.test_sunucu sunucu.test_dukkan`
→ **141 test, OK** (atlanan yok).

## 2. Yedek
- Veritabanı: `/var/backups/copyg/copyg-20261123-1902.db` (+ `ayarlar-20261123-1902.json`)
- Kod: `/root/copyg-v4-kod-once-2026-11-23-1902.tgz` (izin 600; `veri/`, `ayarlar.json`, `program/` içermiyor — doğrulandı)

## 3. Kurulum
`sunucu.py`, `qrkod.py`, `__init__.py` install ile; `site/` rsync ile. `systemctl restart copyg-v4`.
`systemctl is-active copyg-v4 caddy minecraft` → `active active active`.
Canlıdaki kod ve `site/` depodaki `00904c1` ile birebir aynı (`diff`/`cmp`).

## 4. Denetimler
| Denetim | Beklenen | Çıktı |
|---|---|---|
| `/api/saglik` | tamam | `{"durum": "tamam"}` |
| `GET /` | 200 | 200 |
| `POST /api/yukle` | 404 | 404 |
| `/giris` içinde `id="kod-alan"` | 1 | 1 |
| `/fiyat.js` içinde `RENKLI_ALAN_BINDE` | ≥1 | 4 |
| `/` içinde `class="adimlar"` | 0 olabilir | 0 |
| `yonetici` sütunları | `totp_gizli`, `totp_son_adim` var | `id, eposta, sifre_ozet, totp_gizli, totp_son_adim` |
| Son 10 dk günlükte traceback | 0 | 0 |

## Takıldığım yerler
Yok. Geri dönüş gerekmedi. Kullanıcı yönetici girişini (iki adımlı doğrulama dahil) tarayıcıda denemeli.
