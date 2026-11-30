"""Türkçe marka ibarelerini karşılaştırmaya hazırlar.

TÜRKPATENT'in kendi araması harf duyarlı: "kahve dunyasi" ile "kahve dünyası"
farklı sonuç veriyor. Burada her ibare birkaç biçime indirgenir:

  kucuk     Türkçe kurallarla küçük harf ("I" -> "ı", "İ" -> "i")
  duz       Türkçe harfler ASCII'ye (ç->c, ğ->g, ı->i, ö->o, ş->s, ü->u), noktalama boşluğa
  kompakt   duz'un boşluksuz hâli: "kahve dunyasi" -> "kahvedunyasi"
  fonetik   kompakt'ın sesçe yakın biçimi: q->k, w->v, x->ks, ph->f, çift harfler teke
  iskelet   ilk harf + ünsüzler: "kahvedunyasi" -> "khvdnys"
"""

from __future__ import annotations

import re
import unicodedata

_KATLA = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
                        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o"})
_SESLI = set("aeiou")

# Ayırt edici olmayan, sık geçen kelimeler: tek başına benzerlik sayılmaz.
ETKISIZ = frozenset("""
ve ile the and of de da for by a an
ltd sti şti as aş anonim limited sirketi şirketi sirket şirket san sanayi tic ticaret
ins insaat inşaat gida gıda tekstil turizm group grup holding co company inc gmbh
marka logo sekil şekil
""".split())


def kucuk(s: str) -> str:
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def duz(s: str) -> str:
    t = unicodedata.normalize("NFC", kucuk(s)).translate(_KATLA)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"[^0-9a-z]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def kompakt(s: str) -> str:
    return duz(s).replace(" ", "")


def fonetik(s: str) -> str:
    t = kompakt(s)
    t = t.replace("ph", "f").replace("q", "k").replace("w", "v").replace("x", "ks")
    t = t.replace("ck", "k").replace("th", "t")
    return re.sub(r"(.)\1+", r"\1", t)


def iskelet(s: str) -> str:
    t = fonetik(s)
    if not t:
        return ""
    return t[0] + "".join(ch for ch in t[1:] if ch not in _SESLI)


def kelimeler(s: str) -> list[str]:
    """Ayırt edici kelimeler (en az 3 harf, ETKISIZ dışı)."""
    out = []
    for w in duz(s).split():
        if len(w) >= 3 and w not in ETKISIZ and kucuk(w) not in ETKISIZ:
            out.append(w)
    return out


def arama_bicimleri(s: str) -> list[str]:
    """TÜRKPATENT'te elle aranacak yazımlar: olduğu gibi ve Türkçe harfsiz."""
    out = []
    for v in (kucuk(s).strip(), duz(s)):
        if v and v not in out:
            out.append(v)
    return out
