# 🏡 Emlak Avcısı Pro (Real Estate Hunter)

**Emlak Avcısı Pro**, emlak sitelerindeki ilanları belirlediğiniz kriterlere göre tarayan, detaylı veri analizi yapan ve sonuçları görsel bir arayüzde sunan yapay zeka destekli bir otomasyon aracıdır.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-red)
![SeleniumBase](https://img.shields.io/badge/Bot-SeleniumBase-green)

## 🚀 Özellikler

- **On-Demand (İstek Üzerine) Tarama:** Linki yapıştırın, bot anlık olarak çalışsın.
- **Akıllı Veri Madenciliği:**
  - İlan Başlığı, Fiyatı, Metrekare, Oda Sayısı
  - İlan Açıklaması (Metin olarak)
  - Tüm Teknik Özellikler (Cephe, Isıtma, Kat vb.)
- **Görsel Arşivleme:**
  - İlanın ilk görünümünün ekran görüntüsü.
  - **Otomatik Harita Zoom:** Harita sekmesine girer, uydu moduna geçer ve evi zoom yaparak kaydeder.
- **Veri Temizliği:** Fiyat ve açıklama metinlerindeki gereksiz etiketleri temizler.
- **Modern Arayüz:** Streamlit ile geliştirilmiş, filtreleme ve silme özellikli kontrol paneli.
- **SQLite Veritabanı:** Veriler yerel bir SQL veritabanında güvenle saklanır.

## 🛠️ Kurulum

1. **Projeyi Klonlayın:**
   ```bash
   git clone [https://github.com/KULLANICI_ADINIZ/emlak-avcisi-pro.git](https://github.com/KULLANICI_ADINIZ/emlak-avcisi-pro.git)
   cd emlak-avcisi-pro


   Gerekli Kütüphaneleri Yükleyin:
   pip install -r requirements.txt

   Tarayıcı Kurulumu: Proje varsayılan olarak Brave Browser kullanacak şekilde yapılandırılmıştır. scraper.py dosyasındaki BRAVE_PATH yolunu kendi bilgisayarınıza göre düzenleyebilir veya Chrome kullanmak için binary_location parametresini kaldırabilirsiniz.

SeleniumBase sürücülerini yüklemek için:
sbase install


Terminali açın ve uygulamayı başlatın:
streamlit run app.py


Açılan tarayıcı penceresinde sol menüye Sahibinden.com'dan filtrelediğiniz arama linkini yapıştırın.

"Analizi Başlat" butonuna basın.

Proje yapısı
EmlakAvcisiPro/
├── app.py           # Streamlit Arayüz Kodu
├── scraper.py       # SeleniumBase Bot Motoru
├── database.py      # Veritabanı Bağlantı Modülü
├── requirements.txt # Kütüphane Listesi
└── screenshots/     # Çekilen fotoğraflar (Otomatik oluşur)


Yasal Uyarı!
Bu proje tamamen eğitim amaçlıdır. Web scraping işlemleri hedef sitenin kullanım koşullarına (ToS) aykırı olabilir. Oluşabilecek IP engellemeleri veya yasal sorumluluklardan kullanıcı sorumludur. Lütfen etik kurallar çerçevesinde kullanınız.