import os
import re
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY") or "GEMINI_API_ANAHTARINIZI_BURAYA_YAZIN"
genai.configure(api_key=API_KEY)

MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_MESSAGE = """Sen kıdemli bir full-stack web geliştiricisi ve e-ticaret arayüz mimarısın.
Görevin: 1. adımda üretilen mevcut vitrinin tasarım dilini (renk paleti, font ailesi, navbar ve footer yapısı) koruyarak, kalıcı sepet motoru (app.js), sepet/kupon sayfası (cart.html) ve ödeme/sipariş onayı sayfası (checkout.html) üretmektir.

YANIT FORMATI VE AYIRAÇ KURALLARI (ZORUNLU):
Yanıtında açıklama, selamlama veya ekstra metin BULUNMAYACAK. Yalnızca şu 3 ayıraç etiketini kullan ve her birinin altına ilgili içeriği yaz:
===APP.JS===
===CART.HTML===
===CHECKOUT.HTML===

Kod bloklarını ```javascript veya ```html içine almamaya özen göster; alsan bile ayrıştırıcı temizleyecektir.

1) ===APP.JS=== ZORUNLU İŞLEVLER VE KURALLAR:
- localStorage Anahtarı: Sepet verilerini 'eticaret_sepet' anahtarı altında JSON dizisi olarak sakla ve oku.
  Her eleman şu yapıda olsun: { id, ad, fiyat, gorsel, adet, stok }
- Zorunlu Global Fonksiyonlar (window üzerinden erişilebilir olmalı):
  * sepeteEkle(urun, adet = 1): Ürün sepette varsa adedini artırır (stok sınırını aşmaz), yoksa ekler. 'eticaret_sepet' kaydeder, #sepet-sayac günceller ve sağ üstte 3 saniye görünüp kaybolan Toast bildirimi ("Ürün sepete eklendi!") gösterir.
  * adetDegistir(id, delta): Belirtilen id'li ürünün adedini delta kadar değiştirir (0 veya altına inerse ürünü siler; stok sınırını aşmaz), kaydeder ve #sepet-sayac günceller.
  * urunuSil(id): İlgili ürünü sepetten kaldırır, kaydeder ve #sepet-sayac günceller.
  * sepetiTemizle(): Sepeti boşaltır, kaydeder ve #sepet-sayac günceller.
- Sayfa Yüklendiğinde (DOMContentLoaded):
  * Üst menüdeki #sepet-sayac rozetini sepetteki toplam ürün adedine göre anlık güncelle.
  * Üst menüdeki sepet bağlantılarının cart.html sayfasına yönlenmesini sağla (href="cart.html").
  * Mevcut sayfada (ör. index.html veya product.html) 'Sepete Ekle' butonları varsa, ürün verisiyle birlikte sepeteEkle() fonksiyonunu tetikleyecek şekilde bağla (butonların mevcut tıklama davranışlarıyla çakışmayacak şekilde temiz bir entegrasyon kur).

2) ===CART.HTML=== ZORUNLU BİLEŞENLER:
- Mevcut sitenin renk paleti, font ailesi, ortak navbar ve footer yapısını birebir koru.
- Dinamik Sepet Tablosu: Ürün görseli, adı, birim fiyatı, (- / +) adet kontrolü, satır toplamı ve silme butonu. Sepet boşsa "Sepetiniz şu an boş" mesajı ve "Alışverişe Dön" (index.html) butonu göster.
- İndirim Kuponu Motoru:
  * Kupon kodu girişi ve "Uygula" butonu.
  * 'OGRENCI20' -> ara toplam üzerinden %20 indirim.
  * 'HOSGELDIN100' -> 100 TL sabit indirim (ara toplamın üzerine çıkmayacak şekilde).
  * Geçersiz kod girildiğinde kırmızı uyarı mesajı göster.
- Sipariş Özeti Kartı:
  * Ara Toplam
  * İndirim Tutarı
  * Kargo Ücreti: İndirim sonrası ara toplam 1500 TL üzerindeyse ücretsiz (0 TL), altındaysa 75 TL.
  * KDV (%20): (Ara Toplam - İndirim + Kargo) veya (Ara Toplam - İndirim) üzerinden %20 KDV hesaplamasını net ve tutarlı şekilde göster.
  * Genel Toplam
  * "Ödemeye Geç" butonu ile checkout.html sayfasına yönlendir (kupon/indirim bilgisini de localStorage üzerinden aktarabilsin).

3) ===CHECKOUT.HTML=== ZORUNLU BİLEŞENLER:
- Mevcut sitenin renk paleti, font ailesi, ortak navbar ve footer yapısını birebir koru.
- Teslimat Adresi Formu: Ad Soyad, Telefon (05XX format kontrolü, örn. /^05\d{9}$/), İl/İlçe ve Açık Adres alanları; form gönderiminde alan doğrulamaları yap.
- İnteraktif Sanal Kredi Kartı:
  * Kart Numarası (4'lü gruplar halinde biçimlendirilen ve görsel kartta anlık güncellenen), Kart Sahibi ve Son Kullanma Tarihi (AA/YY) alanları.
  * CVV alanına odaklanıldığında (focus) kartın CSS 3D flip ile arka yüzünün dönmesi, çıkıldığında (blur) ön yüze dönmesi.
- Sipariş Onayı & Takip Kodu:
  * Form ve kart doğrulamaları başarılı olduğunda "Siparişi Onayla" işlemi sepeti temizlesin (sepetiTemizle()), #sepet-sayac'ı 0 yapsın ve rastgele üretilen Sipariş Numarası (ör. #SP-2026-4819) ile sipariş özet fişini ekranda göstersin.
"""


def clean_block(raw_text: str) -> str:
    text = raw_text.strip()
    text = re.sub(r"^```(?:javascript|js|html|css)?\s*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def parse_outputs(ham_cikti: str) -> dict[str, str]:
    markers = [
        ("app.js", "===APP.JS==="),
        ("cart.html", "===CART.HTML==="),
        ("checkout.html", "===CHECKOUT.HTML==="),
    ]

    positions = []
    for filename, marker in markers:
        idx = ham_cikti.find(marker)
        if idx == -1:
            raise ValueError(f"Beklenen ayıraç etiketi bulunamadı: {marker}")
        positions.append((idx, len(marker), filename, marker))

    positions.sort(key=lambda x: x[0])

    extracted: dict[str, str] = {}
    for i, (start_idx, marker_len, filename, _) in enumerate(positions):
        content_start = start_idx + marker_len
        content_end = positions[i + 1][0] if i + 1 < len(positions) else len(ham_cikti)
        extracted[filename] = clean_block(ham_cikti[content_start:content_end])

    return extracted


def build_design_context(work_dir: str = ".") -> str:
    context_parts = []
    for fname in ("index.html", "product.html", "contact.html"):
        fpath = os.path.join(work_dir, fname)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()
            # Bağlamı çok şişirmeden head, navbar ve footer kısımlarını öne çıkar
            head_match = re.search(r"<head.*?>.*?</head>", content, flags=re.DOTALL | re.IGNORECASE)
            nav_match = re.search(r"<nav.*?>.*?</nav>", content, flags=re.DOTALL | re.IGNORECASE)
            footer_match = re.search(r"<footer.*?>.*?</footer>", content, flags=re.DOTALL | re.IGNORECASE)

            snippet = []
            if head_match:
                snippet.append(head_match.group(0))
            if nav_match:
                snippet.append(nav_match.group(0))
            if footer_match:
                snippet.append(footer_match.group(0))

            chosen = "\n".join(snippet) if snippet else content[:3500]
            context_parts.append(f"--- {fname} TASARIM BAĞLAMI ---\n{chosen}")

    return "\n\n".join(context_parts)


def attach_app_js_to_existing_pages(work_dir: str = ".") -> None:
    onceki_sayfalar = ["index.html", "product.html", "contact.html"]
    for sayfa in onceki_sayfalar:
        fpath = os.path.join(work_dir, sayfa)
        if not os.path.exists(fpath):
            print(f"[Uyarı] {fpath} bulunamadı, atlandı.")
            continue

        with open(fpath, "r", encoding="utf-8") as f:
            icerik = f.read()

        if "app.js" not in icerik:
            if "</body>" in icerik:
                icerik = icerik.replace("</body>", '  <script src="app.js"></script>\n</body>', 1)
            else:
                icerik += '\n<script src="app.js"></script>\n'

            with open(fpath, "w", encoding="utf-8") as f:
                f.write(icerik)
            print(f"[OK] {sayfa} dosyasına app.js bağlandı.")
        else:
            print(f"[Bilgi] {sayfa} dosyasında app.js zaten mevcut.")


def main() -> None:
    work_dir = "."
    print("=== Yapay Zekâ Destekli E-Ticaret Sepet ve Ödeme Akışı Üretici (Adım 2) ===")

    design_context = build_design_context(work_dir)
    if not design_context.strip():
        print("[Uyarı] 1. adıma ait HTML dosyaları bulunamadı; genel tasarım bağlamı ile devam ediliyor.")

    ek_not = input("Varsa ek tasarım veya mağaza notu girin (boş bırakabilirsiniz): ").strip()

    model = genai.GenerativeModel(model_name=MODEL_NAME)

    prompt = (
        f"{SYSTEM_MESSAGE}\n\n"
        f"1. Adımda Oluşturulan Mevcut Vitrin Tasarım Bağlamı:\n{design_context}\n\n"
        f"Ek Kullanıcı Notu:\n{ek_not or 'Mevcut vitrin tasarımını birebir koru.'}"
    )

    print("[*] Gemini API'ye istek gönderiliyor...")
    response = model.generate_content(
        prompt,
        generation_config={
            "temperature": 0.4,
            "max_output_tokens": 16000,
        },
    )

    ham_cikti = getattr(response, "text", None) or ""
    if not ham_cikti.strip():
        raise RuntimeError("Gemini API boş yanıt döndürdü.")

    files = parse_outputs(ham_cikti)

    for fname, content in files.items():
        if not content:
            raise ValueError(f"{fname} içeriği boş olamaz.")
        out_path = os.path.join(work_dir, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[OK] {out_path} kaydedildi.")

    attach_app_js_to_existing_pages(work_dir)

    print("\n2. adım dosyaları hazırlandı!")
    print("Test için aynı klasörde yerel sunucuyu başlatın:")
    print("  python -m http.server 8000")
    print("Ardından http://localhost:8000 adresini açın.")


if __name__ == "__main__":
    main()