"""Marka ön kontrolü testleri: normalleştirme, benzerlik, dizin kurulumu, risk ve rapor.

Ağa çıkmaz; küçük bir sahte dizinle çalışır. İbareler ve başvuru numaraları uydurmadır.
Çalıştırma:  python tests/test_on_kontrol.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from turk_marka import benzerlik as b  # noqa: E402
from turk_marka import dizin as dz  # noqa: E402
from turk_marka import normal as n  # noqa: E402
from turk_marka.kontrol import kontrol, rapor  # noqa: E402


def test_normal():
    assert n.duz("KAHVE DÜNYASI") == "kahve dunyasi"
    assert n.duz("IŞIK İNŞAAT") == "isik insaat"        # Türkçe büyük I/İ
    assert n.kompakt("Ali-Baba & Co.") == "alibabaco"
    assert n.fonetik("Quickk") == "kuik"
    assert n.fonetik("Philips") == "filips"
    assert n.kelimeler("Nordwind Enerji Ticaret Ltd. Şti.") == ["nordwind", "enerji"]
    assert n.arama_bicimleri("Kahve Dünyası") == ["kahve dünyası", "kahve dunyasi"]


def test_benzerlik():
    p = lambda a, k: b.karsilastir(a, k).puan  # noqa: E731
    assert p("Kahve Dünyası", "kahve dunyasi") == 100
    assert p("Nordwind", "nordwınd") == 100                     # noktasız ı
    assert p("Wolkan", "volkan") == 95                          # sesçe aynı
    assert p("Nordwind", "nordwind enerji") == 92               # aynen geçiyor
    assert p("kahve dünyası", "k the kahve") == 72              # küçük bir parça
    assert 80 <= p("Nordwind", "nordwing") < 92
    assert p("Nordwind", "tamamen başka") < 70


def _sahte_dizin(t: Path) -> Path:
    satirlar = [
        {"tur": "ilan", "basvuru_no": "2025/000001", "ibare": "nordwınd", "siniflar": [9, 42],
         "basvuru_tarihi": "01.02.2025", "bulten": "470", "bulten_tarihi": "2025-03-12"},
        {"tur": "ilan", "basvuru_no": "2025/000002", "ibare": "nordwing", "siniflar": [1],
         "basvuru_tarihi": "01.02.2025", "bulten": "470", "bulten_tarihi": "2025-03-12"},
        {"tur": "ilan", "basvuru_no": "2025/000003", "ibare": "nordwind kozmetik", "siniflar": [3],
         "basvuru_tarihi": "01.02.2025", "bulten": "470", "bulten_tarihi": "2025-03-12"},
        {"tur": "ilan", "basvuru_no": "2025/000004", "ibare": "güneş fırını", "siniflar": [30],
         "basvuru_tarihi": "01.02.2025", "bulten": "470", "bulten_tarihi": "2025-03-12"},
        {"tur": "serh", "basvuru_no": "2025/000005", "ibare": "", "siniflar": []},   # alınmaz
        {"tur": "ilan", "basvuru_no": "2025/000001", "ibare": "nordwınd", "siniflar": [9, 42],
         "basvuru_tarihi": "01.02.2025", "bulten": "480", "bulten_tarihi": "2025-11-12"},  # yeniden yayım
    ]
    k = t / "dosyalar"
    k.mkdir()
    with gzip.open(k / "a.jsonl.gz", "wt", encoding="utf-8") as f:
        for s in satirlar:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    return dz.kur(k, t / "dizin.sqlite")


def test_kontrol():
    with tempfile.TemporaryDirectory() as t:
        d = dz.Dizin(_sahte_dizin(Path(t)))
        durum = d.durum()
        assert durum.kayit == 4 and durum.ilk == "2025-03-12" and durum.son == "2025-11-12"

        s = kontrol("Nordwind", [9], dizin=d)
        assert s.risk == "yüksek"
        ilk = s.adaylar[0]
        assert ilk.basvuru_no == "2025/000001" and ilk.puan == 100 and ilk.sinif_durumu == "ortak"
        assert ilk.bulten == "480"                                     # en yeni yayım tutuldu
        risk = {a.basvuru_no: a.risk for a in s.adaylar}
        assert risk["2025/000002"] == "düşük"                          # yakın ama sınıf farklı
        assert risk["2025/000003"] == "düşük"                          # aynen geçiyor, sınıf farklı

        s = kontrol("Nordwind", [35], dizin=d)
        assert s.risk == "düşük"
        s = kontrol("Nordwind", [3], dizin=d)
        assert s.risk == "yüksek"                                      # "nordwind kozmetik" 3. sınıfta
        s = kontrol("Nordwind", dizin=d)                               # sınıf verilmedi
        assert s.risk == "yüksek" and s.adaylar[0].sinif_durumu == "sınıf verilmedi"

        s = kontrol("Bambaşka", [30], dizin=d)
        assert s.risk == "düşük" and not s.adaylar
        md = rapor(s)
        assert "isim boş" in md and "turkpatent.gov.tr" in md and "`bambaşka`, `bambaska`" in md

        md = rapor(kontrol("Nordwind", [9], dizin=d))
        assert "**Ön risk: YÜKSEK**" in md and "| yüksek | 100 | nordwınd | 2025/000001 | **9** 42 |" in md


if __name__ == "__main__":
    for fn in (test_normal, test_benzerlik, test_kontrol):
        fn()
        print("ok", fn.__name__)
