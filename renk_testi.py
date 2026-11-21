# -*- coding: utf-8 -*-
"""Renk kontrolü teşhis aracı.

Verilen PDF'lerin her sayfası için iki sayı yazar: "fark/binde"
  fark  = sayfadaki en büyük renk farkı (0-255; 20 ve altı renk sayılmaz)
  binde = renkli piksellerin binde oranı (5 ve altı: sayfa siyah-beyaz)
Sayfa ancak binde değeri 5'i geçerse renkli sayılır (sonda "R" yazar).
Program ve müşteri sayfası aynı kuralı kullanır (sayac.resim_renkli_mi).
Yalnız sayılar yazılır, dosya içeriği gösterilmez.

Kullanım: python renk_testi.py dosya1.pdf dosya2.pdf ...
"""
import sys
from pathlib import Path

from PIL import ImageChops
import pypdfium2 as pdfium

import sayac

for arg in sys.argv[1:]:
    yol = Path(arg)
    pdf = pdfium.PdfDocument(str(yol))
    degerler = []
    for i in range(len(pdf)):
        # Sayfanın küçük bir resmini çıkar (sayac.py ile aynı yöntem)
        resim = sayac.beyaz_zemine_oturt(pdf[i].render(scale=0.5).to_pil())
        gri = resim.convert("L").convert("RGB")
        kirmizi, yesil, mavi = ImageChops.difference(resim, gri).split()
        en_buyuk = ImageChops.lighter(ImageChops.lighter(kirmizi, yesil), mavi)
        sayim = en_buyuk.histogram()
        fark = max(d for d, adet in enumerate(sayim) if adet)
        renkli = sum(sayim[sayac.RENK_ESIGI + 1:])
        binde = renkli * 1000 / (resim.width * resim.height)
        isaret = "R" if sayac.resim_renkli_mi(resim) else ""
        degerler.append(f"{fark}/{binde:.1f}{isaret}")
    pdf.close()
    print(f"{yol.name}: {' '.join(degerler)}")
