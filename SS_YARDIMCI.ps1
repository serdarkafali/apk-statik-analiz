param([int]$Baslangic = 1)
# BMT-440 - Ekran görüntüsü yardımcısı. Her şekli sırayla açar, sen SS alıp Enter'a basarsın.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ROOT = $PSScriptRoot
$APKDIR = Join-Path $ROOT "apks"
$SON = Join-Path $ROOT "analiz_sonuclari"
Set-Location $APKDIR

$APKS = @(
 @{n="APK-01"; a="org.fossify.calendar_23";   man="RescheduleEventsReceiver|CalDAVUpdateListener"; cls="RescheduleEventsReceiver"; ara="ContactsContract";
   smali="smali\org\fossify\calendar\receivers\RescheduleEventsReceiver.smali"; sara="initialize_fossify_calendar"},
 @{n="APK-02"; a="org.fossify.clock_10";      man="SYSTEM_ALERT_WINDOW|RescheduleAlarmsReceiver"; cls="AlarmReceiver"; ara="takePersistableUriPermission";
   smali="smali\org\fossify\clock\receivers\AlarmReceiver.smali"; sara="alarm_id"},
 @{n="APK-03"; a="org.fossify.contacts_13";   man="MyContactsContentProvider|BootCompletedReceiver"; cls="MyContactsContentProvider"; ara="ContactsContract";
   smali="smali_classes2\org\fossify\contacts\contentproviders\MyContactsContentProvider.smali"; sara="phone_numbers"},
 @{n="APK-04"; a="org.fossify.filemanager_14"; man="MANAGE_EXTERNAL_STORAGE|REQUEST_INSTALL_PACKAGES|DecompressActivity"; cls="FossifyKt"; ara="SHA256";
   smali="smali\org\fossify\commons\extensions\FossifyKt.smali"; sara="MjkyZmY2"},
 @{n="APK-05"; a="org.fossify.musicplayer_17"; man="PlaybackService"; cls="PlaybackService"; ara="openInputStream";
   smali="smali\org\fossify\musicplayer\playback\PlaybackService.smali"; sara="onCreate\(\)V"},
 @{n="APK-06"; a="org.fossify.notes_13";      man="BootCompletedReceiver|services.WidgetService"; cls="BootCompletedReceiver"; ara="openInputStream";
   smali="smali\org\fossify\notes\receivers\BootCompletedReceiver.smali"; sara="onReceive"},
 @{n="APK-07"; a="org.fossify.voicerecorder_20"; man="RECORD_AUDIO|RecorderService"; cls="RecorderService"; ara="openFileDescriptor";
   smali="smali\org\fossify\voicerecorder\services\RecorderService.smali"; sara="com.fossify.voicerecorder.action"},
 @{n="APK-08"; a="org.secuso.privacyfriendlydicer_101"; man="uses-permission"; cls="ShakeListener"; ara="SmsManager";
   smali="smali\org\secuso\privacyfriendlydicer\sensors\ShakeListener.smali"; sara="onSensorChanged"},
 @{n="APK-09"; a="org.secuso.privacyfriendlynotes_105"; man="permission.CAMERA|RECORD_AUDIO|PFABackupService"; cls="NotificationEventsReceiver"; ara="MediaRecorder";
   smali="smali_classes3\org\secuso\privacyfriendlynotes\receiver\NotificationEventsReceiver.smali"; sara="Running onReceive"},
 @{n="APK-10"; a="org.secuso.privacyfriendlyruler_100"; man="uses-permission|activities.SplashActivity"; cls="RulerActivity"; ara="SmsManager";
   smali="smali\org\secuso\privacyfriendlyrulerapp\activities\RulerActivity.smali"; sara="dpmm"}
)

function Baslik($no, $apk, $metin) {
  Clear-Host
  Write-Host ("=" * 90) -ForegroundColor DarkGray
  Write-Host "  ŞEKİL $no   |   $apk   |   $metin" -ForegroundColor Yellow
  Write-Host ("=" * 90) -ForegroundColor DarkGray
}
function Bekle($no) {
  Write-Host ""
  Write-Host ">>> Win+Shift+S ile SS al, Word'de 'Şekil $no' kutusuna yapıştır. Sonra buraya gelip ENTER'a bas." -ForegroundColor Green
  [void](Read-Host)
}
function Komut($yazi, [scriptblock]$is) {
  Write-Host "PS $APKDIR> $yazi" -ForegroundColor Cyan
  & $is | Out-Host
}
function DosyaGoster($yol, $desen, [int]$satir = 40) {
  Write-Host "Dosya: $yol" -ForegroundColor Cyan
  $lines = Get-Content -LiteralPath $yol -Encoding UTF8
  $hit = (Select-String -LiteralPath $yol -Pattern $desen | Select-Object -First 1).LineNumber
  if (-not $hit) { Write-Host "(aranan ifade bulunamadı: $desen)"; return }
  $m = $hit; while ($m -gt 1 -and $lines[$m-1] -notmatch '^\.method') { $m-- }
  $bas = [Math]::Max($m, $hit - 15)
  for ($i = $bas; $i -lt [Math]::Min($bas + $satir, $lines.Count + 1); $i++) {
    $renk = if ($i -eq $hit) { "Yellow" } else { "Gray" }
    Write-Host ("{0,5}: {1}" -f $i, $lines[$i-1]) -ForegroundColor $renk
  }
}

$no = 0
# ---------------- Genel şekiller
$no++
if ($no -ge $Baslangic) {
  Baslik $no "GENEL" "PyCharm'da scriptin çalışma çıktısı"
  Write-Host "Bu şekil PyCharm'dan alınacak:"
  Write-Host "  1) PyCharm'da apk_analiz.py dosyasına sağ tık -> Run"
  Write-Host "  2) Alttaki Run penceresinde çıktı bitince (BİTTİ yazısı) o pencerenin SS'ini al"
  Bekle $no
}
$no++
if ($no -ge $Baslangic) {
  Baslik $no "GENEL" "Özet tablo (Excel)"
  Write-Host "OZET_TABLO.csv Excel'de açılıyor... Tablonun tamamının SS'ini al, sonra Excel'i kapat."
  Start-Process (Join-Path $SON "OZET_TABLO.csv")
  Bekle $no
}

# ---------------- APK başına 8 şekil
foreach ($x in $APKS) {
  $n = $x.n; $a = $x.a; $apk = "$a.apk"
  $klasor = Join-Path $SON "${n}_$a"
  $etiket = "$n ($apk)"

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "aapt - kimlik bilgileri"
    Komut "aapt dump badging $apk | Select-String 'package:|sdkVersion|application-label:'" { aapt dump badging $apk | Select-String "package:|sdkVersion|application-label:" }
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "aapt - izinler"
    Komut "aapt dump permissions $apk" { aapt dump permissions $apk }
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "apktool çıktısı - AndroidManifest.xml dikkat çeken satırlar"
    $mf = Join-Path $klasor "apktool_out\AndroidManifest.xml"
    Komut "Select-String -Path ""$mf"" -Pattern ""$($x.man)""" { Select-String -LiteralPath $mf -Pattern $x.man | ForEach-Object { "{0,5}: {1}" -f $_.LineNumber, $_.Line.Trim() } }
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "apktool d - APK'nın ayrıştırılması"
    $tmp = Join-Path $env:TEMP "${a}_analiz"
    Komut "apktool d -f $apk -o $tmp" { cmd /c "apktool d -f `"$apk`" -o `"$tmp`" < nul" 2>&1 }
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "jadx-gui - sınıf incelemesi"
    Write-Host "jadx-gui açılıyor (10-20 sn sürebilir)..." -ForegroundColor Cyan
    $jadx = (Get-Command jadx-gui -ErrorAction SilentlyContinue).Source
    if (-not $jadx) { $jadx = "C:\tools\jadx\bin\jadx-gui.bat" }
    Start-Process -FilePath $jadx -ArgumentList "`"$(Join-Path $APKDIR $apk)`""
    Write-Host ""
    Write-Host "jadx açılıp yüklenince şunları yap:" -ForegroundColor White
    Write-Host "  1) Klavyede Ctrl + N tuşlarına bas (sınıf arama penceresi açılır)"
    Write-Host "  2) Şunu yaz:   $($x.cls)" -ForegroundColor Yellow
    Write-Host "  3) Listede çıkan ilk sonuca çift tıkla (kod sağda açılır)"
    Write-Host "  4) Kodda onReceive / onCreate / onStartCommand / query metodunu görünür hale getir"
    Write-Host "  5) jadx penceresinin SS'ini al (soldaki ağaç + sağdaki kod görünsün)"
    Write-Host "  (jadx'i KAPATMA, sonraki şekilde de lazım)" -ForegroundColor Magenta
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "jadx-gui - metin araması"
    Write-Host "jadx penceresine geç ve şunları yap:" -ForegroundColor White
    Write-Host "  1) Klavyede Ctrl + Shift + F tuşlarına bas (metin arama penceresi açılır)"
    Write-Host "  2) Arama kutusuna şunu yaz:   $($x.ara)" -ForegroundColor Yellow
    Write-Host "  3) Sonuçlar listelenince arama penceresinin SS'ini al"
    Write-Host "     (Sonuç çıkmazsa boş listenin SS'ini al - 'kullanılmıyor' kanıtı olur)"
    Write-Host "  4) SS'ten sonra jadx'i KAPAT" -ForegroundColor Magenta
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "Smali kodu (apktool/baksmali çıktısı)"
    DosyaGoster (Join-Path $klasor ("apktool_out\" + $x.smali)) $x.sara
    Bekle $no }

  $no++; if ($no -ge $Baslangic) {
    Baslik $no $etiket "Androguard doğrulaması (Görev 3.3)"
    $r = Get-Content -LiteralPath (Join-Path $klasor "RAPOR.txt") -Encoding UTF8
    $b = [Array]::IndexOf($r, "GÖREV 3.3 - ANDROGUARD DOĞRULAMA")
    Write-Host "Dosya: $klasor\RAPOR.txt" -ForegroundColor Cyan
    if ($b -ge 0) { $r[$b..([Math]::Min($b + 30, $r.Count - 1))] | Where-Object { $_ -notmatch "^SS İÇİN|^   (aapt|apktool) " } | Out-Host }
    Bekle $no }
}
Clear-Host
Write-Host "TÜM ŞEKİLLER BİTTİ ($no şekil). Tebrikler!" -ForegroundColor Green
