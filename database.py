import sqlite3

def init_db():
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    
    # Tabloyu en güncel haliyle oluşturuyoruz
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
            tarih DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    print("✅ Veritabanı (emlak.db) başarıyla hazırlandı.")

if __name__ == "__main__":
    init_db()