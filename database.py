import sqlite3

def init_db():
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ilanlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ilan_no TEXT UNIQUE,
            baslik TEXT,
            fiyat TEXT,
            link TEXT,
            resim_yolu TEXT,
            aciklama TEXT,
            ozellikler TEXT,
            m2 TEXT,
            oda_sayisi TEXT,
            tarih DATETIME DEFAULT CURRENT_TIMESTAMP,
            son_guncelleme DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fiyat_gecmisi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ilan_no TEXT NOT NULL,
            eski_fiyat TEXT,
            yeni_fiyat TEXT,
            degisim_tarihi DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ilan_no) REFERENCES ilanlar(ilan_no)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Veritabanı hazırlandı.")


def fiyat_guncelle(ilan_no: str, yeni_fiyat: str) -> dict:
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    sonuc = {"degisti": False, "eski_fiyat": None, "yeni_fiyat": yeni_fiyat}

    try:
        cursor.execute("SELECT fiyat FROM ilanlar WHERE ilan_no = ?", (ilan_no,))
        row = cursor.fetchone()

        if row:
            eski_fiyat = row[0]
            sonuc["eski_fiyat"] = eski_fiyat

            if eski_fiyat != yeni_fiyat:
                cursor.execute("""
                    UPDATE ilanlar 
                    SET fiyat = ?, son_guncelleme = CURRENT_TIMESTAMP 
                    WHERE ilan_no = ?
                """, (yeni_fiyat, ilan_no))
                cursor.execute("""
                    INSERT INTO fiyat_gecmisi (ilan_no, eski_fiyat, yeni_fiyat)
                    VALUES (?, ?, ?)
                """, (ilan_no, eski_fiyat, yeni_fiyat))
                conn.commit()
                sonuc["degisti"] = True
    except Exception as e:
        print(f"❌ fiyat_guncelle hatası: {e}")
    finally:
        conn.close()

    return sonuc


def fiyat_gecmisi_getir(ilan_no: str) -> list:
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT eski_fiyat, yeni_fiyat, degisim_tarihi 
        FROM fiyat_gecmisi 
        WHERE ilan_no = ? 
        ORDER BY degisim_tarihi DESC
    """, (ilan_no,))
    rows = cursor.fetchall()
    conn.close()
    return rows


if __name__ == "__main__":
    init_db()