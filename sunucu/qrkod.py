# -*- coding: utf-8 -*-
"""Saf Python QR kod üretici (yalnız standart kütüphane).

Bayt kipi, hata düzeltme seviyesi M, sürüm 1-40 kendiliğinden seçilir.
Çıktı: SVG metni. Algoritma ISO/IEC 18004'e göre (Nayuki'nin açık
uygulamasıyla aynı adımlar).
"""

_ECC_M = (-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24,
          28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28,
          28, 28, 28, 28, 28, 28, 28, 28, 28)
_BLOK_M = (-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14,
           16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38,
           40, 43, 45, 47, 49)
_ECL_BITLERI_M = 0


def _ham_modul(surum):
    sonuc = (16 * surum + 128) * surum + 64
    if surum >= 2:
        hiza = surum // 7 + 2
        sonuc -= (25 * hiza - 10) * hiza - 55
        if surum >= 7:
            sonuc -= 36
    return sonuc


def _veri_kelimesi(surum):
    return _ham_modul(surum) // 8 - _ECC_M[surum] * _BLOK_M[surum]


def _gf_carp(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_bolen(derece):
    sonuc = [0] * (derece - 1) + [1]
    kok = 1
    for _ in range(derece):
        for j in range(derece):
            sonuc[j] = _gf_carp(sonuc[j], kok)
            if j + 1 < derece:
                sonuc[j] ^= sonuc[j + 1]
        kok = _gf_carp(kok, 0x02)
    return sonuc


def _rs_kalan(veri, bolen):
    sonuc = [0] * len(bolen)
    for b in veri:
        carpan = b ^ sonuc.pop(0)
        sonuc.append(0)
        for i, katsayi in enumerate(bolen):
            sonuc[i] ^= _gf_carp(katsayi, carpan)
    return sonuc


class QR:
    def __init__(self, veri: bytes):
        surum = None
        for s in range(1, 41):
            sayac_bit = 8 if s <= 9 else 16
            if 4 + sayac_bit + 8 * len(veri) <= _veri_kelimesi(s) * 8:
                surum = s
                break
        if surum is None:
            raise ValueError("Veri QR için çok uzun.")
        self.surum = surum
        self.boy = surum * 4 + 17
        self.m = [[False] * self.boy for _ in range(self.boy)]
        self.islev = [[False] * self.boy for _ in range(self.boy)]
        self._islev_desenleri()
        self._kelimeleri_ciz(self._ecc_ekle(self._veri_kodla(veri)))
        en_iyi, en_iyi_ceza = 0, None
        for maske in range(8):
            self._maske(maske)
            self._bicim_bitleri(maske)
            ceza = self._ceza()
            if en_iyi_ceza is None or ceza < en_iyi_ceza:
                en_iyi, en_iyi_ceza = maske, ceza
            self._maske(maske)  # XOR geri alır
        self.maske = en_iyi
        self._maske(en_iyi)
        self._bicim_bitleri(en_iyi)

    # -- çizim --------------------------------------------------------------
    def _koy(self, x, y, koyu):
        self.m[y][x] = koyu
        self.islev[y][x] = True

    def _islev_desenleri(self):
        b = self.boy
        for i in range(b):
            self._koy(6, i, i % 2 == 0)
            self._koy(i, 6, i % 2 == 0)
        for (x, y) in ((3, 3), (b - 4, 3), (3, b - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < b and 0 <= yy < b:
                        self._koy(xx, yy,
                                  max(abs(dx), abs(dy)) not in (2, 4))
        konumlar = self._hiza_konumlari()
        son = len(konumlar) - 1
        for i, x in enumerate(konumlar):
            for j, y in enumerate(konumlar):
                if (i, j) in ((0, 0), (0, son), (son, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._koy(x + dx, y + dy,
                                  max(abs(dx), abs(dy)) != 1)
        self._bicim_bitleri(0)
        self._surum_bitleri()

    def _hiza_konumlari(self):
        if self.surum == 1:
            return []
        sayi = self.surum // 7 + 2
        adim = (self.surum * 8 + sayi * 3 + 5) // (sayi * 4 - 4) * 2
        sonuc = [self.boy - 7 - i * adim for i in range(sayi - 1)] + [6]
        return list(reversed(sonuc))

    def _bicim_bitleri(self, maske):
        veri = (_ECL_BITLERI_M << 3) | maske
        kalan = veri
        for _ in range(10):
            kalan = (kalan << 1) ^ ((kalan >> 9) * 0x537)
        bitler = (veri << 10 | kalan) ^ 0x5412

        def bit(i):
            return ((bitler >> i) & 1) != 0
        b = self.boy
        for i in range(6):
            self._koy(8, i, bit(i))
        self._koy(8, 7, bit(6))
        self._koy(8, 8, bit(7))
        self._koy(7, 8, bit(8))
        for i in range(9, 15):
            self._koy(14 - i, 8, bit(i))
        for i in range(8):
            self._koy(b - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self._koy(8, b - 15 + i, bit(i))
        self._koy(8, b - 8, True)

    def _surum_bitleri(self):
        if self.surum < 7:
            return
        kalan = self.surum
        for _ in range(12):
            kalan = (kalan << 1) ^ ((kalan >> 11) * 0x1F25)
        bitler = self.surum << 12 | kalan
        for i in range(18):
            koyu = ((bitler >> i) & 1) != 0
            a, c = self.boy - 11 + i % 3, i // 3
            self._koy(a, c, koyu)
            self._koy(c, a, koyu)

    # -- veri ---------------------------------------------------------------
    def _veri_kodla(self, veri):
        bitler = []

        def ekle(deger, uzunluk):
            for i in reversed(range(uzunluk)):
                bitler.append((deger >> i) & 1)
        ekle(0b0100, 4)
        ekle(len(veri), 8 if self.surum <= 9 else 16)
        for b in veri:
            ekle(b, 8)
        kapasite = _veri_kelimesi(self.surum) * 8
        ekle(0, min(4, kapasite - len(bitler)))
        ekle(0, (-len(bitler)) % 8)
        kelimeler = [int("".join(map(str, bitler[i:i + 8])), 2)
                     for i in range(0, len(bitler), 8)]
        dolgu = 0xEC
        while len(kelimeler) < kapasite // 8:
            kelimeler.append(dolgu)
            dolgu ^= 0xEC ^ 0x11
        return kelimeler

    def _ecc_ekle(self, veri):
        s = self.surum
        blok_sayisi, ecc_uz = _BLOK_M[s], _ECC_M[s]
        ham = _ham_modul(s) // 8
        kisa_sayisi = blok_sayisi - ham % blok_sayisi
        kisa_uz = ham // blok_sayisi
        bolen = _rs_bolen(ecc_uz)
        bloklar, k = [], 0
        for i in range(blok_sayisi):
            uz = kisa_uz - ecc_uz + (0 if i < kisa_sayisi else 1)
            dat = veri[k:k + uz]
            k += uz
            ecc = _rs_kalan(dat, bolen)
            if i < kisa_sayisi:
                dat = dat + [0]
            bloklar.append(dat + ecc)
        sonuc = []
        for i in range(len(bloklar[0])):
            for j, blok in enumerate(bloklar):
                if i != kisa_uz - ecc_uz or j >= kisa_sayisi:
                    sonuc.append(blok[i])
        return sonuc

    def _kelimeleri_ciz(self, veri):
        i, b = 0, self.boy
        sag = b - 1
        while sag >= 1:
            if sag == 6:
                sag = 5
            for dikey in range(b):
                for j in range(2):
                    x = sag - j
                    yukari = ((sag + 1) & 2) == 0
                    y = (b - 1 - dikey) if yukari else dikey
                    if not self.islev[y][x] and i < len(veri) * 8:
                        self.m[y][x] = ((veri[i >> 3] >> (7 - (i & 7))) & 1) != 0
                        i += 1
            sag -= 2

    def _maske(self, maske):
        for y in range(self.boy):
            for x in range(self.boy):
                if self.islev[y][x]:
                    continue
                if maske == 0:
                    t = (x + y) % 2 == 0
                elif maske == 1:
                    t = y % 2 == 0
                elif maske == 2:
                    t = x % 3 == 0
                elif maske == 3:
                    t = (x + y) % 3 == 0
                elif maske == 4:
                    t = (x // 3 + y // 2) % 2 == 0
                elif maske == 5:
                    t = x * y % 2 + x * y % 3 == 0
                elif maske == 6:
                    t = (x * y % 2 + x * y % 3) % 2 == 0
                else:
                    t = ((x + y) % 2 + x * y % 3) % 2 == 0
                if t:
                    self.m[y][x] = not self.m[y][x]

    def _ceza(self):
        """Basitleştirilmiş ceza puanı (yalnız maske seçimi için)."""
        b, ceza = self.boy, 0
        satirlar = self.m
        sutunlar = [[self.m[y][x] for y in range(b)] for x in range(b)]
        for dizi in satirlar + sutunlar:
            seri, onceki = 0, None
            for h in dizi:
                if h == onceki:
                    seri += 1
                else:
                    if seri >= 5:
                        ceza += seri - 2
                    seri, onceki = 1, h
            if seri >= 5:
                ceza += seri - 2
        for y in range(b - 1):
            for x in range(b - 1):
                h = self.m[y][x]
                if h == self.m[y][x + 1] == self.m[y + 1][x] == self.m[y + 1][x + 1]:
                    ceza += 3
        koyu = sum(sum(s) for s in self.m)
        ceza += (abs(koyu * 20 - b * b * 10) // (b * b)) * 10
        return ceza

    # -- çıktı --------------------------------------------------------------
    def svg(self, kenar=4):
        b = self.boy + kenar * 2
        yol = []
        for y in range(self.boy):
            for x in range(self.boy):
                if self.m[y][x]:
                    yol.append(f"M{x + kenar},{y + kenar}h1v1h-1z")
        return ('<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
                f'viewBox="0 0 {b} {b}" shape-rendering="crispEdges">'
                f'<rect width="100%" height="100%" fill="#fff"/>'
                f'<path d="{"".join(yol)}" fill="#000"/></svg>')


def qr_svg(metin):
    return QR(metin.encode("utf-8")).svg()
