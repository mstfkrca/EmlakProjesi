import streamlit as st
import sqlite3
import pandas as pd
import os
import shutil
import time
from dotenv import load_dotenv
from scraper import botu_calistir
from database import init_db, fiyat_gecmisi_getir

load_dotenv()

st.set_page_config(page_title="Emlak Avcısı Pro", layout="wide")

# ozellikler sütunundan "İlan Tarihi" değerini çekip datetime'a çevirir
TR_AY = {
    "Ocak":"01","Şubat":"02","Mart":"03","Nisan":"04",
    "Mayıs":"05","Haziran":"06","Temmuz":"07","Ağustos":"08",
    "Eylül":"09","Ekim":"10","Kasım":"11","Aralık":"12"
}

def ilan_tarihini_cek(ozellikler_str):
    """'İlan Tarihi: 08 Şubat 2026' → datetime"""
    if not isinstance(ozellikler_str, str):
        return pd.NaT
    for parca in ozellikler_str.split(" | "):
        if "İlan Tarihi" in parca:
            try:
                deger = parca.split(":")[1].strip()  # "08 Şubat 2026"
                parcalar = deger.split()              # ["08", "Şubat", "2026"]
                if len(parcalar) == 3:
                    gun, ay_tr, yil = parcalar
                    ay = TR_AY.get(ay_tr, None)
                    if ay:
                        return pd.to_datetime(f"{yil}-{ay}-{gun}")
            except Exception:
                pass
    return pd.NaT


st.title("🏡 Emlak Avcısı Pro")

st.markdown("""
<style>
    .stButton>button {
        width: 100%;
        background-color: #FF4B4B;
        color: white;
        border-radius: 5px;
    }
</style>
""", unsafe_allow_html=True)


# ===========================================================
#  ÖNBELLEKLI VERİTABANI FONKSİYONLARI
#  ttl=60 → 60 saniyede bir otomatik yeniler
# ===========================================================
@st.cache_data(ttl=60)
def veri_cek():
    """Tüm ilanları tek sorguda çeker."""
    if not os.path.exists("emlak.db"):
        return pd.DataFrame()
    conn = sqlite3.connect("emlak.db")
    df = pd.read_sql("SELECT * FROM ilanlar ORDER BY tarih DESC", conn)
    conn.close()
    return df


@st.cache_data(ttl=60)
def tum_fiyat_gecmisi_cek():
    """
    Tüm fiyat geçmişini TEK sorguda çeker.
    {ilan_no: [(eski, yeni, tarih), ...]} dict döndürür.
    """
    if not os.path.exists("emlak.db"):
        return {}
    conn = sqlite3.connect("emlak.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ilan_no, eski_fiyat, yeni_fiyat, degisim_tarihi
        FROM fiyat_gecmisi
        ORDER BY degisim_tarihi DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    gecmis = {}
    for ilan_no, eski, yeni, tarih in rows:
        gecmis.setdefault(ilan_no, []).append((eski, yeni, tarih))
    return gecmis


# ===========================================================
#  SOL MENÜ
# ===========================================================
with st.sidebar:
    st.header("⚙️ Kontrol Paneli")

    hedef_link  = st.text_input("🔗 Sahibinden Linki:", placeholder="https://www.sahibinden.com/...")
    ilan_limiti = st.number_input("📦 Maks. İlan (0 = Sınırsız)", min_value=0, value=0, step=10)

    if st.button("🚀 Analizi Başlat"):
        if hedef_link:
            limit = ilan_limiti if ilan_limiti > 0 else 9999
            with st.status("🕵️ Ajanlar sahada...", expanded=True) as durum:
                for log in botu_calistir(hedef_link, limit=limit):
                    st.write(log)
            durum.update(label="✅ Tamamlandı!", state="complete", expanded=False)
            # Önbelleği temizle ki yeni veriler görünsün
            veri_cek.clear()
            tum_fiyat_gecmisi_cek.clear()
            time.sleep(1)
            st.rerun()
        else:
            st.warning("Lütfen bir link yapıştırın!")

    if st.button("🔄 Yenile"):
        veri_cek.clear()
        tum_fiyat_gecmisi_cek.clear()
        st.rerun()

    st.divider()

    st.warning("⚠️ VERİTABANI YÖNETİMİ")
    if st.button("🗑️ Her Şeyi SİL ve SIFIRLA"):
        try:
            conn = sqlite3.connect("emlak.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM ilanlar")
            cursor.execute("DELETE FROM fiyat_gecmisi")
            conn.commit()
            conn.close()

            klasor = "screenshots"
            if os.path.exists(klasor):
                for f in os.listdir(klasor):
                    yol = os.path.join(klasor, f)
                    if os.path.isfile(yol) or os.path.islink(yol):
                        os.unlink(yol)
                    elif os.path.isdir(yol):
                        shutil.rmtree(yol)

            veri_cek.clear()
            tum_fiyat_gecmisi_cek.clear()
            st.toast("✅ Temizlendi!", icon="🧹")
            time.sleep(1)
            st.rerun()
        except Exception as e:
            st.error(f"Hata: {e}")

    st.divider()

    with st.expander("📧 E-Mail Ayarları"):
        email_gonderen = os.getenv("EMAIL_GONDEREN", "")
        email_alici    = os.getenv("EMAIL_ALICI", "")
        email_sifre    = os.getenv("EMAIL_SIFRE", "")

        if email_gonderen and email_alici and email_sifre:
            st.success("✅ E-Mail aktif")
            st.caption(f"Gönderen: `{email_gonderen}`")
            st.caption(f"Alıcı: `{email_alici}`")
        else:
            st.error("❌ E-Mail yapılandırılmamış")
            st.caption("`.env` dosyasına EMAIL bilgilerini girin.")

        if st.button("🔔 Test E-Mail Gönder"):
            from notifier import _gonder
            ok = _gonder(
                konu="🧪 Emlak Avcısı Pro - Test",
                html_icerik="<h2>Test başarılı!</h2>"
            )
            if ok:
                st.success("Gönderildi!")
            else:
                st.error("Gönderilemedi! .env dosyasını kontrol edin.")


# ===========================================================
#  VERİ YÜKLEME
# ===========================================================
init_db()
df_full = veri_cek()

if df_full.empty:
    st.info("📭 Veritabanı boş. Sol menüden tarama başlatın.")
    st.stop()

fiyat_gecmisi_dict = tum_fiyat_gecmisi_cek()


# ===========================================================
#  FİLTRELEME — st.form ile (sadece butona basınca çalışır)
# ===========================================================
st.subheader("🔎 Filtrele")

# session_state başlat
if "filtre_arama" not in st.session_state:
    st.session_state.filtre_arama   = ""
    st.session_state.filtre_oda     = "Tümü"
    st.session_state.filtre_m2      = None
    st.session_state.filtre_siralama = "En Yeni Önce"

with st.form("filtre_formu"):
    fcol1, fcol2, fcol3, fcol4 = st.columns(4)

    with fcol1:
        arama = st.text_input(
            "🔤 Başlıkta Ara",
            placeholder="örn: daire villa rezidans",
            value=st.session_state.filtre_arama,
            help="Birden fazla kelime yazarsan HERHANGİ BİRİNİ içeren ilanlar gelir."
        )

    with fcol2:
        oda_secenekleri = ["Tümü"] + sorted(df_full["oda_sayisi"].dropna().unique().tolist())
        oda_idx = oda_secenekleri.index(st.session_state.filtre_oda) if st.session_state.filtre_oda in oda_secenekleri else 0
        secilen_oda = st.selectbox("🛏 Oda Sayısı", oda_secenekleri, index=oda_idx)

    with fcol3:
        m2_sayisal = pd.to_numeric(
            df_full["m2"].str.replace(r"[^\d]", "", regex=True), errors="coerce"
        ).dropna()

        if not m2_sayisal.empty:
            m2_min_val = int(m2_sayisal.min())
            m2_max_val = int(m2_sayisal.max())
            m2_aralik = st.slider(
                "📐 m² Aralığı",
                min_value=m2_min_val,
                max_value=max(m2_max_val, m2_min_val + 1),
                value=st.session_state.filtre_m2 or (m2_min_val, m2_max_val)
            )
        else:
            m2_aralik = None

    with fcol4:
        siralama_secenekleri = ["En Yeni Önce", "En Eski Önce", "Son Güncellenen"]
        siralama_idx = siralama_secenekleri.index(st.session_state.filtre_siralama)
        siralama = st.radio("🔃 Sırala", siralama_secenekleri, index=siralama_idx)

    filtrele_btn = st.form_submit_button("🔍 Filtrele", width='stretch')

# Filtrele butonuna basılınca session_state'e kaydet ve 1. sayfaya dön
if filtrele_btn:
    st.session_state.filtre_arama    = arama
    st.session_state.filtre_oda      = secilen_oda
    st.session_state.filtre_m2       = m2_aralik
    st.session_state.filtre_siralama = siralama
    st.session_state.sayfa_no        = 1
    veri_cek.clear()  # Cache temizle, güncel veriyi çek

# Sayfa değişimlerinde session_state'teki kayıtlı filtreleri kullan
arama       = st.session_state.filtre_arama
secilen_oda = st.session_state.filtre_oda
m2_aralik   = st.session_state.filtre_m2
siralama    = st.session_state.filtre_siralama

# Filtreleri tüm veri üzerinde uygula
df = df_full.copy()

if arama:
    kelimeler = [k.strip() for k in arama.strip().split() if k.strip()]
    if kelimeler:
        # OR mantığı: kelimelerden herhangi birini başlıkta içeren ilanlar
        eslesme = pd.Series([False] * len(df), index=df.index)
        for kelime in kelimeler:
            eslesme = eslesme | df["baslik"].str.contains(kelime, case=False, na=False)
        df = df[eslesme]

if secilen_oda != "Tümü":
    df = df[df["oda_sayisi"] == secilen_oda]

if m2_aralik:
    df["_m2_num"] = pd.to_numeric(
        df["m2"].str.replace(r"[^\d]", "", regex=True), errors="coerce"
    )
    df = df[(df["_m2_num"] >= m2_aralik[0]) & (df["_m2_num"] <= m2_aralik[1])]

# Tüm df sıralanır, sonra sayfa dilimi alınır
# İlan tarihini ozellikler sütunundan çek (sahibinden'deki gerçek yayın tarihi)
df["ilan_tarih_dt"] = df["ozellikler"].apply(ilan_tarihini_cek)

# Bot kayıt tarihi (fallback olarak kullanılır)
df["kayit_tarih_dt"] = pd.to_datetime(df["tarih"], errors="coerce")
if "son_guncelleme" in df.columns:
    df["guncelleme_dt"] = pd.to_datetime(df["son_guncelleme"], errors="coerce")
else:
    df["guncelleme_dt"] = df["kayit_tarih_dt"]

if siralama == "En Yeni Önce":
    df = df.sort_values("ilan_tarih_dt", ascending=False, na_position="last")
elif siralama == "En Eski Önce":
    df = df.sort_values("ilan_tarih_dt", ascending=True, na_position="last")
elif siralama == "Son Güncellenen":
    df = df.sort_values("guncelleme_dt", ascending=False, na_position="last")


# ===========================================================
#  SAYFALAMA — tüm ilanları aynı anda yüklemek kasatır
# ===========================================================
SAYFA_BOYUTU = 10

st.subheader("📋 İlanlar")
st.markdown(
    f"**{len(df_full)} toplam ilan** — filtre sonucu **{len(df)} ilan** — "
    f"sayfa başına **{SAYFA_BOYUTU}** gösteriliyor."
)

if df.empty:
    st.warning("Filtre kriterlerine uyan ilan bulunamadı.")
    st.stop()

toplam_sayfa = max(1, (len(df) - 1) // SAYFA_BOYUTU + 1)

# Sayfa numarasını session_state'te tut
if "sayfa_no" not in st.session_state:
    st.session_state.sayfa_no = 1

# Sayfa navigasyonu
nav1, nav2, nav3 = st.columns([1, 2, 1])
with nav1:
    if st.button("◀ Önceki", disabled=st.session_state.sayfa_no <= 1):
        st.session_state.sayfa_no -= 1
        st.rerun()
with nav2:
    st.markdown(
        f"<p style='text-align:center;margin-top:8px;'>"
        f"Sayfa {st.session_state.sayfa_no} / {toplam_sayfa}</p>",
        unsafe_allow_html=True
    )
with nav3:
    if st.button("Sonraki ▶", disabled=st.session_state.sayfa_no >= toplam_sayfa):
        st.session_state.sayfa_no += 1
        st.rerun()

# Mevcut sayfanın ilanları
baslangic = (st.session_state.sayfa_no - 1) * SAYFA_BOYUTU
bitis      = baslangic + SAYFA_BOYUTU
df_sayfa   = df.iloc[baslangic:bitis]


# ===========================================================
#  İLAN KARTLARI
# ===========================================================
for _, row in df_sayfa.iterrows():
    with st.container():
        col1, col2 = st.columns([1.5, 3])

        with col1:
            resim_yolu = os.path.join("screenshots", row["resim_yolu"])
            if os.path.exists(resim_yolu):
                st.image(resim_yolu, width='stretch', caption="Giriş")
            else:
                st.warning("Görsel yok.")

            harita_yolu = resim_yolu.replace("1_giris.png", "2_harita.png")
            if os.path.exists(harita_yolu):
                with st.expander("🗺️ Harita"):
                    st.image(harita_yolu, width='stretch')

        with col2:
            st.markdown(f"### {row['baslik']}")

            # Fiyat + değişim
            gecmis = fiyat_gecmisi_dict.get(row["ilan_no"], [])
            if gecmis:
                fiyat_col, rozet_col = st.columns([2, 1])
                with fiyat_col:
                    st.markdown(f"## 💰 {row['fiyat']}")
                with rozet_col:
                    son = gecmis[0]
                    st.metric("Değişim", son[1], delta=f"← {son[0]}", delta_color="inverse")
            else:
                st.markdown(f"## 💰 {row['fiyat']}")

            # Metrikler
            c1, c2, c3 = st.columns(3)
            c1.metric("Metrekare", row["m2"])
            c2.metric("Oda", row["oda_sayisi"])
            c3.metric("İlan No", row["ilan_no"])

            st.caption(f"📅 {row['tarih']}  |  🔄 {row.get('son_guncelleme', row.get('tarih', '-'))}")
            st.link_button("🔗 Sahibinden'de Aç", row["link"])

            with st.expander("📝 Açıklama"):
                st.write(row["aciklama"])

            with st.expander("🏗️ Teknik Özellikler"):
                if row["ozellikler"]:
                    for o in row["ozellikler"].split(" | "):
                        st.text(f"• {o}")
                else:
                    st.text("Özellik bilgisi yok.")

            if gecmis:
                with st.expander(f"📈 Fiyat Geçmişi ({len(gecmis)} değişim)"):
                    gecmis_df = pd.DataFrame(gecmis, columns=["Eski Fiyat", "Yeni Fiyat", "Tarih"])
                    st.dataframe(gecmis_df, width='stretch', hide_index=True)

        st.divider()