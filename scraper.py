from seleniumbase import SB
from bs4 import BeautifulSoup
import sqlite3
import time
import random
import os

# --- AYARLAR ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCREENSHOT_DIR = os.path.join(BASE_DIR, "screenshots")

# Kaç sayfa gezsin? (Sayfalama limiti)
MAX_SAYFA_LIMITI = 50  # Gerekirse artır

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
        print(f"⏭️ Pas geçiliyor (Zaten var): {data['ilan_no']}")
        durum = False
    except Exception as e:
        print(f"❌ DB Yazma Hatası: {e}")
        durum = False
    finally:
        conn.close()
    
    return durum

def botu_calistir(hedef_link, limit=9999): # Varsayılan limit 50 ilan
    print(f"\n🚀 Bot başlatılıyor... Hedef: {hedef_link} (İlan Limiti: {limit})")
    
    # BRAVE YOLU 
    BRAVE_PATH = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    
    rapor_mesaji = "İşlem Başladı..."
    toplam_yeni_ilan = 0
    su_anki_sayfa = 1

    try:
        with SB(uc=True, test=True, ad_block_on=True, binary_location=BRAVE_PATH) as sb:
            try: sb.maximize_window()
            except: pass

            # --- SAYFALAMA DÖNGÜSÜ ---
            while su_anki_sayfa <= MAX_SAYFA_LIMITI:
                
                # --- URL HESAPLAMA (MATEMATİKSEL PAGINATION) ---
                # Butona tıklamak yerine direkt URL'yi değiştiriyoruz.
                # Sayfa 1: Offset 0, Sayfa 2: Offset 20, Sayfa 3: Offset 40...
                offset = (su_anki_sayfa - 1) * 20
                
                guncel_link = hedef_link
                if offset > 0:
                    # Linkte zaten ? varsa & ile ekle, yoksa ? ile ekle
                    if "?" in hedef_link:
                        guncel_link = f"{hedef_link}&pagingOffset={offset}"
                    else:
                        guncel_link = f"{hedef_link}?pagingOffset={offset}"

                print(f"\n📄 --- SAYFA {su_anki_sayfa} TARANIYOR --- (Offset: {offset})")
                print(f"🌍 Gidiliyor: {guncel_link}")
                
                # Sayfaya git
                sb.open(guncel_link)
                random_sleep(5, 7)

                # HTML Analizi
                soup = BeautifulSoup(sb.get_page_source(), "html.parser")
                main_table = soup.find("table", {"id": "searchResultsTable"})
                
                if not main_table:
                     satirlar = soup.find_all("div", {"class": "searchResultsItem"})
                     if not satirlar: 
                         print("❌ Bu sayfada ilan bulunamadı veya liste bitti.")
                         break
                else:
                     satirlar = main_table.find("tbody").find_all("tr")

                print(f"🔍 Bu sayfada {len(satirlar)} ilan var.")
                
                # Eğer sayfada hiç ilan yoksa döngüyü kır
                if len(satirlar) == 0:
                    break

                for index, satir in enumerate(satirlar):
                    # Limit kontrolü
                    if toplam_yeni_ilan >= limit:
                        print(f"🛑 İstenen ilan limitine ({limit}) ulaşıldı.")
                        return f"✅ Tarama Bitti. {toplam_yeni_ilan} ilan kaydedildi."

                    if "nativeAd" in satir.get("class", []) or "searchResultsPromoSuper" in satir.get("class", []):
                        continue
                    
                    try:
                        ilan_id = satir.get("data-id")
                        link_elem = satir.find("a", class_="classifiedTitle")
                        
                        if not ilan_id:
                             if link_elem and "-" in link_elem.get("href"):
                                 ilan_id = link_elem.get("href").split("-")[-1].replace("/detay", "")
                        
                        if not ilan_id or not link_elem: continue

                        # DB Kontrolü (İlana girmeden önce bak)
                        conn = sqlite3.connect("emlak.db")
                        cursor = conn.cursor()
                        cursor.execute("SELECT id FROM ilanlar WHERE ilan_no = ?", (ilan_id,))
                        var_mi = cursor.fetchone()
                        conn.close()

                        if var_mi:
                            print(f"⏭️ Pas geçiliyor (Zaten var): {ilan_id}")
                            continue

                        # --- LOGİN DUVARI ÖNLEMİ ---
                        # Her 5 ilanda bir temizlik
                        if index > 0 and index % 5 == 0:
                            sb.delete_all_cookies()
                            random_sleep(1, 2)

                        # --- İLANA GİRİŞ ---
                        raw_link = link_elem.get("href")
                        full_link = "https://www.sahibinden.com" + raw_link if raw_link.startswith("/") else raw_link
                        baslik = link_elem.text.strip()
                        
                        print(f"✨ İnceleniyor: {baslik}")
                        sb.open(full_link)
                        random_sleep(4, 6)

                        # Duvar Kontrolü
                        if "giris" in sb.get_current_url() or "login" in sb.get_current_url():
                            print("🚧 Login duvarı! Çerez silip tekrar deneniyor...")
                            sb.delete_all_cookies()
                            random_sleep(5, 8)
                            sb.open(full_link)
                            random_sleep(4, 6)
                            if "giris" in sb.get_current_url():
                                print("❌ Engel aşılamadı, atlanıyor.")
                                continue

                        # Klasör
                        ilan_klasoru = os.path.join(SCREENSHOT_DIR, ilan_id)
                        if not os.path.exists(ilan_klasoru): os.makedirs(ilan_klasoru)
                        
                        # SS ve Veri Çekme
                        sb.save_screenshot(os.path.join(ilan_klasoru, "1_giris.png"))
                        detay_soup = BeautifulSoup(sb.get_page_source(), "html.parser")

                        # Fiyat
                        fiyat = "Fiyat Yok"
                        ham_fiyat = ""
                        fiyat_kutu = detay_soup.find("div", class_="classifiedInfo")
                        fiyat_container = detay_soup.find("div", class_="classified-price-container")
                        if fiyat_kutu and fiyat_kutu.find("h3"): ham_fiyat = fiyat_kutu.find("h3").text.strip()
                        elif fiyat_container: ham_fiyat = fiyat_container.text.strip()
                        
                        if ham_fiyat:
                            temiz_fiyat = ham_fiyat.split("Fiyat Tarihçesi")[0].split("\n")[0]
                            fiyat = temiz_fiyat.strip()

                        # Detaylar
                        aciklama_div = detay_soup.find("div", {"id": "classifiedDescription"})
                        aciklama_metni = aciklama_div.text.strip() if aciklama_div else "Açıklama bulunamadı."
                        
                        ozellik_listesi = []
                        m2_bilgisi = "-"
                        oda_bilgisi = "-"
                        info_ul = detay_soup.find("ul", class_="classifiedInfoList")
                        if info_ul:
                            for li in info_ul.find_all("li"):
                                etiket = li.find("strong").text.strip() if li.find("strong") else ""
                                deger = li.find("span").text.strip() if li.find("span") else ""
                                ozellik_listesi.append(f"{etiket}: {deger}")
                                if "m² (Brüt)" in etiket: m2_bilgisi = deger
                                if "Oda Sayısı" in etiket: oda_bilgisi = deger
                        ozellikler_text = " | ".join(ozellik_listesi)

                        # Harita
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
                            except: pass
                            sb.save_screenshot(os.path.join(ilan_klasoru, "2_harita.png"))
                        except: pass

                        # Kayıt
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
                        if basarili: toplam_yeni_ilan += 1
                        random_sleep(2, 4)

                    except Exception as e:
                        print(f"❌ Satır hatası: {e}")
                        continue
                
                # --- SAYFA SONU ---
                # Artık "Sonraki" butonuna basmaya veya geri dönmeye gerek yok.
                # Döngü başa dönünce URL değişecek ve direkt yeni sayfaya gidecek.
                print(f"✅ Sayfa {su_anki_sayfa} tamamlandı.")
                su_anki_sayfa += 1
                
                # Anti-Bot: Sayfa geçişlerinde çerezleri temizle
                sb.delete_all_cookies()
                random_sleep(3, 5)
            
            rapor_mesaji = f"✅ Tarama Tamamlandı. Toplam {toplam_yeni_ilan} yeni ilan kaydedildi."

    except Exception as genel_hata:
        print(f"🔥 KRİTİK HATA: {genel_hata}")
        rapor_mesaji = f"❌ Hata oluştu: {str(genel_hata)}"

    return rapor_mesaji