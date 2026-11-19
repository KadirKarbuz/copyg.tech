# Bu klasörde çalışan yapay zeka için

1. **Başlamadan önce `PROJE_HARITASI.md` dosyasını oku.** Projenin özeti, şu
   anki durumu, bilinen sorunları ve kuralları oradadır. Hedef, makineler,
   teknik kararlar ve sürümler `PLAN.md` içindedir.

2. **Bu klasörde bir dosyayı değiştirdiysen, oturumu bitirmeden
   `PROJE_HARITASI.md` dosyasını güncelle:**
   - "Değişiklik günlüğü"nün en üstüne bir satır ekle:
     `tarih — kim — ne değişti (hangi dosyalar)`
   - "Şu anki durum" bölümünü güncelle.
   - Etkilenen bölümleri düzelt ("Dosyalar", "Nasıl çalışır", "Bilinen sorunlar").
   - Biten sürüm maddesini `PLAN.md` içinde işaretle.

3. **Bitirmeden testleri çalıştır:**
   `python -m unittest test_hesap test_yazdir`
   Kalan test varsa düzelt ya da "Şu anki durum"a yaz.

4. **Programı açılmaz ya da yarım halde bırakacaksan** bunu "Şu anki durum"a
   açıkça yaz.

5. **Depo:** işe başlamadan `git pull`, bitince commit + `git push`. Canlı
   sunucuya kurulum depodaki koddan yapılır. Gizli değerler depoya girmez.
   Sunucu testleri: `python -m unittest sunucu.test_sunucu sunucu.test_dukkan`.

Kuralların tamamı `PROJE_HARITASI.md` dosyasının başındadır.
