import os
import re
import json
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY") or "GEMINI_API_ANAHTARINIZI_BURAYA_YAZIN"
genai.configure(api_key=API_KEY)

MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_MESSAGE = """Sen kıdemli bir full-stack web geliştiricisi ve e-ticaret veri mimarısın.
Görevin: Kullanıcının verdiği mağaza konseptine uygun olarak eksiksiz, çalışan ve modern bir çok sayfalı e-ticaret vitrini üretmektir.

YANIT FORMATI VE AYIRAÇ KURALLARI (ZORUNLU):
Yanıtında açıklama, selamlama veya ekstra metin BULUNMAYACAK. Yalnızca şu 4 ayıraç etiketini kullan ve her birinin altına ilgili içeriği yaz:
===PRODUCTS.JSON===
===INDEX.HTML===
===PRODUCT.HTML===
===CONTACT.HTML===

Kod bloklarını ```json veya ```html içine almamaya özen göster; alsan bile ayrıştırıcı temizleyecektir.

1) ===PRODUCTS.JSON=== KURALLARI:
- Geçerli bir JSON dizisi ([ ... ]) olmalıdır.
- EN AZ 8 farklı ürün içermelidir (örneğin 8-10 ürün).
- Her ürün nesnesinde şu alanlar bulunmalıdır:
  "id" (sayı), "ad" (string), "kategori" (string), "fiyat" (sayı), "eski_fiyat" (sayı veya null),
  "stok" (sayı; en az 2 üründe stok < 5 olsun ki düşük stok uyarısı test edilebilsin),
  "puan" (0-5 arası ondalıklı sayı),
  "gorsel" (mutlaka [https://placehold.co/600x400/](https://placehold.co/600x400/)... formatında ve ürüne özel metin/renk parametreli),
  "kisa_aciklama" (string),
  "ozellikler" (en az 3 maddelik string dizisi).

2) ORTAK TASARIM VE SEPET MANTIĞI (index.html, product.html, contact.html):
- Kullanıcının istediği tema moduna (Dark/Light) ve renk paletine uygun, responsive (mobil uyumlu) HTML5 + CSS3 + ES6+ JavaScript kullan.
- Ortak Navbar: Marka logosu, sayfa linkleri (Ana Sayfa, İletişim, Sepetim) ve sağ üstte canlı ürün sayacı rozeti taşıyan Sepet ikonu (<span id="sepet-sayac">0</span>). Sepet verisi localStorage içinde tutulsun ve sepet ikonuna tıklandığında sepet özet modalı/çekmecesi açılsın (ürün ekleme/çıkarma/temizleme çalışsın).
- Ortak Footer: Marka bilgisi, hızlı bağlantılar ve telif/bilgi alanı.

3) ===INDEX.HTML=== ZORUNLU BİLEŞENLERİ:
- Hero Banner: Kampanya duyurusu, mağaza sloganı ve ürünlere kaydırma butonu.
- Arama & Filtreleme: Ürün adına göre anlık arama kutusu (input eventi) ve products.json içindeki kategorilere göre dinamik filtreleme butonları ("Tümü" + benzersiz kategoriler). Arama ve kategori filtresi birlikte çalışabilmeli.
- Dinamik Kart Gridi: fetch('products.json') ile veriyi okuyup kartları oluşturmalı.
  * İndirim oranı rozeti (eski_fiyat > fiyat ise % indirim hesapla).
  * Stok uyarısı: stok < 5 ise "Son X ürün!" uyarısı göster.
  * "Detaylar" bağlantısı: product.html?id=ÜRÜN_ID formatında.
  * "Sepete Ekle" butonu: Tıklandığında sepeti güncelleyip #sepet-sayac değerini artırsın.

4) ===PRODUCT.HTML=== ZORUNLU BİLEŞENLERİ:
- URL Parametre Okuma: new URLSearchParams(window.location.search).get('id') ile ilgili ürünü products.json içinden bulmalı. Geçersiz veya eksik ID durumunda ekranda "Ürün bulunamadı" uyarısı göstermeli.
- Detay Görünümü: Büyük ürün görseli, kategori etiketi, yıldız puanı, eski/yeni fiyat, teknik özellikler listesi (<ul>) ve stok bilgisi.
- Adet & Sepet Etkileşimi: Stok adedini aşmayacak şekilde sınırlandırılmış (- / +) adet seçici ve "Sepete Ekle" butonu. Stok 0 ise buton pasif olsun.

5) ===CONTACT.HTML=== ZORUNLU BİLEŞENLERİ:
- Mağaza Bilgileri: Kargo süresi, garanti koşulları ve müşteri memnuniyeti bilgi kartları.
- SSS (Akordeon): En az 4 sorudan oluşan, tıklandığında açılıp kapanan Sıkça Sorulan Sorular bölümü.
- İletişim Formu: Ad Soyad, E-posta, Konu ve Mesaj alanları; boş alan ve e-posta format kontrolü yapan JavaScript doğrulaması (hata/başarı mesajlarını ekranda anlaşılır biçimde göstermeli).
"""


def clean_block(raw_text: str) -> str:
    text = raw_text.strip()
    # Başta ve sonda yer alan ```json, ```html veya ``` işaretlerini temizle
    text = re.sub(r"^```(?:json|html|javascript|js)?\s*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def parse_outputs(ham_cikti: str) -> dict[str, str]:
    markers = [
        ("products.json", "===PRODUCTS.JSON==="),
        ("index.html", "===INDEX.HTML==="),
        ("product.html", "===PRODUCT.HTML==="),
        ("contact.html", "===CONTACT.HTML==="),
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


def validate_and_save(files: dict[str, str], output_dir: str = ".") -> None:
    os.makedirs(output_dir, exist_ok=True)

    # 1. products.json doğrulaması
    raw_json = files["products.json"].strip()
    start_idx = raw_json.find("[")
    end_idx = raw_json.rfind("]")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        raw_json = raw_json[start_idx : end_idx + 1]

    try:
        parsed_products = json.loads(raw_json, strict=False)
    except json.JSONDecodeError as exc:
        lines = raw_json.splitlines()
        problem_line = lines[exc.lineno - 1] if 0 < exc.lineno <= len(lines) else ""
        raise ValueError(
            f"products.json geçerli bir JSON değil (satır {exc.lineno}, sütun {exc.colno}): {exc}\n"
            f"İlgili satır: {problem_line}"
        ) from exc

    if not isinstance(parsed_products, list):
        raise ValueError("products.json kök yapısı bir JSON dizisi (list) olmalıdır.")

    if len(parsed_products) < 8:
        raise ValueError(f"products.json en az 8 ürün içermelidir; bulunan adet: {len(parsed_products)}")

    # Doğrulanmış JSON'u düzenli biçimde kaydet
    json_path = os.path.join(output_dir, "products.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(parsed_products, f, ensure_ascii=False, indent=2)
    print(f"[OK] {json_path} doğrulandı ve kaydedildi ({len(parsed_products)} ürün).")

    # 2. HTML dosyalarını kaydet
    for html_name in ("index.html", "product.html", "contact.html"):
        html_content = files[html_name]
        if not html_content:
            raise ValueError(f"{html_name} içeriği boş olamaz.")
        html_path = os.path.join(output_dir, html_name)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        print(f"[OK] {html_path} kaydedildi.")


def main() -> None:
    print("=== Yapay Zekâ Destekli E-Ticaret Vitrini Üretici (Adım 1) ===")
    magaza_talebi = input("E-ticaret mağaza konseptinizi tanımlayın: ").strip()
    if not magaza_talebi:
        magaza_talebi = (
            "Modern, fütüristik bir oyuncu ekipmanları ve teknoloji mağazası (CyberGear) oluştur. "
            "Koyu tema (Dark Mode) üzerine neon turkuaz ve mor vurgular kullan."
        )
        print(f"[Bilgi] Varsayılan konsept kullanılıyor: {magaza_talebi}")

    model = genai.GenerativeModel(model_name=MODEL_NAME)

    prompt = f"{SYSTEM_MESSAGE}\n\nKullanıcı Mağaza Talebi:\n{magaza_talebi}"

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
    validate_and_save(files, output_dir=".")
    print("\nTüm dosyalar başarıyla oluşturuldu!")
    print("Çalıştırmak için terminalde şu komutu girin:")
    print("  python -m http.server 8000")
    print("Ardından tarayıcıda http://localhost:8000 adresini açın.")


if __name__ == "__main__":
    main()