"""
BMT-440 Mobil Güvenlik - 10 APK Statik Analiz Scripti
Kullanım:  python apk_analiz.py
- Script ile aynı klasördeki "apks" klasöründeki tüm .apk dosyalarını analiz eder.
- Sonuçlar "analiz_sonuclari" klasörüne yazılır.
Gerekenler: aapt, apktool (PATH'te), pip install androguard
"""
import base64
import csv
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parent
APK_DIR = BASE / "apks"
OUT_DIR = BASE / "analiz_sonuclari"
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

# ---------------- Hassas izinler ----------------
HASSAS_IZINLER = {
    "SEND_SMS": "SMS gönderme (ücretli SMS / dolandırıcılık riski)",
    "RECEIVE_SMS": "Gelen SMS'leri okuma (OTP/doğrulama kodu çalma riski)",
    "READ_SMS": "SMS kutusunu okuma",
    "READ_CONTACTS": "Kişi listesine erişim",
    "WRITE_CONTACTS": "Kişi listesini değiştirme",
    "GET_ACCOUNTS": "Cihazdaki hesapları listeleme",
    "ACCESS_FINE_LOCATION": "Hassas (GPS) konum",
    "ACCESS_COARSE_LOCATION": "Yaklaşık konum",
    "ACCESS_BACKGROUND_LOCATION": "Arka planda konum takibi",
    "CAMERA": "Kamera kullanımı",
    "RECORD_AUDIO": "Mikrofon ile ses kaydı",
    "READ_PHONE_STATE": "Telefon durumu / cihaz kimliği okuma",
    "READ_PHONE_NUMBERS": "Telefon numarasını okuma",
    "CALL_PHONE": "Kullanıcıya sormadan arama yapma",
    "READ_CALL_LOG": "Arama geçmişini okuma",
    "WRITE_CALL_LOG": "Arama geçmişini değiştirme",
    "PROCESS_OUTGOING_CALLS": "Giden aramaları izleme",
    "READ_EXTERNAL_STORAGE": "Depolamadaki dosyaları okuma",
    "WRITE_EXTERNAL_STORAGE": "Depolamaya yazma",
    "MANAGE_EXTERNAL_STORAGE": "Tüm dosyalara erişim",
    "READ_MEDIA_IMAGES": "Fotoğraflara erişim",
    "READ_MEDIA_VIDEO": "Videolara erişim",
    "READ_CALENDAR": "Takvimi okuma",
    "WRITE_CALENDAR": "Takvime yazma",
    "BODY_SENSORS": "Vücut sensörleri",
    "SYSTEM_ALERT_WINDOW": "Diğer uygulamaların üstünde pencere açma (overlay/phishing riski)",
    "REQUEST_INSTALL_PACKAGES": "Başka APK yükleme isteği",
    "QUERY_ALL_PACKAGES": "Yüklü tüm uygulamaları listeleme",
    "RECEIVE_BOOT_COMPLETED": "Cihaz açılınca otomatik başlama",
    "BIND_ACCESSIBILITY_SERVICE": "Erişilebilirlik servisi (ekranı okuma/tıklama)",
    "BIND_DEVICE_ADMIN": "Cihaz yöneticisi yetkisi",
    "BIND_NOTIFICATION_LISTENER_SERVICE": "Tüm bildirimleri okuma",
    "USE_FULL_SCREEN_INTENT": "Tam ekran bildirim",
    "FOREGROUND_SERVICE": "Ön plan servisi (uzun süre arka planda çalışma)",
}

# Tetikleyici olaylar (BroadcastReceiver intent-filter)
DIKKAT_ACTIONS = ["BOOT_COMPLETED", "SMS_RECEIVED", "NEW_OUTGOING_CALL", "PHONE_STATE",
                  "PACKAGE_ADDED", "PACKAGE_REMOVED", "CONNECTIVITY_CHANGE", "USER_PRESENT",
                  "DEVICE_ADMIN_ENABLED", "WAP_PUSH_RECEIVED", "QUICKBOOT_POWERON"]

# ---------------- Şüpheli API'ler (smali karşılıkları) ----------------
APILER = {
    "SmsManager": "Landroid/telephony/SmsManager;",
    "ContentResolver": "Landroid/content/ContentResolver;",
    "ContactsContract": "Landroid/provider/ContactsContract",
    "HttpURLConnection": "Ljava/net/HttpURLConnection;",
    "OkHttp": "Lokhttp3/",
}

# Kütüphane paketleri (uygulamanın kendi kodu değil)
KUTUPHANE = ("androidx/", "android/support/", "com/google/", "kotlin/", "kotlinx/", "okhttp3/",
             "okio/", "retrofit2/", "com/squareup/", "io/reactivex/", "org/jetbrains/",
             "com/facebook/", "j$/", "org/intellij/", "com/bumptech/", "io/grpc/",
             "org/apache/", "com/fasterxml/", "dagger/", "javax/", "org/json/")

URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
FLAG_RE = re.compile(r"FLAG\{[^}]*\}", re.I)
B64_RE = re.compile(r"^[A-Za-z0-9+/]{8,}={0,2}$")
CONST_RE = re.compile(r'const-string(?:/jumbo)?\s+[vp]\d+,\s+"(.*)"')
SIK_URL = ("schemas.android.com", "www.w3.org", "ns.adobe.com", "xmlpull.org", "apache.org/licenses")


def run(cmd):
    """Komutu çalıştırır, çıktıyı döndürür."""
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=(os.name == "nt"), stdin=subprocess.DEVNULL)
    return (r.stdout or "") + (r.stderr or "")


def b64_coz(s):
    """Base64 gibi görünen metni çözmeyi dener; okunabilir metin çıkarsa döndürür."""
    if not B64_RE.match(s) or s.isalpha() or s.isdigit():
        return None
    if len(s) % 4 != 0 and len(s.rstrip("=")) < 16:   # dolgusuz (=) kısa metinleri alma
        return None
    try:
        d = base64.b64decode(s + "=" * (-len(s) % 4), validate=True).decode("utf-8")
    except Exception:
        return None
    if len(d) >= 4 and sum(c.isprintable() for c in d) / len(d) > 0.95:
        return d
    return None


def ip_gecerli(ip):
    parcalar = ip.split(":")[0].split(".")
    return all(0 <= int(p) <= 255 for p in parcalar) and not ip.startswith(("0.", "1.0.", "2.0."))


# ---------------- AŞAMA 1 ----------------
def aapt_analiz(apk):
    badging = run(["aapt", "dump", "badging", str(apk)])
    perms_out = run(["aapt", "dump", "permissions", str(apk)])
    bilgi = {}
    m = re.search(r"package: name='([^']*)' versionCode='([^']*)' versionName='([^']*)'", badging)
    if m:
        bilgi["paket"], bilgi["versionCode"], bilgi["versionName"] = m.groups()
    m = re.search(r"application-label:'([^']*)'", badging)
    bilgi["uygulama_adi"] = m.group(1) if m else "?"
    izinler = sorted(set(re.findall(r"uses-permission: name='([^']*)'", perms_out)))
    return badging, perms_out, bilgi, izinler


def manifest_analiz(manifest_path):
    tree = ET.parse(manifest_path)
    app = tree.getroot().find("application")
    bilesenler = []
    if app is None:
        return bilesenler
    for tip in ("activity", "activity-alias", "service", "receiver", "provider"):
        for el in app.findall(tip):
            ad = el.get(ANDROID_NS + "name")
            exp = el.get(ANDROID_NS + "exported")
            actions = [a.get(ANDROID_NS + "name") for a in el.iter("action")]
            izin = el.get(ANDROID_NS + "permission")
            if exp is None:
                exp = "belirtilmemiş" + (" (intent-filter var -> eski Android'de varsayılan exported)" if actions else "")
            bilesenler.append({"tip": tip, "ad": ad, "exported": exp, "actions": actions, "izin": izin})
    return bilesenler


# ---------------- AŞAMA 2/3 (smali tarama) ----------------
def smali_tara(decoded_dir, paket):
    # Uygulamanın kendi kodu = paket adının ilk iki parçası (örn. org/fossify/)
    uyg_onek = "/".join(paket.split(".")[:2]) + "/" if paket else "\0"
    api_bulgu = {k: {} for k in APILER}          # api -> {sinif: satir_sayisi}
    stringler = []                                # (tur, deger, cozulmus, smali_dosya, uygulama_kodu_mu)
    for smali_root in sorted(decoded_dir.glob("smali*")):
        for f in smali_root.rglob("*.smali"):
            rel = f.relative_to(smali_root).as_posix()
            lib = not rel.startswith(uyg_onek)
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            # API kullanımları
            for api, imza in APILER.items():
                if api == "OkHttp" and rel.startswith("okhttp3/"):
                    continue
                if imza in text:
                    sinif = rel[:-6].replace("/", ".")
                    api_bulgu[api][sinif] = (text.count(imza), lib, f"{smali_root.name}/{rel}")
            # const-string sabitleri
            for s in CONST_RE.findall(text):
                kaynak = f"{smali_root.name}/{rel}"
                for fl in FLAG_RE.findall(s):
                    stringler.append(("FLAG", fl, "", kaynak, not lib))
                for u in URL_RE.findall(s):
                    if not any(x in u for x in SIK_URL):
                        stringler.append(("URL", u, "", kaynak, not lib))
                for ip in IP_RE.findall(s):
                    if ip_gecerli(ip):
                        stringler.append(("IP", ip, "", kaynak, not lib))
                coz = b64_coz(s)
                if coz:
                    tur = "BASE64->FLAG" if FLAG_RE.search(coz) else "BASE64"
                    stringler.append((tur, s, coz, kaynak, not lib))
                elif len(s) >= 40 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", s) and not lib:
                    stringler.append(("UZUN_METIN", s[:150], "", kaynak, True))
    # kaynak dosyalarda (strings.xml, assets) FLAG / URL / base64
    for f in list(decoded_dir.glob("res/values*/strings.xml")) + list(decoded_dir.rglob("assets/**/*")):
        if not f.is_file() or f.stat().st_size > 2_000_000:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        kaynak = f.relative_to(decoded_dir).as_posix()
        for fl in FLAG_RE.findall(text):
            stringler.append(("FLAG", fl, "", kaynak, True))
        for tok in re.findall(r">([A-Za-z0-9+/]{16,}={0,2})<", text):
            coz = b64_coz(tok)
            if coz:
                stringler.append(("BASE64", tok, coz, kaynak, True))
    # tekrarları sil
    gorulen, temiz = set(), []
    for s in stringler:
        if (s[0], s[1]) not in gorulen:
            gorulen.add((s[0], s[1]))
            temiz.append(s)
    return api_bulgu, temiz


# ---------------- Androguard (Görev 3.3) ----------------
def androguard_analiz(apk_path, aapt_izinler, supheli):
    try:
        from loguru import logger
        logger.remove()
        from androguard.core.apk import APK
        from androguard.core.dex import DEX
    except ImportError as e:
        return [f"Androguard yüklenemedi: {e}  ->  PyCharm Terminal'de: {sys.executable} -m pip install androguard"]
    satirlar = []
    a = APK(str(apk_path))
    ag_izin = sorted(set(a.get_permissions()))
    satirlar.append(f"Androguard paket adı: {a.get_package()}  | izin sayısı: {len(ag_izin)}")
    fark1 = set(ag_izin) - set(aapt_izinler)
    fark2 = set(aapt_izinler) - set(ag_izin)
    if not fark1 and not fark2:
        satirlar.append("İzin doğrulaması: aapt ve Androguard izin listeleri BİREBİR AYNI.")
    else:
        satirlar.append(f"Sadece Androguard'da: {sorted(fark1)} | Sadece aapt'de: {sorted(fark2)}")
    dex_str = set()
    for d in a.get_all_dex():
        try:
            dex_str.update(str(s) for s in DEX(d).get_strings())
        except Exception as e:
            satirlar.append(f"DEX okunamadı: {e}")
    satirlar.append(f"DEX içindeki toplam metin sayısı: {len(dex_str)}")
    ag_url = sorted({u for s in dex_str for u in URL_RE.findall(s) if not any(x in u for x in SIK_URL)})
    satirlar.append(f"Androguard ile DEX'te bulunan URL sayısı: {len(ag_url)}")
    for u in ag_url[:30]:
        satirlar.append(f"   {u}")
    ag_flag = sorted({f for s in dex_str for f in FLAG_RE.findall(s)})
    satirlar.append(f"DEX'te FLAG ifadesi: {ag_flag if ag_flag else 'yok'}")
    satirlar.append("Smali bulgularının DEX'te doğrulanması:")
    if not supheli:
        satirlar.append("   (smali'de uygulama koduna ait şüpheli metin yoktu)")
    for s in supheli[:20]:
        var = any(s[1] in x for x in dex_str)
        satirlar.append(f"   [{'DOĞRULANDI' if var else 'BULUNAMADI'}] {s[0]}: {s[1][:100]}")
    return satirlar


# ---------------- Ana akış ----------------
def main():
    for arac in ("aapt", "apktool"):
        if not shutil.which(arac):
            sys.exit(f"HATA: '{arac}' bulunamadı. PATH ayarını kontrol et.")
    apklar = sorted(APK_DIR.glob("*.apk"))
    if not apklar:
        sys.exit(f"HATA: {APK_DIR} içinde APK yok.")
    OUT_DIR.mkdir(exist_ok=True)
    ozet = []

    for i, apk in enumerate(apklar, 1):
        etiket = f"APK-{i:02d}"
        print(f"\n===== {etiket}: {apk.name} =====")
        klasor = OUT_DIR / f"{etiket}_{apk.stem}"
        klasor.mkdir(exist_ok=True)
        decoded = klasor / "apktool_out"
        R = []  # rapor satırları

        # Aşama 1.1
        print("  [1/4] aapt...")
        badging, perms_out, bilgi, izinler = aapt_analiz(apk)
        (klasor / "aapt_badging.txt").write_text(badging, encoding="utf-8")
        (klasor / "aapt_permissions.txt").write_text(perms_out, encoding="utf-8")
        hassas = [(p, HASSAS_IZINLER[p.split(".")[-1]]) for p in izinler if p.split(".")[-1] in HASSAS_IZINLER]

        R.append(f"{etiket}: {apk.name}")
        R.append("=" * 70)
        R.append("A. MANIFEST ANALİZİ")
        R.append(f"Uygulama adı : {bilgi.get('uygulama_adi')}")
        R.append(f"Paket adı    : {bilgi.get('paket')}")
        R.append(f"versionName  : {bilgi.get('versionName')}   versionCode: {bilgi.get('versionCode')}")
        R.append(f"\nİzinler ({len(izinler)} adet):")
        R += [f"   - {p}" for p in izinler] or ["   (izin yok)"]
        R.append(f"\nHassas / dikkat çeken izinler ({len(hassas)} adet):")
        R += [f"   ! {p}  -> {a}" for p, a in hassas] or ["   Hassas izin tespit edilmedi."]

        # Aşama 1.2
        print("  [2/4] apktool d ...")
        if not (decoded / "AndroidManifest.xml").exists():  # daha önce açıldıysa tekrar açma
            run(["apktool", "d", "-f", str(apk), "-o", str(decoded)])
        manifest = decoded / "AndroidManifest.xml"
        bilesenler = manifest_analiz(manifest) if manifest.exists() else []
        R.append("\nBileşenler (Manifest):")
        dikkat_bil = []
        for tip in ("activity", "activity-alias", "service", "receiver", "provider"):
            liste = [b for b in bilesenler if b["tip"] == tip]
            R.append(f"  {tip.upper()} ({len(liste)} adet)")
            for b in liste:
                lib = (b["ad"] or "").replace(".", "/").startswith(KUTUPHANE)
                isaret = ""
                tetik = [a for a in b["actions"] if any(x in a for x in DIKKAT_ACTIONS)]
                if tip in ("service", "receiver") and not lib:
                    isaret = "  <-- arka plan bileşeni"
                if tetik:
                    isaret += f"  <-- TETİKLEYİCİ: {tetik}"
                if b["izin"] and ("ACCESSIBILITY" in b["izin"] or "DEVICE_ADMIN" in b["izin"] or "NOTIFICATION_LISTENER" in b["izin"]):
                    isaret += f"  <-- ÖZEL YETKİ: {b['izin']}"
                R.append(f"     - {b['ad']}  [exported={b['exported']}]{' (kütüphane)' if lib else ''}{isaret}")
                if b["actions"] and tip != "activity":
                    R.append(f"         actions: {b['actions']}")
                if isaret and not lib:
                    dikkat_bil.append(b["ad"])

        # Aşama 2-3
        print("  [3/4] smali taranıyor...")
        api_bulgu, stringler = smali_tara(decoded, bilgi.get("paket"))
        R.append("\n" + "=" * 70)
        R.append("B. ŞÜPHELİ API KULLANIMLARI (jadx'te bu sınıfları aç)")
        kullanilan = []
        for api, siniflar in api_bulgu.items():
            uyg = {k: v for k, v in siniflar.items() if not v[1]}
            R.append(f"  {api}: toplam {len(siniflar)} sınıf ({len(uyg)} tanesi uygulamanın kendi kodu)")
            if siniflar:
                kullanilan.append(api)
            gosterilecek = sorted(uyg.items()) [:15] or sorted(siniflar.items())[:5]
            for sinif, (adet, lib, yol) in gosterilecek:
                R.append(f"     - {sinif}{' (kütüphane)' if lib else ''}   [smali: {yol}]")
            if not siniflar:
                R.append("     Kullanım tespit edilmedi.")

        R.append("\n" + "=" * 70)
        R.append("C. SMALI const-string BULGULARI")
        uyg_str = [s for s in stringler if s[4]]
        lib_str = [s for s in stringler if not s[4]]
        flaglar = [s for s in stringler if "FLAG" in s[0] or FLAG_RE.search(s[2] or "")]
        R.append(f"  Uygulama kodunda: {len(uyg_str)} bulgu | kütüphanelerde: {len(lib_str)} bulgu")
        for tur, deger, coz, kaynak, _ in uyg_str[:60]:
            R.append(f"   [{tur}] {deger}" + (f"   => çözülmüş: {coz}" if coz else ""))
            R.append(f"          dosya: {kaynak}")
        if lib_str:
            R.append("  Kütüphanelerdeki URL'ler (ilk 15, genelde normal):")
            for tur, deger, coz, kaynak, _ in [s for s in lib_str if s[0] == "URL"][:15]:
                R.append(f"   [{tur}] {deger}   ({kaynak})")
        R.append(f"\n  FLAG sonucu: {', '.join(s[2] or s[1] for s in flaglar) if flaglar else 'Flag veya gizlenmiş veri tespit edilemedi.'}")

        # Androguard
        print("  [4/4] androguard...")
        R.append("\n" + "=" * 70)
        R.append("GÖREV 3.3 - ANDROGUARD DOĞRULAMA")
        try:
            R += androguard_analiz(apk, izinler, [s for s in uyg_str if s[0] != "UZUN_METIN"])
        except Exception as e:
            R.append(f"Androguard hatası: {e}")

        R.append("\n" + "=" * 70)
        R.append("SS İÇİN KOMUTLAR (PowerShell'de apks klasöründe çalıştır):")
        R.append(f'   aapt dump badging "{apk.name}"')
        R.append(f'   aapt dump permissions "{apk.name}"')
        R.append(f'   apktool d -f "{apk.name}" -o "{apk.stem}_analiz"')

        (klasor / "RAPOR.txt").write_text("\n".join(R), encoding="utf-8")

        url_sayi = len([s for s in uyg_str if s[0] in ("URL", "IP")])
        b64_sayi = len([s for s in uyg_str if s[0].startswith("BASE64")])
        ozet.append({
            "APK": etiket, "Dosya": apk.name, "Paket adı": bilgi.get("paket"),
            "İzin sayısı": len(izinler),
            "Dikkat çeken izinler": ", ".join(p.split(".")[-1] for p, _ in hassas) or "-",
            "Şüpheli API": ", ".join(kullanilan) or "-",
            "Dikkat çeken bileşen": ", ".join(dikkat_bil[:5]) or "-",
            "Flag/URL sonucu": (f"FLAG: {flaglar[0][2] or flaglar[0][1]}; " if flaglar else "Flag yok; ")
                               + f"{url_sayi} URL/IP, {b64_sayi} Base64 (uygulama kodu)",
        })
        print(f"  -> {klasor / 'RAPOR.txt'}")

    with open(OUT_DIR / "OZET_TABLO.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(ozet[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(ozet)
    print(f"\nBİTTİ. Özet tablo: {OUT_DIR / 'OZET_TABLO.csv'}")


if __name__ == "__main__":
    main()
