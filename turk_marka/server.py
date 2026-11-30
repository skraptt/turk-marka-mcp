"""Türk Marka MCP sunucusu (stdio).

Araçlar:
  marka_on_kontrol(isim, siniflar)  benzer ibareleri ve ön risk derecesini verir
  dizin_durumu()                    yerel dizinin kapsamını gösterir
  dizini_guncelle()                 yeni bülten dizinlerini indirip veritabanını yeniden kurar

Çalıştırma:  python -m turk_marka.server
"""

from __future__ import annotations

from . import dizin as dz
from .kontrol import kontrol, rapor

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Sunucu
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Sunucu

TALIMAT = (
    "Türk marka ön kontrolü. Bir proje, ürün ya da şirket için isim düşünülürken önce "
    "marka_on_kontrol'ü çağır. Sonucu kullanıcıya 'ön risk' olarak aktar; dizin yalnızca "
    "Resmî Marka Bülteni'nde ilan edilen başvuruları kapsar, bu yüzden 'isim boş' deme ve "
    "TÜRKPATENT'te elle yapılacak son kontrolü her zaman belirt. Bu bir hukuki görüş değildir."
)

mcp = _Sunucu("turk-marka", instructions=TALIMAT)


def _hazir() -> dz.Dizin:
    db = dz.onbellek() / "dizin.sqlite"
    if not db.exists():
        # İlk kurulum birkaç dakika sürebilir; MCP istemcisinin zaman aşımına takılmamak için
        # komut satırından yapılması önerilir: python -m turk_marka guncelle
        raise RuntimeError("Yerel dizin henüz kurulmamış. Bir kez 'python -m turk_marka guncelle' "
                           "komutunu çalıştırın ya da dizini_guncelle aracını kullanın.")
    return dz.Dizin(db)


@mcp.tool()
def marka_on_kontrol(isim: str, siniflar: list[int] | None = None) -> str:
    """Bir marka adının Türkiye'de daha önce başvurusu yapılmış benzer ibarelerle çakışıp çakışmadığını ön kontrol eder.

    isim: aranan marka ibaresi (ör. "Nordwind")
    siniflar: Nice sınıfları (1–45), ör. [9, 42]. Boş bırakılırsa bütün sınıflar dikkate alınır.
    Türkçe harf farklarını, ses ve yazım yakınlığını ve sınıf örtüşmesini değerlendirir; sonuç
    Markdown tablo ve kapsam uyarısıdır.
    """
    return rapor(kontrol(isim, siniflar, _hazir()))


@mcp.tool()
def dizin_durumu() -> str:
    """Yerel bülten dizininin kaç bülten ve başvuru içerdiğini ve hangi tarihleri kapsadığını gösterir."""
    try:
        d = _hazir().durum()
    except RuntimeError as e:
        return str(e)
    return f"{d.dosya} bülten dosyası, {d.kayit} başvuru, {d.ilk} – {d.son} arasında yayımlananlar."


@mcp.tool()
def dizini_guncelle() -> str:
    """Depodaki yeni bülten dizinlerini indirir ve yerel veritabanını yeniden kurar."""
    yeni = dz.indir()
    dz.kur()
    d = dz.Dizin().durum()
    return f"{yeni} yeni dosya indirildi. Dizin: {d.dosya} bülten, {d.kayit} başvuru, {d.ilk} – {d.son}."


def main():
    mcp.run()


if __name__ == "__main__":
    main()
