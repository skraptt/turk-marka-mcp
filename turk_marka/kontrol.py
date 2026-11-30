"""Marka ön kontrolü: benzer ibareleri bulur, sınıflara göre risk derecesi verir.

Sonuç hukuki görüş değildir. Dizin yalnızca Resmî Marka Bülteni'nde yayımlanan
başvuruları içerir; eski tescilleri, yenilemeleri ve başvurunun sonraki durumunu
(tescil, ret, geri çekme, hükümsüzlük) göstermez. Bu yüzden "risk düşük" sonucu
"isim boş" demek değildir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import benzerlik as b
from . import normal as n
from .dizin import Dizin

ARAMA_SAYFASI = "https://www.turkpatent.gov.tr/arastirma-yap?form=trademark"

# Sık birlikte değerlendirilen (mal/hizmet benzerliği tartışılan) sınıflar. Kaba bir
# yardımcıdır; benzerliği belirleyen sınıf numarası değil, malların ve hizmetlerin kendisidir.
ILGILI_SINIFLAR = [
    {9, 38, 42}, {3, 5, 44}, {14, 18, 25, 26}, {29, 30, 31, 32, 43}, {32, 33},
    {16, 35, 41}, {36, 35}, {37, 19, 6}, {39, 12}, {28, 41, 9}, {20, 24, 27},
]


def ilgili(s1: int, s2: int) -> bool:
    return any(s1 in g and s2 in g for g in ILGILI_SINIFLAR)


@dataclass
class Aday:
    basvuru_no: str
    ibare: str
    siniflar: list[int]
    basvuru_tarihi: str
    bulten: str
    bulten_tarihi: str
    tur: str
    sekil: bool
    puan: int
    gerekce: str
    sinif_durumu: str          # "ortak", "ilgili", "farklı", "sınıf verilmedi"
    ortak_siniflar: list[int] = field(default_factory=list)
    risk: str = "düşük"


@dataclass
class Sonuc:
    isim: str
    siniflar: list[int]
    risk: str
    adaylar: list[Aday]
    kapsam: str
    arama_bicimleri: list[str]


SIRA = {"yüksek": 3, "orta": 2, "düşük": 1}


def _risk(puan: int, sinif_durumu: str) -> str:
    yakin = sinif_durumu in ("ortak", "sınıf verilmedi")
    if puan >= 90 and yakin:
        return "yüksek"
    if (puan >= 90 and sinif_durumu == "ilgili") or (puan >= 78 and yakin):
        return "orta"
    return "düşük"


def kontrol(isim: str, siniflar: list[int] | None = None, dizin: Dizin | None = None,
            en_fazla: int = 15, esik: int = 70) -> Sonuc:
    isim = (isim or "").strip()
    if len(n.kompakt(isim)) < 2:
        raise ValueError("Marka ibaresi en az iki harf ya da rakam içermeli.")
    siniflar = sorted({int(s) for s in siniflar or [] if 1 <= int(s) <= 45})
    dizin = dizin or Dizin()
    d = dizin.durum()

    adaylar: list[Aday] = []
    for r in dizin.adaylar(isim):
        bz = b.karsilastir(isim, r["ibare"])
        if bz.puan < esik:
            continue
        ks = [int(s) for s in (r["siniflar"] or "").split()]
        if not siniflar:
            durum, ortak = "sınıf verilmedi", []
        else:
            ortak = sorted(set(ks) & set(siniflar))
            if ortak:
                durum = "ortak"
            elif any(ilgili(a, k) for a in siniflar for k in ks):
                durum = "ilgili"
            else:
                durum = "farklı"
        a = Aday(r["basvuru_no"], r["ibare"], ks, r["basvuru_tarihi"], r["bulten"], r["bulten_tarihi"],
                 r["tur"], bool(r["sekil"]), bz.puan, bz.gerekce, durum, ortak)
        a.risk = _risk(a.puan, durum)
        adaylar.append(a)

    adaylar.sort(key=lambda a: (SIRA[a.risk], a.puan, a.bulten_tarihi), reverse=True)
    genel = adaylar[0].risk if adaylar else "düşük"
    kapsam = (f"{d.dosya} bülten dosyası, {d.kayit:,} başvuru".replace(",", ".")
              + (f"; {d.ilk} – {d.son} arasında yayımlananlar" if d.ilk else ""))
    return Sonuc(isim, siniflar, genel, adaylar[:en_fazla], kapsam, n.arama_bicimleri(isim))


def rapor(s: Sonuc) -> str:
    """Sonucu Türkçe Markdown olarak yazar."""
    sinif = ", ".join(map(str, s.siniflar)) if s.siniflar else "belirtilmedi (bütün sınıflar)"
    baslik = {"yüksek": "YÜKSEK", "orta": "ORTA", "düşük": "DÜŞÜK"}[s.risk]
    satirlar = [
        f"## Marka ön kontrolü: \"{s.isim}\"",
        "",
        f"**Ön risk: {baslik}** · Sınıflar: {sinif}",
        "",
    ]
    if s.adaylar:
        satirlar += [
            "| Risk | Benzerlik | İbare | Başvuru no | Sınıflar | Başvuru tarihi | Bülten | Neden |",
            "|---|---:|---|---|---|---|---|---|",
        ]
        for a in s.adaylar:
            sn = " ".join(f"**{k}**" if k in a.ortak_siniflar else str(k) for k in a.siniflar)
            satirlar.append(
                f"| {a.risk} | {a.puan} | {a.ibare} | {a.basvuru_no} | {sn} | {a.basvuru_tarihi} "
                f"| {a.bulten} ({a.bulten_tarihi}) | {a.gerekce}; sınıf: {a.sinif_durumu} |")
        satirlar.append("")
    else:
        satirlar += ["Dizinde benzer bir ibare bulunamadı.", ""]
    satirlar += [
        "**Bu sonuç neyi kapsıyor?**",
        f"- Taranan: Resmî Marka Bülteni'nde ilan edilen başvurular ({s.kapsam}).",
        "- Kapsamıyor: bu tarihten eski tescilleri, yenilemeleri, başvuruların sonraki durumunu "
        "(tescil, ret, geri çekme, hükümsüzlük), şekil markalarının görsel benzerliğini, "
        "tescilsiz kullanımları ve ticaret unvanlarını.",
        "- \"Düşük\" sonucu \"isim boş\" anlamına gelmez; benzerlik ve sınıf değerlendirmesi "
        "karıştırılma ihtimaline dair hukuki bir görüş değildir.",
        "",
        "**Kesin sonuç için:** TÜRKPATENT marka araştırmasında (" + ARAMA_SAYFASI + ") şu yazımları "
        "\"içinde geçen\" seçeneğiyle ve ilgili Nice sınıflarıyla arayın: "
        + ", ".join(f"`{v}`" for v in s.arama_bicimleri)
        + ". Resmî arama Türkçe harflere duyarlı; iki yazımı da deneyin.",
    ]
    return "\n".join(satirlar) + "\n"
