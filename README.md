# Türk Marka MCP (geliştirme aşamasında)

Türk marka hukuku için açık kaynak bir MCP sunucusu. Şu an tek bir iş yapıyor: **marka ön kontrolü**. Yeni bir proje, ürün ya da şirket için isim düşünülürken, o ismin Türkiye'de daha önce başvurusu yapılmış benzer ibarelerle çakışıp çakışmadığına bakıyor.

Hedeflenen ikinci iş: bir müvekkil logosunu son iki ayda Resmî Marka Bülteni'nde yayımlanan markalarla karşılaştırıp yayına itiraz (SMK m. 18) kararına destek olmak.

> Bu bir hukuki görüş değildir. Sonuç bir **ön risk** derecesidir; kesin sonuç için TÜRKPATENT'te araştırma gerekir.

## Marka ön kontrolü

```text
python -m turk_marka kontrol "Nordwind" 9 42
```

Araç şunları yapıyor:

- **Arama:** Resmî Marka Bülteni dizininde benzer ibareleri arar.
- **Türkçe harf farkları:** "dunyasi" ile "dünyası" aynı sayılır. TÜRKPATENT'in kendi araması bu konuda harf duyarlıdır.
- **Benzerlik sinyalleri:**
  - Ses yakınlığı (Wolkan / Volkan)
  - Yazım yakınlığı (Nordwind / Nordwing)
  - Aranan ibarenin daha uzun bir markanın içinde aynen geçmesi
- **Nice sınıfları:** Aynı, sık ilişkilendirilen ya da farklı sınıf olarak değerlendirilir.
- **Sonuç:** **yüksek / orta / düşük** ön risk ve adayların tablosu. Altında neyin taranıp neyin taranmadığı ve TÜRKPATENT'te elle aranacak yazımlar yazar.

**Kapsam sınırı:** Dizin yalnızca bültende ilan edilen başvuruları içerir. Aşağıdakileri göstermez:

- dizinin başlangıcından eski tescilleri ve yenilemeleri
- başvurunun sonraki durumunu (tescil, ret, geri çekme)
- şekil markalarının görsel benzerliğini
- tescilsiz kullanımları ve ticaret unvanlarını

Bu yüzden "düşük" sonucu "isim boş" anlamına gelmez.

### Kurulum

Python 3.10+ gerekir.

```bash
git clone https://github.com/skraptt/turk-marka-mcp.git && cd turk-marka-mcp
pip install -e .
python -m turk_marka guncelle      # dizini indirir ve kurar (bir kez; birkaç dakika)
python -m turk_marka kontrol "Kahve Dünyası" 30 43
```

Dizin `~/.cache/turk-marka-mcp` içinde tutulur. Şu an yaklaşık 25 MB indirilir ve kurulan veritabanı yaklaşık 220 MB tutar; arşiv 2015'e kadar tamamlanınca bu iki rakam yaklaşık iki katına çıkar. Yeni bültenleri almak için `guncelle` komutunu tekrar çalıştırın.

### Claude'a bağlama (MCP)

Claude Desktop'ta **Settings → Developer → Edit Config** ile `claude_desktop_config.json` dosyasını açın ve şunu ekleyin:

```json
{
  "mcpServers": {
    "turk-marka": { "command": "turk-marka-mcp" }
  }
}
```

`turk-marka-mcp` komutu `pip install -e .` ile kurulur. Bulunamazsa tam yolunu yazın (`which turk-marka-mcp`).

Claude Code için:

```bash
claude mcp add turk-marka -- turk-marka-mcp
```

Araçlar:

- `marka_on_kontrol(isim, siniflar)`
- `dizin_durumu()`
- `dizini_guncelle()`

## Altyapı

Ön kontrolün verisini iki GitHub Actions iş akışı üretir:

- **Bülten yoklaması:** tek bir bülteni indirip yapısını ölçer.
- **Bülten dizini:** bülten arşivini listeler ve bültenleri aranabilir bir dizine çevirir. Dizin, depodaki **dizin** sürümünde bülten başına bir dosya olarak durur.

## Bülten yoklaması

1. GitHub'da **Actions → Bülten yoklaması → Run workflow**.
2. Varsayılan adres 503 sayılı bülten (27.10.2026). Başka bir sayı için [Bültenler](https://www.turkpatent.gov.tr/bultenler) sayfasındaki "İndir" bağlantısını yapıştır.
3. Hızlı deneme için `max_pages` alanına örneğin `60` yaz; tam bülten için `0` bırak.
4. Rapor iş özetinde görünür. Örnek önizlemeler ve `ornek_kayitlar.json` üç gün saklanan **bulten-yoklama** çıktısındadır.

Rapor şunları ölçer: kayıt sayısı, (531) Viyana kodlarının oranı, logoların kendi kayıtlarına doğru bağlanıp bağlanmadığı, alan tutarlılığı ve önizleme arşivinin boyutu.

## Bülten dizini

**Neden bültenler?** TÜRKPATENT'in marka araştırma sayfası reCAPTCHA ile korunuyor, TMview'un kullanım şartları da otomatik erişime izin vermiyor. Bu yüzden ikisine de dokunulmaz. Resmî Marka Bülteni ise herkesin indirmesi için yayımlanıyor. Arşiv listesi, Bültenler sayfasının kendi kullandığı adresten alınıyor.

**Kapsam sınırı:** Bültenler yayıma çıkan başvuruları içerir. Eski tescilleri, yenilemeleri ve başvurunun sonraki durumunu (ret, geri çekme, sona erme) göstermez. Bu yüzden dizin "bu isim boş" sonucunu veremez. Sadece "şu bültenlerde benzer ibareler yayımlanmış" diyebilir. Kesin sonuç için TÜRKPATENT'te elle araştırma gerekir.

**Gece çalışması:** İş akışı her gece kendiliğinden `tam` kipinde çalışır ve henüz dizinlenmemiş en yeni 20 bülteni işler. Arşiv bitince yalnızca yeni çıkan bültenleri ekler. Marka Gazetesi dosyaları (tescil listeleri) şimdilik dizine alınmaz.

**Elle çalıştırma** (Actions → **Bülten dizini** → Run workflow):

- `kip = ornek`: Her yıldan (ya da `yillar` ile seçilen yıllardan) bir bültenin ilk `max_pages` sayfasını okur. Ayrıştırıcının eski bülten biçimlerinde çalışıp çalışmadığını gösteren bir tablo üretir. Hiçbir şey yayımlamaz.
- `kip = tam`: Henüz dizinlenmemiş en yeni `adet` bülteni baştan sona okur. Her birinin dizinini (`<kimlik>.jsonl.gz`) ve özetini depodaki **dizin** sürümüne ekler. Aynı anda en fazla iki bülten indirilir. Bir bülten yaklaşık 400 MB olduğu için her çalıştırma birkaç bülteni işler; iş akışını tekrar çalıştırmak kaldığı yerden devam eder.

Araçlar: `tools/bulten_listesi.py` (arşiv listesi), `tools/dizin_plani.py` (hangi bültenler işlenecek), `tools/bulten_dizini.py` (PDF'ten dizine), `tools/dizin_raporu.py` (özet tablo).

## Kişisel veri

(731) sahip ve "Vekil:" satırlarının içeriği hiçbir çıktıya yazılmaz, dizine de girmez; yalnızca alanın varlığı sayılır. Bülten PDF'inin kendisi yüklenmez ve saklanmaz.

## Yerel test

```
pip install pymupdf pillow pdfplumber reportlab
python tests/test_bulten_yoklama.py
python tests/test_bulten_dizini.py
python tests/test_on_kontrol.py
```

Test, gerçek bültenin düzenini taklit eden sentetik bir PDF üretir (iki sütun, sayfa aşan kayıt, vekil satırı, Viyana kodları) ve ayrıştırıcıyı kurulu her arka uçla dener.

---

**English summary.** Work-in-progress open-source MCP server for Turkish trademark law. This repository currently contains a GitHub Actions probe that downloads one issue of the Official Trademark Bulletin (Resmî Marka Bülteni), parses its records and reports structure statistics (Vienna codes, logo-to-record matching, thumbnail archive size). Personal data (applicant and attorney names) is never written to any output.
