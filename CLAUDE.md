# Bu klasörde çalışan yapay zeka için

1. **Başlamadan önce `PROJE_HARITASI.md` dosyasını oku.** Projenin özeti, şu
   anki durumu, bilinen sorunları ve kuralları oradadır. Hedef, makineler,
   teknik kararlar ve sürümler `PLAN.md` içindedir.

2. **Sürüm 1.0'a kadar düzeltme planı geçerlidir** (`gorevler/BENIOKU.md`).
   Yalnız plandaki işler yapılır; yeni özellik eklenmez. Sana bir görev
   listesi verildiyse (`gorevler/DEEPSEEK.md`, `gorevler/VPS.md`) yalnız
   onu, kartlardaki sırayla yap.

3. **Bu klasörde bir dosyayı değiştirdiysen, oturumu bitirmeden
   `PROJE_HARITASI.md` dosyasını güncelle:**
   - "Değişiklik günlüğü"nün en üstüne bir satır ekle:
     `tarih — kim — ne değişti (hangi dosyalar)`
   - "Şu anki durum" bölümünü güncelle.
   - Etkilenen bölümleri düzelt ("Dosyalar", "Nasıl çalışır", "Bilinen sorunlar").
   - Biten sürüm maddesini `PLAN.md` içinde işaretle.

4. **Önce test, sonra düzeltme; bitirmeden bütün testleri çalıştır:**
   `python -m unittest test_hesap test_yazdir test_baglanti test_ayarlar test_dukkan sunucu.test_sunucu sunucu.test_dukkan`
   (JS testleri için `COPYG_NODE` ile Node yolu verilir.) Mevcut testi silme,
   zayıflatma, atlama. Kalan test varsa düzelt ya da "Şu anki durum"a yaz.
   Para ve baskı hesaplayan kod testsiz değişmez.

5. **Programı açılmaz ya da yarım halde bırakacaksan** bunu "Şu anki durum"a
   açıkça yaz.

6. **Depo ve dallar:** `main`'e yalnız proje sahibi birleştirir. Her ajan
   kendi dalında çalışır (Claude `claude/...`, DeepSeek
   `deepseek/duzeltmeler`, VPS ajanı `vps/bakim`); PR'ı Claude açar ve
   DeepSeek'in işini inceler. VPS'te `/root/copyg-repo` canlı kurulumun
   kaynağıdır, hep `main`'de kalır; ajanlar ayrı çalışma ağacı kullanır.
   Canlı sunucuya kurulum depodaki `main`'den yapılır. Gizli değerler depoya
   girmez.

Kuralların tamamı `PROJE_HARITASI.md` dosyasının başındadır.
