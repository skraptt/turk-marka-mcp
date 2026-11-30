"""İki marka ibaresinin ne kadar benzediğini 0–100 arası puanlar.

Bu bir hukuki "karıştırılma ihtimali" değerlendirmesi değildir. Amaç, bir avukatın
bakması gereken adayları sıralamak. Puan, şu sinyallerin en güçlüsüdür:

  100  aynı (Türkçe harf ve noktalama farkı yok sayılarak)
   95  sesçe aynı (q/k, w/v, çift harf vb.)
   92  aranan ibarenin ayırt edici kelimeleri kayıtlı ibarede aynen geçiyor:
       "nordwind" ile "nordwind enerji ticaret"
   90  kayıtlı ibare, aranan ibarenin büyük kısmını oluşturuyor (tersi); küçük bir
       parçasıysa ("kahve" ile "kahve dünyası") 72
  70–99 yazım yakınlığı (Levenshtein oranı) bütün ibare ya da tek kelime düzeyinde
   85  ünsüz iskeleti aynı (en az 4 ünsüz)
"""

from __future__ import annotations

from dataclasses import dataclass

from . import normal as n


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    onceki = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        simdi = [i]
        for j, cb in enumerate(b, 1):
            simdi.append(min(onceki[j] + 1, simdi[j - 1] + 1, onceki[j - 1] + (ca != cb)))
        onceki = simdi
    return onceki[-1]


def oran(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return 1 - levenshtein(a, b) / max(len(a), len(b))


@dataclass
class Benzerlik:
    puan: int
    gerekce: str


def karsilastir(aranan: str, kayitli: str) -> Benzerlik:
    ak, kk = n.kompakt(aranan), n.kompakt(kayitli)
    if not ak or not kk:
        return Benzerlik(0, "")
    if ak == kk:
        return Benzerlik(100, "aynı ibare")
    adaylar: list[Benzerlik] = []
    if n.fonetik(aranan) == n.fonetik(kayitli):
        adaylar.append(Benzerlik(95, "sesçe aynı"))

    aw, kw = n.kelimeler(aranan), n.kelimeler(kayitli)
    if aw and kw:
        kset, aset = set(kw), set(aw)
        if aset <= kset:
            adaylar.append(Benzerlik(92, "aranan ibare kayıtlı ibarenin içinde aynen geçiyor"))
        elif kset <= aset:
            # Kayıtlı ibare, aranan ibarenin yalnızca bir parçasıysa (ör. "kahve" ile
            # "kahve dünyası") örtüşme o parçanın ağırlığı kadar sayılır.
            pay = sum(len(w) for w in kset) / max(len(ak), 1)
            if pay >= 0.6:
                adaylar.append(Benzerlik(90, "kayıtlı ibare aranan ibarenin içinde geçiyor"))
            else:
                adaylar.append(Benzerlik(72, "aranan ibarenin bir kelimesini içeriyor"))
        elif len(ak) >= 5 and ak in kk:
            adaylar.append(Benzerlik(85, "aranan ibare kayıtlı ibarede bitişik geçiyor"))

    r = oran(ak, kk)
    if r >= 0.7:
        adaylar.append(Benzerlik(round(r * 100), f"yazımı çok yakın (%{round(r * 100)})"))
    # Kelime düzeyi: ayırt edici kelimelerden biri çok yakınsa (en az 4 harf)
    en_iyi, cift = 0.0, ("", "")
    for a in aw:
        for k in kw:
            if len(a) >= 4 and len(k) >= 4 and a != k:   # aynı kelime yukarıda sayıldı
                rr = oran(n.fonetik(a), n.fonetik(k))
                if rr > en_iyi:
                    en_iyi, cift = rr, (a, k)
    if en_iyi >= 0.8 and len(aw) <= 3:
        p = round(en_iyi * 100 * (0.92 if len(aw) == 1 else 0.85))
        adaylar.append(Benzerlik(p, f"'{cift[0]}' ile '{cift[1]}' çok yakın"))

    ai, ki = n.iskelet(aranan), n.iskelet(kayitli)
    if len(ai) >= 5 and ai == ki:
        adaylar.append(Benzerlik(85, "ünsüz iskeleti aynı"))

    return max(adaylar, key=lambda b: b.puan) if adaylar else Benzerlik(round(r * 100), "")
