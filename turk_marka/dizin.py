"""Bülten dizinini indirir ve yerel bir SQLite veritabanında aranabilir hâle getirir.

Dizin dosyaları, depodaki "dizin" sürümünde bülten başına bir `.jsonl.gz` olarak
duruyor ("Bülten dizini" iş akışı üretir). Bu modül:

  1. Sürümdeki dosya listesini GitHub API'sinden okur, eksik olanları indirir
     (önbellek: $TURK_MARKA_DIZIN ya da ~/.cache/turk-marka-mcp),
  2. Hepsini `dizin.sqlite` içinde tek tabloda toplar. Aynı başvuru birden çok
     bültende geçiyorsa en yeni yayım tutulur. İbaresi olmayan kayıtlar alınmaz,
  3. Yazım benzerliği için FTS5 trigram dizini kurar.
"""

from __future__ import annotations

import gzip
import json
import os
import sqlite3
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import normal as n

DEPO = os.environ.get("TURK_MARKA_DEPO", "skraptt/turk-marka-mcp")
UA = "turk-marka-mcp (+https://github.com/skraptt/turk-marka-mcp)"
SEMA = 2


def onbellek() -> Path:
    p = Path(os.environ.get("TURK_MARKA_DIZIN") or Path.home() / ".cache" / "turk-marka-mcp")
    (p / "dosyalar").mkdir(parents=True, exist_ok=True)
    return p


def _get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    h = {"User-Agent": UA, "Accept": accept}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r:
        return r.read()


def indir(log=lambda s: None) -> int:
    """Eksik dizin dosyalarını indirir; indirilen dosya sayısını döner."""
    rel = json.loads(_get(f"https://api.github.com/repos/{DEPO}/releases/tags/dizin"))
    klasor = onbellek() / "dosyalar"
    yeni = 0
    for a in rel.get("assets", []):
        if not a["name"].endswith(".jsonl.gz"):
            continue
        hedef = klasor / a["name"]
        if hedef.exists() and hedef.stat().st_size == a["size"]:
            continue
        veri = _get(a["url"], accept="application/octet-stream")
        tmp = hedef.with_suffix(".tmp")
        tmp.write_bytes(veri)
        tmp.replace(hedef)
        yeni += 1
        log(f"indirildi: {a['name']}")
    return yeni


def kur(klasor: Path | None = None, db: Path | None = None) -> Path:
    """jsonl.gz dosyalarından SQLite veritabanını (yeniden) kurar."""
    klasor = klasor or onbellek() / "dosyalar"
    db = db or onbellek() / "dizin.sqlite"
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    c.executescript("""
        CREATE TABLE kayit (
          basvuru_no TEXT PRIMARY KEY, ibare TEXT, kompakt TEXT, fonetik TEXT, iskelet TEXT,
          siniflar TEXT, basvuru_tarihi TEXT, tur TEXT, sekil INTEGER, uluslararasi_no TEXT,
          bulten TEXT, bulten_tarihi TEXT, sayfa INTEGER);
        CREATE TABLE bilgi (anahtar TEXT PRIMARY KEY, deger TEXT);
    """)
    dosya_sayisi = 0
    for f in sorted(klasor.glob("*.jsonl.gz")):
        dosya_sayisi += 1
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for satir in fh:
                r = json.loads(satir)
                ibare = (r.get("ibare") or "").strip()
                no = r.get("basvuru_no") or r.get("uluslararasi_no")
                if not ibare or not no or r.get("tur") == "serh":
                    continue
                c.execute(
                    """INSERT INTO kayit VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(basvuru_no) DO UPDATE SET
                         ibare=excluded.ibare, kompakt=excluded.kompakt, fonetik=excluded.fonetik,
                         iskelet=excluded.iskelet, siniflar=excluded.siniflar, bulten=excluded.bulten,
                         bulten_tarihi=excluded.bulten_tarihi, sayfa=excluded.sayfa
                       WHERE excluded.bulten_tarihi > kayit.bulten_tarihi""",
                    (no, ibare, n.kompakt(ibare), n.fonetik(ibare), n.iskelet(ibare),
                     " ".join(str(s) for s in r.get("siniflar") or []), r.get("basvuru_tarihi", ""),
                     r.get("tur", ""), int(bool(r.get("sekil"))), r.get("uluslararasi_no", ""),
                     r.get("bulten", ""), r.get("bulten_tarihi", ""), r.get("sayfa") or 0))
    c.executescript("""
        CREATE INDEX i_fonetik ON kayit(fonetik);
        CREATE INDEX i_iskelet ON kayit(iskelet);
        CREATE VIRTUAL TABLE tri USING fts5(duz, content='', tokenize='trigram');
    """)
    c.execute("INSERT INTO tri(rowid, duz) SELECT rowid, kompakt FROM kayit")
    ilk, son, adet = c.execute("SELECT min(bulten_tarihi), max(bulten_tarihi), count(*) FROM kayit").fetchone()
    for k, v in {"sema": SEMA, "dosya": dosya_sayisi, "kayit": adet, "ilk": ilk or "", "son": son or ""}.items():
        c.execute("INSERT INTO bilgi VALUES (?,?)", (k, str(v)))
    c.commit()
    c.close()
    tmp.replace(db)
    return db


@dataclass
class Durum:
    dosya: int
    kayit: int
    ilk: str
    son: str


class Dizin:
    def __init__(self, db: Path | None = None):
        self.db = db or onbellek() / "dizin.sqlite"
        self.c = sqlite3.connect(self.db)
        self.c.row_factory = sqlite3.Row

    def durum(self) -> Durum:
        b = dict(self.c.execute("SELECT anahtar, deger FROM bilgi").fetchall())
        return Durum(int(b.get("dosya", 0)), int(b.get("kayit", 0)), b.get("ilk", ""), b.get("son", ""))

    def adaylar(self, isim: str, en_fazla: int = 3000) -> list[sqlite3.Row]:
        """Benzer olabilecek kayıtları getirir (puanlama çağıranda yapılır)."""
        kp, fn, isk = n.kompakt(isim), n.fonetik(isim), n.iskelet(isim)
        rowids: dict[int, None] = {}
        q = "SELECT rowid FROM kayit WHERE kompakt = ? OR fonetik = ? OR (length(?) >= 5 AND iskelet = ?)"
        for (r,) in self.c.execute(q, (kp, fn, isk, isk)):
            rowids[r] = None
        # Ayırt edici kelimelerin ve bütün ibarenin trigramları (aynen geçenler ve yakın yazımlar)
        parcalar = {kp} | {w for w in n.kelimeler(isim)}
        trigramlar = sorted({p[i:i + 3] for p in parcalar if len(p) >= 3 for i in range(len(p) - 2)})
        if trigramlar:
            sorgu = " OR ".join('"' + t.replace('"', '') + '"' for t in trigramlar)
            for (r,) in self.c.execute("SELECT rowid FROM tri WHERE tri MATCH ? ORDER BY rank LIMIT ?",
                                       (sorgu, en_fazla)):
                rowids[r] = None
        if not rowids:
            return []
        ids = list(rowids)
        out = []
        for i in range(0, len(ids), 900):
            parca = ids[i:i + 900]
            out += self.c.execute(f"SELECT * FROM kayit WHERE rowid IN ({','.join('?' * len(parca))})",
                                  parca).fetchall()
        return out
