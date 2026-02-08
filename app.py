import streamlit as st
import sqlite3
import pandas as pd
import os
import shutil
import time
from scraper import botu_calistir

st.set_page_config(page_title="Emlak Avcısı Pro", layout="wide")

st.title("🏡 Emlak Avcısı Pro - Detaylı Analiz")

# CSS: Butonları ve görünümü güzelleştirme
st.markdown("""
<style>
    .stButton>button { width: 100%; background-color: #FF4B4B; color: white; border-radius: 5px; }
    /* Silme butonu için koyu kırmızı stil */
    div[data-testid="stSidebar"] .stButton:nth-of-type(3)>button {
        background-color: #8B0000; 
        border: 2px solid white;
    }
</style>
""", unsafe_allow_html=True)

# --- SOL MENÜ ---
with st.sidebar:
    st.header("⚙️ Kontrol Paneli")
    hedef_link = st.text_input("🔗 Sahibinden Linki:", placeholder="https://www.sahibinden.com/...")
    
    # 1. Başlat Butonu
    if st.button("🚀 Analizi Başlat"):
        if hedef_link:
            with st.spinner('🕵️ Ajanlar sahada... Veriler toplanıyor...'):
                sonuc = botu_calistir(hedef_link)
            st.success(sonuc)
            time.sleep(1)
            st.rerun()
        else:
            st.warning("Lütfen önce bir link yapıştırın!")
            
    # 2. Yenile Butonu
    if st.button("🔄 Yenile"):
        st.rerun()

    st.divider()
    
    # 3. Sıfırlama Butonu
    st.warning("⚠️ VERİTABANI YÖNETİMİ")
    if st.button("🗑️ Her Şeyi SİL ve SIFIRLA"):
        try:
            # DB Temizle
            conn = sqlite3.connect("emlak.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM ilanlar")
            conn.commit()
            conn.close()
            
            # Resimleri Temizle
            folder = "screenshots"
            if os.path.exists(folder):
                for filename in os.listdir(folder):
                    file_path = os.path.join(folder, filename)
                    try:
                        if os.path.isfile(file_path) or os.path.islink(file_path):
                            os.unlink(file_path)
                        elif os.path.isdir(file_path):
                            shutil.rmtree(file_path)
                    except Exception as e:
                        print(f"Silme hatası: {e}")
            
            st.toast("Veritabanı ve resimler başarıyla temizlendi!", icon="🧹")
            time.sleep(1)
            st.rerun()
        except Exception as e:
            st.error(f"Hata oluştu: {e}")

# --- ANA EKRAN ---
st.subheader(f"📋 Veritabanındaki İlanlar")

if not os.path.exists("emlak.db"):
    st.info("Veritabanı bulunamadı. Lütfen sol taraftan tarama başlatın.")
    st.stop()

conn = sqlite3.connect("emlak.db")
df = pd.read_sql("SELECT * FROM ilanlar ORDER BY tarih DESC", conn)
conn.close()

if not df.empty:
    st.markdown(f"**Toplam {len(df)} ilan arşivlendi.**")
    for index, row in df.iterrows():
        with st.container():
            col1, col2 = st.columns([1.5, 3])
            
            with col1:
                # Resim Gösterimi (Giriş)
                resim_adi = row['resim_yolu'] # Örn: 12345/1_giris.png
                full_path = os.path.join("screenshots", resim_adi)
                
                if os.path.exists(full_path):
                    st.image(full_path, use_container_width=True, caption="Giriş")
                else:
                    st.warning(f"Giriş fotosu yok.")

                # Harita Gösterimi (Varsa)
                harita_adi = resim_adi.replace("1_giris.png", "2_harita.png")
                harita_path = os.path.join("screenshots", harita_adi)
                
                if os.path.exists(harita_path):
                    with st.expander("🗺️ Harita Görünümü (Tıkla)"):
                        st.image(harita_path, use_container_width=True)

            with col2:
                st.markdown(f"### {row['baslik']}")
                st.markdown(f"## 💰 {row['fiyat']}")
                
                # Metrikler
                c1, c2, c3 = st.columns(3)
                c1.metric("Metrekare", row['m2'])
                c2.metric("Oda Sayısı", row['oda_sayisi'])
                c3.metric("İlan No", row['ilan_no'])
                
                # Buton ve Tarih
                st.caption(f"📅 Tespit Tarihi: {row['tarih']}")
                st.link_button("🔗 Sahibinden İlanına Git", row['link'])
                
                with st.expander("📝 İlan Açıklaması"):
                    st.write(row['aciklama'])
                
                with st.expander("🏗️ Teknik Özellikler Listesi"):
                    if row['ozellikler']:
                        ozellikler = row['ozellikler'].split(" | ")
                        for ozellik in ozellikler:
                            st.text(f"• {ozellik}")
                    else:
                        st.text("Özellik bilgisi çekilemedi.")
            
            st.divider()
else:
    st.info("📭 Veritabanı boş. Sol menüden bir link yapıştırıp 'Başlat' butonuna bas.")