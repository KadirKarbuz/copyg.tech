# Düzeltme planı — sürüm 1.0'a kadar

Kabul: 2026-11-19 (proje sahibi). Bu klasör, 19 Kasım incelemesinde bulunan
sorunları kapatan planın görev kartlarını ve ajan raporlarını tutar.
Planın okunaklı hâli ve durum takibi kullanıcının Claude dokümanındadır
("copyg — Düzeltme Planı"); bu dosya onun depodaki özetidir.

## Kurallar (özet; tamamı `PROJE_HARITASI.md` → Kurallar)

1. **Özellik dondurma:** 1.0'a kadar yalnız bu plandaki işler.
2. **Ajanlar:** DeepSeek ve VPS ajanı kendi listelerini (`DEEPSEEK.md`,
   `VPS.md`) sırayla bitirir, sonunda tek rapor verir. Claude her adımda
   kullanıcının izniyle ilerler.
3. **Önce test, sonra düzeltme;** para ve baskı kodu testsiz değişmez.
4. **Her teslimde bütün testler geçer.**
5. **Dallar:** Claude `claude/...`, DeepSeek `deepseek/duzeltmeler`, VPS
   ajanı `vps/bakim`. PR'ı Claude açar; DeepSeek'in işini Claude inceler;
   `main`'e birleştirmeyi kullanıcı yapar. Sunucu kodu birleşince VPS'e
   depodan kurulur.
6. **Bir görev, bir konu;** aynı dosyaya dokunan görevler sırayla.
7. **Kayıt:** her görev `PROJE_HARITASI.md` günlüğüne bir satır.
8. **Büyük yeniden yazım yok.**

## Kararlar (19 Kasım)

| # | Karar |
|---|---|
| S1 | Birden çok bilgisayar: 1.0'da siteden gelen işi tek bilgisayar alır (seçenek A); ortak sıra 1.1'de |
| S2 | Sayfanın %0,5'inden azı renkliyse siyah-beyaz sayılır; renk eşiği ayarı kalkar |
| S3 | Varsayılan dükkân ve eski anahtar kapanır; ana sayfa tanıtım; deneme hesapları silinir (yönetici kalır) |
| S4 | Yedek: Hostinger otomatik yedeği (kullanıcı açar) + sunucuda 7 günlük gece yedeği |
| S5 | Sunucu taşınmaz; **Minecraft olduğu gibi kalır, dokunulmaz**; copyg kalan bellekle çalışır |
| S6 | DeepSeek VPS'te Claude Code ile çalışır |

Kapanan sorular: karışık renkte yalnız renkli sayfalar renkli fiyattan;
çift yüzde her yüz kendi fiyatı; depo özel; dükkânda Office var.
Ertelenen: IP başına saatlik sınır, tepsi seçimi.

## Görevler

| Faz | Kod | İş | Kim |
|---|---|---|---|
| 0 | C0 | Kurallar ve görev kartları (bu klasör) | Claude |
| 0 | D0 | Test ortamı (gerek kalmadı; `gereksinimler-test.txt` D13'te eklendi) | — |
| 1 | C2 | Her baskıda kopya sayısı açıkça (`1x` dahil) | Claude |
| 1 | C4 | Pencere tek hatada donmasın | Claude |
| 1 | C1 | QR dükkânın kendi adresine (`/d/<kod>`) | Claude |
| 1 | C5 | Basılmamış site işini silme güvenliği, "silinenler" 7 gün | Claude |
| 1 | C3 | Siteden gelen işi tek bilgisayar alır | Claude |
| 1 | V1 | Eski anahtar ve varsayılan dükkân kapanır, deneme hesapları silinir | VPS ajanı |
| 2 | C6 | Küçük renk kuralı, program = site | Claude |
| 2 | C7 | "Gönder" taramayı beklemesin | Claude |
| 2 | C8 | Yönetici için dükkân şifresi sıfırlama komutu | Claude |
| 2 | C9 | Yönetici girişine iki adımlı doğrulama | Claude |
| 2 | D1–D4 | ZIP sayımı ve eski yükleme yolu; seçili toplam; kayıt budama; not kaybı | Claude (22 Kasım kararı) |
| 3 | D5–D13 | Küçük düzeltmeler ve belgeler | Claude (22 Kasım kararı) |
| 4 | V2–V6 | Eski yedekler, gece yedeği, bakım, izleme, bellek ölçümü | VPS ajanı |
| 5 | P1–P5 | SumatraPDF, Windows testleri ve EXE, paket 0.9, uçtan uca prova, dükkân denemesi | Claude, VPS ajanı, kullanıcı |

**Ajanlar:** VPS ajanı DeepSeek'tir; `VPS.md` sunucuda (VPS'teki Claude
Code ile) yürütülür. **22 Kasım kararı:** kod listesi (`DEEPSEEK.md`,
D1–D13) DeepSeek'e verilmedi, kullanıcının isteğiyle Claude yaptı; kartlar
kayıt için yerinde duruyor, DeepSeek bu listeyi çalıştırmaz.

**1.0 kapısı:** bütün görevler bitti; 10 satırlık baskı tablosu iki
Konica'da doğru; dükkân bir tam gün kayıp ya da yanlış baskı olmadan çalıştı.

## Dosyalar

- `DEEPSEEK.md`, `D0.md`–`D13.md` — DeepSeek'in listesi ve kartları
- `VPS.md`, `V1.md`–`V6.md` — VPS ajanının listesi ve kartları
- `RAPOR_DEEPSEEK.md`, `RAPOR_VPS.md` — ajanların raporları (onlar yazar)
