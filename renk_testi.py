# -*- coding: utf-8 -*-
"""Renk kontrolü teşhis aracı.

Verilen PDF'lerin her sayfası için bir sayı yazar:
  0        = tamamen siyah-beyaz
  1-19     = eser miktarda renk (yok sayılır)
  20+      = renkli sayılır
Yalnız sayılar yazılır, dosya içeriği gösterilmez.

Kullanım: python renk_testi.py dosya1.pdf dosya2.pdf ...
"""
import sys
from pathlib import Path

from PIL import ImageChops
import pypdfium2 as pdfium

for arg in sys.argv[1:]:
    yol = Path(arg)
    pdf = pdfium.PdfDocument(str(yol))
    degerler = []
    for i in range(len(pdf)):
        # Sayfanın küçük bir resmini çıkar (sayac.py ile aynı yöntem)
        resim = pdf[i].render(scale=0.5).to_pil().convert("RGB")
        gri = resim.convert("L").convert("RGB")
        fark = ImageChops.difference(resim, gri)
        # En büyük kanal farkı = o sayfanın "renklilik" ölçüsü
        degerler.append(max(kanal[1] for kanal in fark.getextrema()))
    pdf.close()
    print(f"{yol.name}: {' '.join(str(d) for d in degerler)}")
