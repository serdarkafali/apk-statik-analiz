# 📱 APK Statik Güvenlik Analizi

10 Android uygulamasını (APK) **çalıştırmadan** inceleyen, izinleri, bileşenleri, şüpheli API kullanımlarını ve kod içine gömülü gizli verileri tespit eden bir statik analiz projesi.

> Gazi Üniversitesi – BMT-440 Mobil Güvenlik dersi kapsamında hazırlanmıştır.

---

## 🔍 Ne yapıyor?

`apk_analiz.py` scripti, `apks/` klasöründeki her APK için şu adımları otomatik olarak uygular:

| Aşama | Araç | Yapılan iş |
|---|---|---|
| 1. Manifest analizi | `aapt`, `apktool` | Paket adı, sürüm, izinler; Activity / Service / Receiver / Provider bileşenleri, `exported` durumu ve tetikleyici olaylar (ör. `BOOT_COMPLETED`) |
| 2. Kod analizi | smali taraması | `SmsManager`, `ContentResolver`, `ContactsContract`, `HttpURLConnection`, `OkHttp` kullanımlarının hangi sınıfta geçtiği |
| 3. Gizli veri taraması | smali `const-string` | URL, IP adresi, Base64 (otomatik çözme dahil) ve `FLAG{...}` desenleri |
| 4. Doğrulama | Androguard | İzin listesinin aapt ile karşılaştırılması, smali bulgularının DEX içinde doğrulanması |

Kod karıştırma (R8 obfuscation) nedeniyle kütüphane sınıfları anlamsız isimler aldığı için, script **uygulamanın kendi kodunu** (paket adının ilk iki parçası, ör. `org/fossify/`) kütüphane kodundan ayrı raporlar.

Bulunan sınıflar ayrıca **jadx-gui** ile Java seviyesinde elle incelenmiştir.

## 📦 İncelenen uygulamalar

Tümü F-Droid'den indirilmiş açık kaynaklı uygulamalardır (indirme adresleri: [`apks/kaynaklar.txt`](apks/kaynaklar.txt)).

| # | Uygulama | Paket | İzin | Dikkat çeken bulgu | Risk |
|---|---|---|---|---|---|
| 01 | Fossify Calendar | `org.fossify.calendar` | 12 | Açılışta çalışan receiver, kişi listesi izni | Düşük |
| 02 | Fossify Clock | `org.fossify.clock` | 12 | `SYSTEM_ALERT_WINDOW` (alarm ekranı) | Düşük |
| 03 | Fossify Contacts | `org.fossify.contacts` | 9 | **İzinle korunmayan, exported ContentProvider** | Orta |
| 04 | Fossify File Manager | `org.fossify.filemanager` | 6 | **Base64 ile gizlenmiş imza özeti** (sahte kopya kontrolü) | Düşük-Orta |
| 05 | Fossify Music Player | `org.fossify.musicplayer` | 8 | Exported medya servisi (standart) | Düşük |
| 06 | Fossify Notes | `org.fossify.notes` | 6 | – | Düşük |
| 07 | Fossify Voice Recorder | `org.fossify.voicerecorder` | 7 | Mikrofon izni (servis dışa kapalı) | Düşük |
| 08 | Privacy Friendly Dicer | `org.secuso.privacyfriendlydicer` | 2 | – | Çok düşük |
| 09 | Privacy Friendly Notes | `org.secuso.privacyfriendlynotes` | 6 | Kamera + mikrofon, exported yedekleme servisi | Düşük |
| 10 | Privacy Friendly Ruler | `org.secuso.privacyfriendlyruler` | 1 | – | Çok düşük |

**Genel sonuç:** Hiçbir uygulamada zararlı davranış, SMS kullanımı, şüpheli sunucu adresi veya flag bulunmadı. 10 uygulamanın hiçbiri `INTERNET` izni istemiyor.

## 🚀 Kullanım

### Gereksinimler
- Python 3.12+
- [Android SDK build-tools](https://developer.android.com/tools/releases/build-tools) (`aapt`)
- [apktool](https://apktool.org) (içinde baksmali bulunur)
- *(isteğe bağlı)* [jadx](https://github.com/skylot/jadx) – Java seviyesinde elle inceleme için

`aapt` ve `apktool` PATH'te olmalıdır.

### Kurulum ve çalıştırma
```bash
pip install -r requirements.txt
# APK'ları apks/ klasörüne koyun (kaynaklar.txt'deki adreslerden indirilebilir)
python apk_analiz.py
```

### Çıktılar (`analiz_sonuclari/`)
- `OZET_TABLO.csv` – tüm APK'ların özet tablosu
- `APK-XX_<paket>/RAPOR.txt` – APK bazında ayrıntılı rapor (izinler, bileşenler, API'ler, gizli metinler, Androguard doğrulaması)
- `APK-XX_<paket>/aapt_*.txt` – ham aapt çıktıları
- `APK-XX_<paket>/apktool_out/` – apktool çıktısı (repoya dahil değil, script çalışınca oluşur)

## 📁 Proje yapısı
```
├── apk_analiz.py                 # Ana analiz scripti
├── SS_YARDIMCI.ps1               # Rapor için ekran görüntülerini sırayla açan yardımcı (Windows)
├── apks/kaynaklar.txt            # APK indirme kaynakları
└── analiz_sonuclari/             # Script çıktıları
```

## ⚠️ Not
Bu proje eğitim amaçlıdır. İncelenen uygulamalar açık kaynaklıdır ve analiz yalnızca statik yöntemlerle yapılmıştır; bulgular (ör. exported bileşenler) gerçek istismar edilebilirlik açısından dinamik test ile doğrulanmalıdır.
