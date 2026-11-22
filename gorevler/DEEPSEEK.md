# DeepSeek — görev listesi ve kurallar

> **22 Kasım 2026: bu liste kapandı.** Kullanıcının kararıyla D1–D13'ü
> Claude yaptı (D0 gereksiz kaldı). DeepSeek bu listeyi **çalıştırmaz**.
> Kartlar kayıt için duruyor; yapılanlar `PROJE_HARITASI.md` günlüğünde.

Bu dosya DeepSeek'in iş listesidir. Liste **kullanıcının kendi Windows
bilgisayarında** (Claude Code ile, depo GitHub'dan klonlanmış) yürütülür;
sunucuya (VPS) dokunulmaz.
Kullanıcı sana "`gorevler/DEEPSEEK.md` dosyasını oku ve oradaki kartları
sırayla yap" dediğinde başla. Kartları **D0'dan D13'e sırayla** yap, araya
başka iş katma, sonunda **tek bir rapor** yaz.

Planın tamamı ve gerekçeleri: `gorevler/BENIOKU.md`. Proje özeti:
`PROJE_HARITASI.md` (önce onu oku).

## Sıra

| Sıra | Kart | Konu |
|---|---|---|
| 1 | `D0.md` | Bilgisayarda hazırlık: depo, dal, test paketleri (önce bu) |
| 2 | `D1.md` | ZIP içindekiler ayrı sayılsın; eski yükleme yolu kapansın |
| 3 | `D2.md` | Seçili işlerin toplamı; basılamaz satır toplama girmesin |
| 4 | `D3.md` | Eski yerel iş kayıtlarının budanması |
| 5 | `D4.md` | Site fiyatı notu HATA/TAHMİNİ notunu silmesin |
| 6 | `D5.md` | LibreOffice geçici klasörü silinsin |
| 7 | `D6.md` | Yazdırma sürerken kapatma sorusu |
| 8 | `D7.md` | Panelde A3 çarpanı |
| 9 | `D8.md` | "Fotoğraf baskısı" anahtarını arayüzden gizle |
| 10 | `D9.md` | Müşteri sayfasına resimli adımlar |
| 11 | `D10.md` | Elle eklenen dosyaya yerel sıra numarası |
| 12 | `D11.md` | Program hata günlüğü |
| 13 | `D12.md` | `KULLANIM.txt` ve `KURULUM_NOTU.txt` |
| 14 | `D13.md` | Belge tutarlılığı |

## Çalışma yeri (çok önemli)

- Kullanıcının bilgisayarındaki depo klasöründe, `deepseek/duzeltmeler`
  dalında çalışırsın (D0 kurar). `main` dalına commit atma, push etme.
- Sunucuya (VPS), canlı siteye ve kullanıcının öteki klasörlerine
  **dokunma.** SSH bağlantısı kurma. Canlıya kurulum senin işin değil.
- Depo klasöründeki `ayarlar.json`, `program_verisi/` ve `sunucu/veri/`
  gerçek dükkân verisi içerebilir: açma, değiştirme, silme, commit etme.

## Her kart için

1. Kartı baştan sona oku. "Dokunulacak dosyalar" dışındaki dosyaya dokunma
   (tek istisna: `PROJE_HARITASI.md` günlüğüne bir satır).
2. **Önce test:** kartın istediği testi yaz, çalıştır, **kırmızı** olduğunu
   gör (hatayı gerçekten yakaladığını böyle anlarsın).
3. Düzeltmeyi yap; test **yeşil** olsun.
4. **Bütün testleri** çalıştır (komut aşağıda). Hepsi geçmeden commit atma.
5. `PROJE_HARITASI.md` → "Değişiklik günlüğü"nün **en üstüne** bir satır:
   `2026-MM-GG — DeepSeek — D<n>: ne değişti (hangi dosyalar)`.
6. `git diff --stat` yalnız kartta yazan dosyaları + `PROJE_HARITASI.md`
   göstermeli. Fazlası varsa geri al.
7. Commit mesajı: `D<n>: <kartın başlığı>`. Sonra `git push`.

Test komutu (her kartta, depo klasöründe):

    python -m unittest test_hesap test_yazdir test_baglanti test_ayarlar test_dukkan sunucu.test_sunucu sunucu.test_dukkan

Node.js kuruluysa JS testleri onu kendiliğinden bulur; değilse atlanır
(raporda belirt).

## Kesin kurallar

- **Mevcut hiçbir testi silme, zayıflatma, atlama (skip).** Bir mevcut testin
  beklenen değerini değiştirmen gerekiyorsa ve kart bunu açıkça istemiyorsa:
  dur, değişikliği geri al, rapora yaz, sıradaki karta geç.
- **Para ve baskı hesabına dokunma:** `sayac.hesapla`, `sayac.baski_satirlari`,
  `yazdir.sumatra_ayarlari`, `yazdir.pdf_yazdir`, `sunucu.fiyat_hesapla`,
  `sunucu/site/fiyat.js`. Hiçbir kart bunları istemez.
- **Yeni paket ekleme yok** (D0'daki test paketleri hariç).
- **Gizli değer yok:** `ayarlar.json`, anahtar, şifre içeriğini ekrana,
  rapora, commit'e yazma.
- **Kod düzeni:** mevcut tarzı koru (Türkçe adlar, Türkçe docstring,
  `pathlib`, küçük fonksiyonlar). Yeniden yazım, ad değiştirme, biçim
  düzeltme yapma; yalnız kartın istediği.
- Program Windows'ta Python 3.13, sunucu Linux'ta Python 3.12 ile çalışır;
  yazdığın kod ikisinde de çalışmalı (Windows yolları, `\r\n` vb.).
- **Satır sonlarını koru.** `sayac.py`, `sayac_gui.py`, `PLAN.md`,
  `fiyatlar.json` ve `sayac_gui.spec` Windows satır sonu (CRLF) kullanır;
  öteki dosyalar LF. Dosyayı yeniden yazarken biçimi değiştirme. Kontrol:
  `git diff --stat` yalnız değiştirdiğin satır sayısını göstermeli; bütün
  dosya değişmiş görünüyorsa satır sonunu bozmuşsundur, geri al.
- **Takılırsan kendi kararını verme.** Kartı geri al (`git checkout -- .`
  ve gerekiyorsa `git reset --hard HEAD`), sorunu rapora yaz, sıradaki karta
  geç.

## Rapor

Bütün kartlar bitince `gorevler/RAPOR_DEEPSEEK.md` dosyasını oluştur,
commit at (`Rapor: DeepSeek D0-D13`), push et. Biçim:

    # DeepSeek raporu — <tarih>
    Dal: deepseek/duzeltmeler   Son commit: <kısa özet>
    Test sonucu (son çalıştırma): <N> test, hepsi geçti / <hata özeti>

    | Kart | Sonuç | Eklenen test(ler) | Not |
    |---|---|---|---|
    | D0 | Bitti / Geri alındı | ... | ... |
    ...

    ## Takıldığım yerler
    - D<n>: <ne oldu, neden durdum, ne sormam gerekiyor>

Raporu yazınca dur. Birleştirme (PR) ve inceleme Claude'un, `main`'e
birleştirme kullanıcının işidir.
