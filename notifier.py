import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

GONDEREN = os.getenv("EMAIL_GONDEREN", "")
SIFRE    = os.getenv("EMAIL_SIFRE", "").strip()
ALICI    = os.getenv("EMAIL_ALICI", "")
SUNUCU   = os.getenv("EMAIL_SMTP_SUNUCU", "smtp.gmail.com")
PORT     = int(os.getenv("EMAIL_SMTP_PORT", 587))


def _ayarlar_tamam() -> bool:
    if not all([GONDEREN, SIFRE, ALICI]):
        print("⚠️ E-mail ayarları eksik. .env dosyasını kontrol edin.")
        return False
    return True


def _gonder(konu: str, html_icerik: str) -> bool:
    if not _ayarlar_tamam():
        return False
    try:
        mesaj = EmailMessage()
        mesaj["Subject"] = konu
        mesaj["From"]    = GONDEREN
        mesaj["To"]      = ALICI
        mesaj.set_content(html_icerik.replace("<br>", "\n"), charset="utf-8")
        mesaj.add_alternative(html_icerik, subtype="html", charset="utf-8")

        with smtplib.SMTP(SUNUCU, PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(GONDEREN, SIFRE)
            server.send_message(mesaj)

        print(f"📧 E-mail gönderildi → {ALICI}")
        return True

    except smtplib.SMTPAuthenticationError:
        print("❌ Gmail şifre hatası. App Password doğru mu?")
    except smtplib.SMTPException as e:
        print(f"❌ SMTP hatası: {e}")
    except Exception as e:
        print(f"❌ Hata: {e}")
    return False


def bildir_yeni_ilan(ilan: dict) -> bool:
    konu = f"Yeni Ilan: {ilan.get('baslik', 'Emlak Ilani')}"
    html = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;">
        <div style="background:#FF4B4B;padding:20px;border-radius:8px 8px 0 0;">
            <h2 style="color:white;margin:0;">Yeni Ilan Bulundu!</h2>
        </div>
        <div style="background:#f9f9f9;padding:20px;border-radius:0 0 8px 8px;border:1px solid #eee;">
            <h3 style="color:#333;">{ilan.get('baslik', '-')}</h3>
            <table style="width:100%;border-collapse:collapse;">
                <tr><td style="padding:8px;color:#666;">Fiyat</td>
                    <td style="padding:8px;font-weight:bold;color:#FF4B4B;">{ilan.get('fiyat', '-')}</td></tr>
                <tr><td style="padding:8px;color:#666;">m2</td>
                    <td style="padding:8px;">{ilan.get('m2', '-')}</td></tr>
                <tr><td style="padding:8px;color:#666;">Oda</td>
                    <td style="padding:8px;">{ilan.get('oda_sayisi', '-')}</td></tr>
            </table>
            <br>
            <a href="{ilan.get('link', '#')}"
               style="background:#FF4B4B;color:white;padding:12px 24px;
                      text-decoration:none;border-radius:5px;display:inline-block;">
               Ilana Git
            </a>
        </div>
    </body></html>
    """
    return _gonder(konu, html)


def bildir_fiyat_degisimi(ilan_no: str, baslik: str, eski_fiyat: str,
                           yeni_fiyat: str, link: str) -> bool:
    dustu = _fiyat_dustu(eski_fiyat, yeni_fiyat)
    yon   = "Fiyat Dustu!" if dustu else "Fiyat Artti!"
    renk  = "#00c853" if dustu else "#ff1744"
    konu  = f"{yon} {baslik[:60]}"
    html  = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;">
        <div style="background:{renk};padding:20px;border-radius:8px 8px 0 0;">
            <h2 style="color:white;margin:0;">{yon}</h2>
        </div>
        <div style="background:#f9f9f9;padding:20px;border-radius:0 0 8px 8px;border:1px solid #eee;">
            <h3>{baslik}</h3>
            <p>Eski: <s>{eski_fiyat}</s> &rarr; Yeni: <b style="color:{renk};">{yeni_fiyat}</b></p>
            <a href="{link}" style="background:{renk};color:white;padding:10px 20px;
               text-decoration:none;border-radius:5px;display:inline-block;">Ilana Git</a>
        </div>
    </body></html>
    """
    return _gonder(konu, html)


def bildir_ozet(toplam_yeni: int, toplam_guncellenen: int, toplam_sayfa: int) -> bool:
    if toplam_yeni == 0 and toplam_guncellenen == 0:
        return False
    konu = f"Tarama Tamamlandi: {toplam_yeni} yeni, {toplam_guncellenen} guncellenen"
    html = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;">
        <div style="background:#333;padding:20px;border-radius:8px 8px 0 0;">
            <h2 style="color:white;margin:0;">Tarama Tamamlandi</h2>
        </div>
        <div style="background:#f9f9f9;padding:24px;border-radius:0 0 8px 8px;border:1px solid #eee;text-align:center;">
            <span style="font-size:36px;font-weight:bold;color:#FF4B4B;">{toplam_yeni}</span>
            <span style="color:#666;"> Yeni &nbsp;&nbsp;</span>
            <span style="font-size:36px;font-weight:bold;color:#ff9800;">{toplam_guncellenen}</span>
            <span style="color:#666;"> Guncellenen &nbsp;&nbsp;</span>
            <span style="font-size:36px;font-weight:bold;color:#2196f3;">{toplam_sayfa}</span>
            <span style="color:#666;"> Sayfa</span>
        </div>
    </body></html>
    """
    return _gonder(konu, html)


def _fiyat_dustu(eski: str, yeni: str) -> bool:
    try:
        def temizle(f):
            return int("".join(filter(str.isdigit, f.split(",")[0])))
        return temizle(yeni) < temizle(eski)
    except Exception:
        return False


if __name__ == "__main__":
    print("Test ediliyor...")
    ok = _gonder("Emlak Avcisi Pro Test", "<h2>Test basarili!</h2>")
    print("Gonderildi!" if ok else "Gonderilemedi!")