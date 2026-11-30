"""Komut satırı.

  python -m turk_marka guncelle                  dizini indir ve kur
  python -m turk_marka kontrol "Nordwind" 9 42   ön kontrol (sınıflar isteğe bağlı)
  python -m turk_marka durum
"""

from __future__ import annotations

import sys

from . import dizin as dz
from .kontrol import kontrol, rapor


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    komut, args = argv[0], argv[1:]
    if komut == "guncelle":
        yeni = dz.indir(log=lambda s: print(s, file=sys.stderr))
        dz.kur()
        d = dz.Dizin().durum()
        print(f"{yeni} yeni dosya. Dizin: {d.dosya} bülten, {d.kayit} başvuru, {d.ilk} – {d.son}")
    elif komut == "durum":
        d = dz.Dizin().durum()
        print(f"{d.dosya} bülten, {d.kayit} başvuru, {d.ilk} – {d.son}")
    elif komut == "kontrol":
        if not args:
            sys.exit("Kullanım: python -m turk_marka kontrol \"isim\" [sınıf ...]")
        print(rapor(kontrol(args[0], [int(s) for s in args[1:]])))
    else:
        sys.exit(f"Bilinmeyen komut: {komut}")


if __name__ == "__main__":
    main()
