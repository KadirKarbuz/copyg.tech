# -*- coding: utf-8 -*-
"""Ekleme ve sayma mantığının kodla testi (sürükleme gerekmez).

Pencere açmaz; sadece sayı ve sonuç yazar. Dosya içerikleri
okunmaz/gösterilmez. Kullanım:
    python test_ekleme.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sayac
import sayac_gui as sg

# Örnek klasör: bu betiğin iki üst klasöründeki "ornekler" (proje taşınsa da çalışır)
ORNEK_KLASOR = Path(__file__).resolve().parent.parent / "ornekler"


def main():
    # 1) Klasör tarama: alt klasörler dahil, (yol, görünen ad) listesi
    ikililer = sg.yollar_topla([ORNEK_KLASOR])
    print(f"1) Klasör tarandı: {len(ikililer)} dosya bulundu")
    for yol, gosterim in ikililer:
        print(f"     {gosterim}")

    # 2) Aynı dosya iki kez: ikinci kez eklenmemeli
    ekli = set()
    sayac_eklenen = 0
    for yol, _gosterim in ikililer + ikililer:  # listeyi iki kez veriyoruz
        anahtar = sg.yol_anahtari(yol)
        if anahtar not in ekli:
            ekli.add(anahtar)
            sayac_eklenen += 1
    dogru_mu = "DOĞRU" if sayac_eklenen == len(ikililer) else "YANLIŞ"
    print(f"2) Liste iki kez verildi, eklenen: {sayac_eklenen} "
          f"(beklenen: {len(ikililer)}) -> {dogru_mu}")

    # 3) Desteklenmeyen tür: 'desteklenmiyor' notu olmalı
    gecici = Path(os.environ.get("TEMP", ".")) / "sayac_test.xyz"
    gecici.write_text("test", encoding="utf-8")
    satir = sg.yeni_satir(gecici)
    dogru_mu = "DOĞRU" if satir["not"] == "desteklenmiyor" else "YANLIŞ"
    print(f"3) Desteklenmeyen tür notu: '{satir['not']}' -> {dogru_mu}")
    print(f"     Tabloda görünüşü: {sg.satir_degerleri(satir)}")
    gecici.unlink()

    # 4) Sayma: arka planda çalışan kodun birebir aynısı
    fiyatlar = sayac.fiyatlar_yukle()
    try:
        import pypdfium2  # noqa: F401
        renk_kontrolu = True
    except ImportError:
        renk_kontrolu = False
    word = sayac.WordSayici()  # Word yok: açılmaz, sorun değil
    soffice_yolu = sayac.libreoffice_bul()
    print("4) Sayma sonuçları:")
    for yol, gosterim in ikililer:
        satir = sg.yeni_satir(yol, gosterim)
        try:
            sayfa, renkli, yontem, tahmini_mi, uyari = sayac.sayfa_say(
                yol, word, soffice_yolu, renk_kontrolu)
            satir["sayfa"] = sayfa
            satir["renkli"] = renkli
            satir["yontem"] = yontem
            satir["uyari"] = uyari or ""
            if tahmini_mi:
                satir["not"] = "TAHMİNİ"
            kagit, _kaynak = sayac.kagit_onerisi(yol, satir["tur"])
            satir["kagit"] = kagit or "A4"
            satir["kagit_tahmini"] = kagit is None
            satir["renk_modu"] = "Renkli" if renkli else "Siyah-Beyaz"
        except sayac.DosyaHatasi as e:
            satir["not"] = f"HATA: {e}"
        sayac.hesapla(satir, fiyatlar)
        print(f"     {gosterim}: sayfa={satir['sayfa']} "
              f"renkli={satir['renkli']} kağıt={satir['kagit']} "
              f"fiyat={sayac.para(satir['fiyat'])} TL "
              f"not='{satir['not']}'")

    print("\nTEST BİTTİ")


if __name__ == "__main__":
    main()
