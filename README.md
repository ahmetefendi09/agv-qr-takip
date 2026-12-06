# AGV QR Takip

Kameradan gördüğü QR kodu takip eden, enkodersiz (açık çevrim) iki tekerlekli bir robot. Bilgisayardaki Python programı kameradan görüntü alır, QR'ın görüntüdeki **boyutuna ve konumuna** göre sol/sağ motor hızını hesaplar ve seri port üzerinden Arduino Mega'ya gönderir. Arduino, iki BTS7960 motor sürücüsüyle motorları sürer.

QR'ın içindeki yazı kullanılmaz. Önemli olan QR'ın okunabilmesidir.

## Nasıl çalışır

- QR sağda kalırsa robot sağa, solda kalırsa sola döner.
- QR yaklaştıkça (görüntüde büyüdükçe) hız düşer, belirlenen boyuta gelince robot durur.
- QR görünmüyorsa robot durur (`<0,0>` gönderilir).
- Arduino 500 ms komut alamazsa motorları kendiliğinden durdurur (güvenlik).

## Donanım

- Arduino Mega 2560
- 2 adet BTS7960 motor sürücü
- 2 adet DC motor, motor beslemesi (akü)
- Kamera yayını (telefon uygulaması vb.), varsayılan adres: `http://127.0.0.1:8080/video`

### Pin bağlantıları

| Arduino pini | BTS7960 girişi |
|---|---|
| 5 | Sol RPWM |
| 6 | Sol LPWM |
| 22 | Sol R_EN |
| 23 | Sol L_EN |
| 9 | Sağ RPWM |
| 10 | Sağ LPWM |
| 24 | Sağ R_EN |
| 25 | Sağ L_EN |

Arduino GND ile iki sürücünün GND'si ortak olmalıdır. Sürücülerin mantık tarafına 5V verilmeli, motor gücü B+ / B- girişlerine bağlanmalıdır.

## Kurulum (Fedora)

    sudo dnf install python3-opencv python3-numpy python3-pyserial
    sudo usermod -aG dialout $USER

`usermod` sonrası oturumu kapatıp açın. Seri porta erişim için gerekir.

### Arduino

`arduino/agv_qr_takip/agv_qr_takip.ino` dosyasını Arduino IDE ile açın.

- Board: Arduino Mega or Mega 2560
- Processor: ATmega2560
- Port: `/dev/ttyUSB0` (CH340'lı klonlar) veya `/dev/ttyACM0`

Yükleme sırasında Python programı kapalı olmalıdır.

## Çalıştırma

    python3 agv_qr_takip.py

Çıkmak için kamera penceresinde **Esc** tuşuna basın. Program kapanırken motorlara dur komutu gönderilir.

## Ayarlar

`agv_qr_takip.py` başındaki değerler:

| Değer | Anlamı |
|---|---|
| `DUR_PX` | QR bu genişliğe (piksel) ulaşınca robot durur |
| `UZAK_PX` | QR bu genişlikteyken en yüksek hıza çıkılır |
| `MIN_PWM` | Yakındayken kullanılan en düşük motor değeri |
| `MAX_PWM` | Uzaktayken kullanılan en yüksek motor değeri |

Arduino tarafındaki `MAX_SAFE_PWM`, Python'daki `MAX_PWM + 10` değerinden büyük veya eşit olmalıdır. Aksi halde Arduino fazlasını kırpar.

## Seri protokol

Python her karede şu formatta bir satır gönderir (115200 baud):

    <sol_pwm,sag_pwm>

Örnek: `<110,100>`

## Güvenlik

İlk denemeleri tekerlekler havadayken yapın. Yüksek PWM değerlerinde robot hızlı hareket eder.

## Sorun giderme

- **Motorlar dönmüyor:** Mega'daki RX ledi veri geldiğinde yanıp sönmelidir. Sönükse port yanlış ya da sketch yüklenmemiş olabilir. Ardından motor gücünü, ortak GND'yi ve PWM kablolarını kontrol edin.
- **Permission denied:** Kullanıcı `dialout` grubunda değil, bkz. kurulum.
- **Upload sırasında `not in sync`:** İşlemcinin ATmega2560 seçili olduğunu kontrol edin, gerekirse yükleme başlarken RESET tuşuna basın.
- **Robot hemen duruyor:** `DUR_PX` değeri çok küçük olabilir. QR'ı durmasını istediğiniz mesafeye tutup ekrandaki piksel değerini okuyun.
