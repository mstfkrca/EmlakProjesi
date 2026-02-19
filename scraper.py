"""
scraper.py — Ana Tarama Motoru

Önemli değişiklikler (v2):
- Tüm config .env dosyasından okunuyor (BRAVE_PATH, proxy, bekleme süreleri)
- botu_calistir() artık bir GENERATOR fonksiyon:
    for log in botu_calistir(link): st.write(log)
- Fiyat değişim takibi: var olan ilan yeniden ziyaret edilir, fiyat değiştiyse güncellenir
- E-mail bildirimleri: yeni ilan + fiyat değişimi + özet
"""

from seleniumbase import SB
from bs4 import BeautifulSoup
import sqlite3
import time
import random
import os
from dotenv import load_dotenv

from database import init_db, fiyat_guncelle
from notifier import bildir_yeni_ilan, bildir_fiyat_degisimi, bildir_ozet

# --- CONFIG (.env'den yükle) ---
load_dotenv()

BASE_DIR        = os.path.dirname(os.path.abspath(__file__))
SCREENSHOT_DIR  = os.path.join(BASE_DIR, "screenshots")

BRAVE_PATH      = os.getenv("BRAVE_PATH", r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
MAX_SAYFA       = int(os.getenv("MAX_SAYFA_LIMITI", 50))
BEKLEME_MIN     = float(os.getenv("ILAN_BEKLEME_MIN", 4))
BEKLEME_MAX     = float(os.getenv("ILAN_BEKLEME_MAX", 6))
SAYFA_BEK_MIN   = float(os.getenv("SAYFA_BEKLEME_MIN", 3))
SAYFA_BEK_MAX   = float(os.getenv("SAYFA_BEKLEME_MAX", 5))


if not os.path.exists(SCREENSHOT_DIR):
    os.makedirs(SCREENSHOT_DIR)

# --- YARDIMCI ---
def random_sleep(min_s: float, max_s: float):
    time.sleep(random.uniform(min_s, max_s))



def veritabanina_ekle(data: dict) -> bool:
    """Yeni ilan ekler. Başarılıysa True döner."""
    if not os.path.exists("emlak.db"):
        init_db()

    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    eklendi = False

    try:
        cursor.execute("""
            INSERT INTO ilanlar 
                (ilan_no, baslik, fiyat, link, resim_yolu, aciklama, ozellikler, m2, oda_sayisi)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["ilan_no"], data["baslik"], data["fiyat"], data["link"],
            data["resim_yolu"], data["aciklama"], data["ozellikler"],
            data["m2"], data["oda_sayisi"]
        ))
        conn.commit()
        eklendi = True
    except sqlite3.IntegrityError:
        pass  # Zaten var, normal
    except Exception as e:
        print(f"❌ DB Yazma Hatası: {e}")
    finally:
        conn.close()

    return eklendi


def _ilan_veritabaninda_mi(ilan_id: str) -> bool:
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM ilanlar WHERE ilan_no = ?", (ilan_id,))
    var = cursor.fetchone() is not None
    conn.close()
    return var


def _ilan_linkini_getir(ilan_no: str) -> str | None:
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    cursor.execute("SELECT link FROM ilanlar WHERE ilan_no = ?", (ilan_no,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


# =============================================================
#  ANA FONKSİYON (GENERATOR)
#  Kullanım:
#      for mesaj in botu_calistir(link, limit=100):
#          print(mesaj)  # veya st.write(mesaj)
# =============================================================
def botu_calistir(hedef_link: str, limit: int = 9999):
    """
    Sahibinden.com'u tarar. Her önemli adımda log mesajı yield eder.
    Tarama bitince son özet mesajını yield eder.
    """
    yield f"🚀 Bot başlatılıyor... Hedef: {hedef_link}"

    toplam_yeni        = 0
    toplam_guncellenen = 0
    su_anki_sayfa      = 1

    try:
        sb_kwargs = dict(uc=True, test=True, ad_block_on=True, binary_location=BRAVE_PATH)

        with SB(**sb_kwargs) as sb:
            try: sb.maximize_window()
            except: pass

            # ---- SAYFALAMA DÖNGÜSÜ ----
            while su_anki_sayfa <= MAX_SAYFA:
                offset = (su_anki_sayfa - 1) * 20
                
                if offset > 0:
                    sep = "&" if "?" in hedef_link else "?"
                    guncel_link = f"{hedef_link}{sep}pagingOffset={offset}"
                else:
                    guncel_link = hedef_link

                yield f"📄 Sayfa {su_anki_sayfa} taranıyor (offset={offset})..."
                sb.open(guncel_link)
                random_sleep(5, 7)

                soup = BeautifulSoup(sb.get_page_source(), "html.parser")
                main_table = soup.find("table", {"id": "searchResultsTable"})

                if not main_table:
                    satirlar = soup.find_all("div", {"class": "searchResultsItem"})
                    if not satirlar:
                        yield "🔚 Bu sayfada ilan bulunamadı, tarama tamamlandı."
                        break
                else:
                    satirlar = main_table.find("tbody").find_all("tr")

                # Reklam satırlarını filtrele
                satirlar = [
                    s for s in satirlar
                    if "nativeAd" not in s.get("class", [])
                    and "searchResultsPromoSuper" not in s.get("class", [])
                ]

                yield f"🔍 Bu sayfada {len(satirlar)} geçerli ilan var."

                if not satirlar:
                    break

                for index, satir in enumerate(satirlar):
                    # Limit kontrolü
                    if toplam_yeni >= limit:
                        yield f"🛑 İlan limitine ({limit}) ulaşıldı."
                        bildir_ozet(toplam_yeni, toplam_guncellenen, su_anki_sayfa)
                        return

                    # İlan ID ve link
                    ilan_id  = satir.get("data-id")
                    link_elem = satir.find("a", class_="classifiedTitle")
                    if not ilan_id and link_elem:
                        href = link_elem.get("href", "")
                        if "-" in href:
                            ilan_id = href.split("-")[-1].replace("/detay", "")
                    if not ilan_id or not link_elem:
                        continue

                    raw_link  = link_elem.get("href")
                    full_link = ("https://www.sahibinden.com" + raw_link
                                 if raw_link.startswith("/") else raw_link)
                    baslik    = link_elem.text.strip()

                    zaten_var = _ilan_veritabaninda_mi(ilan_id)

                    # --- FİYAT GÜNCELLEME (MEVCUT İLAN) ---
                    if zaten_var:
                        # İlana girip güncel fiyatı kontrol et
                        try:
                            sb.open(full_link)
                            random_sleep(3, 5)
                            detay_soup = BeautifulSoup(sb.get_page_source(), "html.parser")
                            fiyat = _fiyat_cek(detay_soup)
                            
                            sonuc = fiyat_guncelle(ilan_id, fiyat)
                            if sonuc["degisti"]:
                                toplam_guncellenen += 1
                                yield (f"💸 Fiyat değişti! {baslik[:40]}... "
                                       f"{sonuc['eski_fiyat']} → {fiyat}")
                                bildir_fiyat_degisimi(
                                    ilan_id, baslik,
                                    sonuc["eski_fiyat"], fiyat, full_link
                                )
                        except Exception as e:
                            yield f"⚠️ Fiyat güncellenemedi ({ilan_id}): {e}"
                        continue

                    # --- YENİ İLAN ---
                    yield f"✨ Yeni ilan inceleniyor: {baslik[:50]}..."

                    # Her 5 ilanda cookie temizle (login duvarı önlemi)
                    if index > 0 and index % 5 == 0:
                        sb.delete_all_cookies()
                        random_sleep(1, 2)


                    try:
                        sb.open(full_link)
                        random_sleep(BEKLEME_MIN, BEKLEME_MAX)

                        # Login duvarı kontrolü
                        if "giris" in sb.get_current_url() or "login" in sb.get_current_url():
                            yield "🚧 Login duvarı tespit edildi, çerez siliniyor..."
                            sb.delete_all_cookies()
                            random_sleep(5, 8)
                            sb.open(full_link)
                            random_sleep(BEKLEME_MIN, BEKLEME_MAX)
                            if "giris" in sb.get_current_url():
                                yield f"❌ Engel aşılamadı, ilan atlandı: {ilan_id}"
                                continue

                        # Klasör oluştur
                        ilan_klasoru = os.path.join(SCREENSHOT_DIR, ilan_id)
                        os.makedirs(ilan_klasoru, exist_ok=True)

                        # Ekran görüntüsü (giriş)
                        sb.save_screenshot(os.path.join(ilan_klasoru, "1_giris.png"))
                        detay_soup = BeautifulSoup(sb.get_page_source(), "html.parser")

                        # Veri çekimi
                        fiyat        = _fiyat_cek(detay_soup)
                        aciklama     = _aciklama_cek(detay_soup)
                        ozellikler, m2, oda = _ozellikler_cek(detay_soup)

                        # Harita ekran görüntüsü
                        _harita_screenshot(sb, ilan_klasoru)

                        # Kayıt
                        veri = {
                            "ilan_no"    : ilan_id,
                            "baslik"     : baslik,
                            "fiyat"      : fiyat,
                            "link"       : full_link,
                            "resim_yolu" : f"{ilan_id}/1_giris.png",
                            "aciklama"   : aciklama,
                            "ozellikler" : ozellikler,
                            "m2"         : m2,
                            "oda_sayisi" : oda
                        }
                        if veritabanina_ekle(veri):
                            toplam_yeni += 1
                            bildir_yeni_ilan(veri)
                            yield f"💾 Kaydedildi ({toplam_yeni}): {baslik[:50]}"
                        
                        random_sleep(2, 4)

                    except Exception as e:
                        yield f"❌ Satır hatası ({ilan_id}): {e}"
                        continue

                yield f"✅ Sayfa {su_anki_sayfa} tamamlandı."
                su_anki_sayfa += 1
                sb.delete_all_cookies()
                random_sleep(SAYFA_BEK_MIN, SAYFA_BEK_MAX)

    except Exception as genel_hata:
        yield f"🔥 KRİTİK HATA: {genel_hata}"
        return

    ozet = (f"🏁 Tarama Tamamlandı | "
            f"Yeni: {toplam_yeni} | "
            f"Güncellenen: {toplam_guncellenen} | "
            f"Sayfa: {su_anki_sayfa - 1}")
    yield ozet
    bildir_ozet(toplam_yeni, toplam_guncellenen, su_anki_sayfa - 1)


# =============================================================
#  YARDIMCI VERİ ÇIKARICI FONKSİYONLAR
# =============================================================
def _fiyat_cek(soup: BeautifulSoup) -> str:
    fiyat = "Fiyat Yok"
    ham   = ""
    kutu  = soup.find("div", class_="classifiedInfo")
    cont  = soup.find("div", class_="classified-price-container")
    if kutu and kutu.find("h3"):
        ham = kutu.find("h3").text.strip()
    elif cont:
        ham = cont.text.strip()
    if ham:
        fiyat = ham.split("Fiyat Tarihçesi")[0].split("\n")[0].strip()
    return fiyat


def _aciklama_cek(soup: BeautifulSoup) -> str:
    div = soup.find("div", {"id": "classifiedDescription"})
    return div.text.strip() if div else "Açıklama bulunamadı."


def _ozellikler_cek(soup: BeautifulSoup) -> tuple[str, str, str]:
    """(ozellikler_text, m2, oda_sayisi) döndürür."""
    ozellik_listesi = []
    m2  = "-"
    oda = "-"
    info_ul = soup.find("ul", class_="classifiedInfoList")
    if info_ul:
        for li in info_ul.find_all("li"):
            etiket = li.find("strong").text.strip() if li.find("strong") else ""
            deger  = li.find("span").text.strip()   if li.find("span")   else ""
            ozellik_listesi.append(f"{etiket}: {deger}")
            if "m² (Brüt)" in etiket: m2  = deger
            if "Oda Sayısı" in etiket: oda = deger
    return " | ".join(ozellik_listesi), m2, oda


def _harita_screenshot(sb, ilan_klasoru: str):
    """Harita sekmesine geçip ekran görüntüsü alır. Hata varsa sessizce geçer."""
    try:
        sb.execute_script("window.scrollBy(0, 400);")
        random_sleep(1, 2)
        sb.click('//a[contains(text(), "Konumu ve Sokak")]', timeout=5)
        random_sleep(2, 3)
        sb.scroll_to("#classifiedProperties")
        sb.click('a[href="#uydu"]', timeout=5)
        random_sleep(3, 4)
        try:
            zoom_btn = 'a[href="#zoomIn"]'
            sb.click(zoom_btn, timeout=3); random_sleep(1, 1.5)
            sb.click(zoom_btn, timeout=3); random_sleep(4, 5)
        except: pass
        sb.save_screenshot(os.path.join(ilan_klasoru, "2_harita.png"))
    except Exception:
        pass