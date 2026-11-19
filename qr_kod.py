# -*- coding: utf-8 -*-
"""QR kod üretimi (dış kütüphane kullanmadan).

Dükkana asılacak QR kod için yeterli kadarı yazıldı: bayt (byte) kipi,
M hata düzeltme düzeyi, 1-6 sürüm (106 bayta kadar metin). QR standardının
tamamı değil; sayfa adresi gibi kısa metinler için tasarlandı.

Çıktı: `qr_matrisi(metin)` siyah/beyaz hücre matrisi, `qr_html(metin)`
yazdırılabilir tek dosyalık HTML sayfası.

Not: Bu kodun ürettiği kodu okutma denemesi gerçek telefonla yapılmalı;
otomatik testler yalnızca yapıyı (boyut, bulucu desen, RS sağlaması)
denetler.
"""

# Sürüm -> (toplam kod sözcüğü, hata düzeltme sözcüğü, blok veri uzunlukları)
# Yalnızca M düzeyi. Kaynak: QR standardı (ISO/IEC 18004) tabloları.
SURUMLER_M = {
    1: (26, 10, [16]),
    2: (44, 16, [28]),
    3: (70, 26, [44]),
    4: (100, 18, [32, 32]),
    5: (134, 24, [43, 43]),
    6: (172, 16, [27, 27, 27, 27]),
}

HIZALAMA = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30],
            6: [6, 34]}


# ---------------------------------------------------------------------------
# Galois alanı (GF(256)) ve Reed-Solomon
# ---------------------------------------------------------------------------

def gf_carp(a, b):
    """GF(256)'da çarpma (QR polinomu 0x11D)."""
    sonuc = 0
    for i in range(7, -1, -1):
        sonuc = (sonuc << 1) ^ ((sonuc >> 7) * 0x11D)
        sonuc ^= ((b >> i) & 1) * a
    return sonuc & 0xFF


def rs_bolen(derece):
    """Reed-Solomon üretici polinomunun katsayıları (sabit terim 1)."""
    sonuc = [0] * (derece - 1) + [1]
    kok = 1
    for _ in range(derece):
        for j in range(derece):
            sonuc[j] = gf_carp(sonuc[j], kok)
            if j + 1 < derece:
                sonuc[j] ^= sonuc[j + 1]
        kok = gf_carp(kok, 0x02)
    return sonuc


def rs_kalan(veri, bolen):
    """Verinin üretici polinoma bölümünden kalan (hata düzeltme baytları)."""
    kalan = [0] * len(bolen)
    for bayt in veri:
        carpan = bayt ^ kalan.pop(0)
        kalan.append(0)
        for i, katsayi in enumerate(bolen):
            kalan[i] ^= gf_carp(katsayi, carpan)
    return kalan


# ---------------------------------------------------------------------------
# Bit akışı
# ---------------------------------------------------------------------------

def _veri_kodlari(metin, surum):
    """Metni bayt kipinde veri kod sözcüklerine çevirir."""
    ham = metin.encode("utf-8")
    kapasite = sum(SURUMLER_M[surum][2])
    bitler = []

    def ekle(deger, uzunluk):
        for i in range(uzunluk - 1, -1, -1):
            bitler.append((deger >> i) & 1)

    ekle(0b0100, 4)                 # bayt kipi
    ekle(len(ham), 8)               # 1-9. sürümlerde sayı 8 bittir
    for bayt in ham:
        ekle(bayt, 8)
    for _ in range(min(4, kapasite * 8 - len(bitler))):  # sonlandırıcı
        bitler.append(0)
    while len(bitler) % 8:
        bitler.append(0)
    kodlar = [int("".join(map(str, bitler[i:i + 8])), 2)
              for i in range(0, len(bitler), 8)]
    dolgu = (0xEC, 0x11)
    i = 0
    while len(kodlar) < kapasite:
        kodlar.append(dolgu[i % 2])
        i += 1
    return kodlar


def _bloklar(kodlar, surum):
    """Veriyi bloklara böler, her bloğun RS baytlarını ekler."""
    _, ec_uzunluk, veri_uzunluklari = SURUMLER_M[surum]
    bolen = rs_bolen(ec_uzunluk)
    bloklar = []
    konum = 0
    for uzunluk in veri_uzunluklari:
        veri = kodlar[konum:konum + uzunluk]
        konum += uzunluk
        bloklar.append((veri, rs_kalan(veri, bolen)))
    return bloklar


def _serpistir(kodlar, surum):
    """Blokları QR'ın istediği sırayla (serpiştirerek) birleştirir."""
    bloklar = _bloklar(kodlar, surum)
    _, ec_uzunluk, _ = SURUMLER_M[surum]
    cikti = []
    en_uzun = max(len(v) for v, _ in bloklar)
    for i in range(en_uzun):
        for veri, _ in bloklar:
            if i < len(veri):
                cikti.append(veri[i])
    for i in range(ec_uzunluk):
        for _, ec in bloklar:
            cikti.append(ec[i])
    return cikti


# ---------------------------------------------------------------------------
# Matris
# ---------------------------------------------------------------------------

def _surum_sec(metin):
    uzunluk = len(metin.encode("utf-8"))
    for surum in sorted(SURUMLER_M):
        kapasite = sum(SURUMLER_M[surum][2])
        # 4 bit kip + 8 bit sayı + veri; bayta yuvarlanmış
        gerekli = (4 + 8 + uzunluk * 8 + 7) // 8
        if gerekli <= kapasite:
            return surum
    raise ValueError(
        f"Metin QR kod için çok uzun ({uzunluk} bayt); en çok 106 bayt "
        f"destekleniyor.")


def _bicim_bitleri(maske):
    """M düzeyi + maske için 15 bitlik biçim bilgisi (BCH)."""
    veri = maske  # M düzeyinin bitleri 00'dır
    kalan = veri
    for _ in range(10):
        kalan = (kalan << 1) ^ ((kalan >> 9) * 0x537)
    return ((veri << 10) | kalan) ^ 0x5412


def _bulucu_ciz(matris, islev, x, y):
    boy = len(matris)
    for dy in range(-4, 5):
        for dx in range(-4, 5):
            xx, yy = x + dx, y + dy
            if 0 <= xx < boy and 0 <= yy < boy:
                mesafe = max(abs(dx), abs(dy))
                matris[yy][xx] = mesafe not in (2, 4)
                islev[yy][xx] = True


def qr_matrisi(metin, maske=0):
    """Metni QR matrisine çevirir: True = siyah."""
    surum = _surum_sec(metin)
    boy = 17 + surum * 4
    matris = [[False] * boy for _ in range(boy)]
    islev = [[False] * boy for _ in range(boy)]

    # Bulucu desenler (üç köşe)
    _bulucu_ciz(matris, islev, 3, 3)
    _bulucu_ciz(matris, islev, boy - 4, 3)
    _bulucu_ciz(matris, islev, 3, boy - 4)

    # Zamanlama desenleri
    for i in range(8, boy - 8):
        matris[6][i] = i % 2 == 0
        islev[6][i] = True
        matris[i][6] = i % 2 == 0
        islev[i][6] = True

    # Hizalama desenleri
    merkezler = HIZALAMA[surum]
    for cy in merkezler:
        for cx in merkezler:
            if (cx, cy) in ((6, 6), (6, boy - 7), (boy - 7, 6)):
                continue  # bulucularla çakışanlar çizilmez
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    matris[cy + dy][cx + dx] = max(abs(dx), abs(dy)) != 1
                    islev[cy + dy][cx + dx] = True

    # Biçim bilgisi (maske kimliğiyle) + karanlık modül
    bitler = _bicim_bitleri(maske)

    def bit(i):
        return ((bitler >> i) & 1) != 0

    for i in range(6):
        matris[i][8] = bit(i)
        islev[i][8] = True
    matris[7][8] = bit(6)
    islev[7][8] = True
    matris[8][8] = bit(7)
    islev[8][8] = True
    matris[8][7] = bit(8)
    islev[8][7] = True
    for i in range(9, 15):
        matris[8][14 - i] = bit(i)
        islev[8][14 - i] = True
    for i in range(8):
        matris[8][boy - 1 - i] = bit(i)
        islev[8][boy - 1 - i] = True
    for i in range(8, 15):
        matris[boy - 15 + i][8] = bit(i)
        islev[boy - 15 + i][8] = True
    matris[boy - 8][8] = True
    islev[boy - 8][8] = True

    # Veri bitlerini zikzakla yerleştir
    kodlar = _serpistir(_veri_kodlari(metin, surum), surum)
    toplam_bit = len(kodlar) * 8
    indeks = 0
    saga = boy - 1
    while saga >= 1:
        if saga == 6:
            saga = 5  # dikey zamanlama sütunu atlanır
        yukari = ((saga + 1) & 2) == 0
        for dikey in range(boy):
            y = (boy - 1 - dikey) if yukari else dikey
            for j in range(2):
                x = saga - j
                if islev[y][x]:
                    continue
                if indeks < toplam_bit:
                    deger = (kodlar[indeks >> 3] >> (7 - (indeks & 7))) & 1
                    matris[y][x] = deger == 1
                indeks += 1
        saga -= 2

    # Maskeyi uygula (yalnızca veri hücrelerine)
    for y in range(boy):
        for x in range(boy):
            if islev[y][x]:
                continue
            if maske == 0:
                ters = (x + y) % 2 == 0
            elif maske == 1:
                ters = y % 2 == 0
            elif maske == 2:
                ters = x % 3 == 0
            elif maske == 3:
                ters = (x + y) % 3 == 0
            else:
                raise ValueError("Bu maske desteklenmiyor.")
            if ters:
                matris[y][x] = not matris[y][x]
    return matris


# ---------------------------------------------------------------------------
# Yazdırılabilir HTML
# ---------------------------------------------------------------------------

def qr_html(metin, baslik="Telefonunuzla dosya gönderin"):
    """QR kodu büyük ve yazdırmaya uygun tek dosyalık HTML sayfası."""
    matris = qr_matrisi(metin)
    hucre = min(9.0, 165.0 / len(matris))  # A4'e sığacak hücre boyu
    satirlar = []
    for satir in matris:
        hucreler = "".join(
            f'<td class="{"s" if hucre else "b"}"></td>' for hucre in satir)
        satirlar.append(f"<tr>{hucreler}</tr>")
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>QR Kod</title>
<style>
  @page {{ size: A4 portrait; margin: 18mm; }}
  body {{ font-family: Arial, sans-serif; text-align: center;
          color: #111; margin: 0; }}
  h1 {{ font-size: 30pt; margin: 0 0 6mm; }}
  p {{ font-size: 16pt; margin: 4mm 0; }}
  table {{ border-collapse: collapse; margin: 0 auto; }}
  td {{ padding: 0; }}
  td.s {{ width: {hucre:.2f}mm; height: {hucre:.2f}mm; background: #000; }}
  td.b {{ width: {hucre:.2f}mm; height: {hucre:.2f}mm; background: #fff; }}
  .adres {{ font-family: Consolas, monospace; font-size: 18pt;
            font-weight: bold; margin-top: 6mm; }}
  .not {{ font-size: 12pt; color: #444; }}
</style>
</head>
<body>
<h1>{baslik}</h1>
<p>Kamerayı açın, kodu okutun, dosyanızı seçin.</p>
<table>{''.join(satirlar)}</table>
<p class="adres">{metin}</p>
<p class="not">Kodu okutamazsanız yukarıdaki adresi telefonunuzun
tarayıcısına yazın.</p>
</body>
</html>
"""


def qr_yaz(metin, yol):
    """QR sayfasını dosyaya yazar; yolu döndürür."""
    from pathlib import Path
    yol = Path(yol)
    yol.write_text(qr_html(metin), encoding="utf-8")
    return yol
