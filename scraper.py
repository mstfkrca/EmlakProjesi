from seleniumbase import SB
from bs4 import BeautifulSoup
import sqlite3
import time
import random
import os

# --- AYARLAR ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCREENSHOT_DIR = os.path.join(BASE_DIR, "screenshots")

if not os.path.exists(SCREENSHOT_DIR):
    os.makedirs(SCREENSHOT_DIR)

# --- YARDIMCI FONKSİYONLAR ---
def random_sleep(min_s, max_s):
    time.sleep(random.uniform(min_s, max_s))

def veritabanina_ekle(data):
    if not os.path.exists("emlak.db"):
        import database
        database.init_db()

    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    durum = False
    
    try:
        cursor.execute("""
            INSERT INTO ilanlar (ilan_no, baslik, fiyat, link, resim_yolu, aciklama, ozellikler, m2, oda_sayisi) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["ilan_no"], data["baslik"], data["fiyat"], data["link"], 
            data["resim_yolu"], data["aciklama"], data["ozellikler"], 
            data["m2"], data["oda_sayisi"]
        ))
        conn.commit()
        print(f"💾 DB Kayıt Başarılı: {data['ilan_no']}")
        durum = True
    except sqlite3.IntegrityError:
        print(f"⚠️ Bu ilan zaten veritabanında var: {data['ilan_no']}")
        durum = False
    except Exception as e:
        print(f"❌ DB Yazma Hatası: {e}")
        durum = False
    finally:
        conn.close()
    
    return durum

def botu_calistir(hedef_link):
    print(f"\n🚀 Bot başlatılıyor... Hedef: {hedef_link}")
    
    # BRAVE YOLU 
    BRAVE_PATH = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    
    rapor_mesaji = "İşlem Başladı..."
    yeni_ilan_sayisi = 0

    try:
        with SB(uc=True, test=True, ad_block_on=True, binary_location=BRAVE_PATH) as sb:
            try: sb.maximize_window()
            except: pass

            print("🌍 Liste sayfası açılıyor...")
            sb.open(hedef_link)
            random_sleep(5, 7)

            # HTML Analizi
            soup = BeautifulSoup(sb.get_page_source(), "html.parser")
            main_table = soup.find("table", {"id": "searchResultsTable"})
            
            if not main_table:
                 satirlar = soup.find_all("div", {"class": "searchResultsItem"})
                 if not satirlar: return "❌ İlan listesi bulunamadı. Bot engellenmiş veya sayfa yapısı farklı olabilir."
            else:
                 satirlar = main_table.find("tbody").find_all("tr")

            print(f"📄 Sayfada {len(satirlar)} ilan bulundu inceleniyor...")

            for index, satir in enumerate(satirlar):
                # Reklamları atla
                if "nativeAd" in satir.get("class", []) or "searchResultsPromoSuper" in satir.get("class", []):
                    continue
                
                try:
                    # ID ve Link Alma
                    ilan_id = satir.get("data-id")
                    link_elem = satir.find("a", class_="classifiedTitle")
                    
                    if not ilan_id:
                         if link_elem and "-" in link_elem.get("href"):
                             ilan_id = link_elem.get("href").split("-")[-1].replace("/detay", "")
                    
                    if not ilan_id or not link_elem: continue

                    # DB Kontrolü (Hız için)
                    conn = sqlite3.connect("emlak.db")
                    cursor = conn.cursor()
                    cursor.execute("SELECT id FROM ilanlar WHERE ilan_no = ?", (ilan_id,))
                    var_mi = cursor.fetchone()
                    conn.close()

                    if var_mi:
                        print(f"⏭️ Pas geçiliyor (Zaten var): {ilan_id}")
                        continue

                    # --- İLANA GİRİŞ ---
                    raw_link = link_elem.get("href")
                    full_link = "https://www.sahibinden.com" + raw_link if raw_link.startswith("/") else raw_link
                    baslik = link_elem.text.strip()
                    
                    print(f"✨ İnceleniyor: {baslik}")
                    sb.open(full_link)
                    random_sleep(4, 6) # Sayfa yüklenmesi için bekle

                    # Klasör Oluştur
                    ilan_klasoru = os.path.join(SCREENSHOT_DIR, ilan_id)
                    if not os.path.exists(ilan_klasoru): os.makedirs(ilan_klasoru)
                    
                    # 1. Giriş SS
                    sb.save_screenshot(os.path.join(ilan_klasoru, "1_giris.png"))
                    
                    # HTML Parse Et
                    detay_soup = BeautifulSoup(sb.get_page_source(), "html.parser")

                    # --- AGRESİF FİYAT TEMİZLİĞİ ---
                    fiyat = "Fiyat Yok"
                    ham_fiyat = ""
                    
                    # Önce veriyi alalım
                    fiyat_kutu = detay_soup.find("div", class_="classifiedInfo")
                    fiyat_container = detay_soup.find("div", class_="classified-price-container")

                    if fiyat_kutu and fiyat_kutu.find("h3"):
                         ham_fiyat = fiyat_kutu.find("h3").text.strip()
                    elif fiyat_container:
                        ham_fiyat = fiyat_container.text.strip()
                    
                    print(f"--- FİYAT ANALİZİ ---")
                    print(f"Ham Veri: {ham_fiyat}") 

                    # Temizlik Operasyonu
                    if ham_fiyat:
                        # 1. "Fiyat Tarihçesi" kelimesinden böl
                        temiz_fiyat = ham_fiyat.split("Fiyat Tarihçesi")[0]
                        
                        # 2. Alt satıra geçmiş yazıları temizle (\n ile böl)
                        temiz_fiyat = temiz_fiyat.split("\n")[0]
                        
                        # 3. Baştaki sondaki boşlukları sil
                        fiyat = temiz_fiyat.strip()
                    
                    print(f"Temiz Veri: {fiyat}")
                    print(f"---------------------")

                    # Açıklama
                    aciklama_div = detay_soup.find("div", {"id": "classifiedDescription"})
                    aciklama_metni = aciklama_div.text.strip() if aciklama_div else "Açıklama bulunamadı."
                    
                    # Özellikler
                    ozellik_listesi = []
                    m2_bilgisi = "-"
                    oda_bilgisi = "-"
                    
                    info_ul = detay_soup.find("ul", class_="classifiedInfoList")
                    if info_ul:
                        li_items = info_ul.find_all("li")
                        for li in li_items:
                            etiket = li.find("strong").text.strip() if li.find("strong") else ""
                            deger = li.find("span").text.strip() if li.find("span") else ""
                            
                            ozellik_listesi.append(f"{etiket}: {deger}")
                            
                            if "m² (Brüt)" in etiket: m2_bilgisi = deger
                            if "Oda Sayısı" in etiket: oda_bilgisi = deger

                    ozellikler_text = " | ".join(ozellik_listesi)

                    # --- HARİTA ---
                    print("🗺️ Harita işlemi deneniyor...")
                    try:
                        sb.execute_script("window.scrollBy(0, 400);")
                        random_sleep(1, 2)
                        sb.click('//a[contains(text(), "Konumu ve Sokak")]', timeout=5)
                        random_sleep(2, 3)
                        sb.scroll_to("#classifiedProperties")
                        sb.click('a[href="#uydu"]', timeout=5)
                        random_sleep(3, 4) 
                        zoom_btn = 'a[href="#zoomIn"]'
                        try:
                            sb.click(zoom_btn, timeout=3); random_sleep(1, 1.5)
                            sb.click(zoom_btn, timeout=3); random_sleep(4, 5) 
                        except:
                            print("⚠️ Zoom butonuna tıklanamadı.")
                        sb.save_screenshot(os.path.join(ilan_klasoru, "2_harita.png"))
                        print("✅ Harita fotosu alındı.")
                    except Exception as harita_err:
                        print(f"⚠️ Harita hatası: {harita_err}")

                    # Veritabanı Paketi
                    veri_paketi = {
                        "ilan_no": ilan_id,
                        "baslik": baslik,
                        "fiyat": fiyat,
                        "link": full_link,
                        "resim_yolu": f"{ilan_id}/1_giris.png",
                        "aciklama": aciklama_metni,
                        "ozellikler": ozellikler_text,
                        "m2": m2_bilgisi,
                        "oda_sayisi": oda_bilgisi
                    }

                    basarili = veritabanina_ekle(veri_paketi)
                    if basarili: yeni_ilan_sayisi += 1
                    
                    random_sleep(3, 5)

                except Exception as e:
                    print(f"❌ Satır hatası: {e}")
                    continue
            
            rapor_mesaji = f"✅ Tarama Tamamlandı. {yeni_ilan_sayisi} yeni ilan veritabanına eklendi."

    except Exception as genel_hata:
        print(f"🔥 KRİTİK HATA: {genel_hata}")
        rapor_mesaji = f"❌ Hata oluştu: {str(genel_hata)}"

    return rapor_mesaji