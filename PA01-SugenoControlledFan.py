"""============================================================================
Pemrogram : Kelompok RE-3D/5
    1. 05-Ariska Nur Rahmawati                  NIM:4.34.23.3.05
    2. 11-Haidar Faozan Azhiema                 NIM:4.34.23.3.11
    3. 17-Pudjarafi Aqil Arvin Saputra          NIM:4.34.23.3.17
    4. 23-Shafira Az Zahra Dzatin Nithaqaini    NIM:4.34.23.3.23

Proyek Akhir
PA01-SugenoControlledFan.py

Sistem Kendali Kecepatan Kipas DC Menggunakan
Fuzzy Logic Sugeno Berbasis Raspberry Pi Pico

Materi Baru:
- Raspberry Pi Pico
- Sensor DHT22
- LCD 16x2 I2C
- ADC (Analog to Digital Converter)
- Potensiometer 
- PWM (Pulse Width Modulation)
- Push Button
- Fuzzy Logic Sugeno Orde-0
- MOSFET Driver
-------------------------------------------------------------------------------
Komponen:
- Raspberry Pi Pico
- Sensor DHT22 x1
- LCD 16x2 I2C x1
- Potensiometer 10KΩ x1
- Push Button x1
- MOSFET IRLZ44N x1
- Resistor 220Ω (Gate MOSFET) x1
- Resistor 10KΩ (Pull-down MOSFET) x1
- Dioda IN4007 x1
- Fan DC 5V x1
-------------------------------------------------------------------------------
Fitur Sistem:
- Mode Otomatis menggunakan Fuzzy Logic Sugeno Orde-0
- Mode Manual menggunakan Potensiometer
- Monitoring suhu dan kelembapan DHT22
- Pengaturan kecepatan fan menggunakan PWM
- Tampilan data suhu, kelembapan, dan kecepatan fan pada LCD
- Tombol toggle Auto / Manual
-------------------------------------------------------------------------------
Variabel Input
Suhu : Dingin 0 – 30°C, Normal 25 – 35°C, Panas 30 – 50°C
Kelembapan : Kering 0 – 60%, Normal 45 – 75%, lembap 60 – 100%

Variabel Output
Kecepatan Kipas: Lambat : 70%, Sedang : 85%, Cepat  : 100%
============================================================================"""

#=== pustaka ===
from machine import Pin, ADC, I2C, PWM
from pico_i2c_lcd import I2cLcd
import dht
import time

#=== Pengesetan Awal ===
i2c = I2C(                                  #inisialisasi LCD I2C
    0,                                      #menggunakan I2C channel 0
    scl=Pin(1),                             #pin clock LCD
    sda=Pin(0),                             #pin data LCD
    freq=400000                             #kecepatan komunikasi 400 kHz (LCD lebih responsif di frekuensi ini)
)
lcd = I2cLcd(i2c, 0x27, 2, 16)              #inisialisasi LCD alamat 0x27
lcd.clear()                                 #membersihkan tampilan LCD
sensor = dht.DHT22(Pin(15))                 #DHT22
button = Pin(2, Pin.IN, Pin.PULL_UP)        #Push Button (pin input, pin pull up aktif saat LOW)
pot = ADC(26)                               #Potensiometer
fan = PWM(Pin(16))                          #inisialisasi PWM fan pada GP16
fan.freq(25000)                              #frekuensi PWM 1 kHz (Fan masih bisa merespon PWM dengan baik. kalo pake 100Hz misal nanti fan bisa bunyi, kalo kegedean mosfet bekerja lebih keras)
auto_mode = True                            #mode awal sistem otomatis
last_button = 1                             #status tombol sebelumnya 
last_mode = auto_mode                       #penyimpan mode sebelumnya

#Membership Function Suhu
def dingin(t):                              #Kurva turun: semakin rendah suhu, semakin "dingin"
    if t <= 25:                             #suhu <= 25°C dianggap dingin
        return 1                            #pasti dingin, derajat keanggotaan maksimal, derajat keanggotaan = 100%
    elif t < 30:                            #turun linear, semakin mendekati 30 semakin "tidak dingin"
        return (30 - t) / 5
    return 0                                #sudah tidak dingin sama sekali
def normal_temp(t):                         #Kurva segitiga: puncak di t=30 (µ=1.0), turun ke dua sisi
    if 25 < t < 30:                         #Sisi kiri naik: t=27 → (27-25)/5 = 0.4
        return (t - 25) / 5                 #Sisi kanan turun: t=32 → (35-32)/5 = 0.6
    elif 30 <= t < 35:                      #Di luar rentang 25–35°C → tidak normal (µ = 0.0)
        return (35 - t) / 5
    return 0
def panas(t):                               #Kurva naik: semakin tinggi suhu, semakin "panas"                              
    if t <= 30:                             
        return 0                            #Suhu ≤ 30°C → belum panas sama sekali (µ = 0.0)
    elif t < 35:                            
        return (t - 30) / 5                 #transisi ke panas,  naik linear
    return 1                                #pasti panas (µ = 1.0), derajat keanggotaan maksimal, derajat keanggotaan = 100%

#Membership Function Kelembapan
def kering(h):                              
    if h <= 45:
        return 1                            #Kelembapan ≤ 45% → pasti kering (µ = 1.0)
    elif h < 60:                            
        return (60 - h) / 15                #Kelembapan 45–60% → kering sebagian, Contoh: h=50 → (60-50)/15 = 0.667
    return 0                                #Kelembapan ≥ 60% → tidak kering (µ = 0.0)
def normal_hum(h):                          #Kurva segitiga: puncak di h=60 (µ=1.0)
    if 45 < h < 60:
        return (h - 45) / 15                #Sisi kiri naik: h=52 → (52-45)/15 = 0.467
    elif 60 <= h < 75:
        return (75 - h) / 15                #Sisi kanan turun: h=65 → (75-65)/15 = 0.667
    return 0                                #Di luar rentang 45–75% → tidak normal (µ = 0.0)
def lembap(h):                              #Kurva naik: semakin tinggi kelembapan, semakin "lembap"
    if h <= 60:
        return 0                            #Kelembapan ≤ 60% → belum lembap (µ = 0.0)
    elif h < 75:
        return (h - 60) / 15                #Kelembapan 60–75% → lembap sebagian, Contoh: h=65 → (65-60)/15 = 0.333
    return 1                                #Kelembapan ≥ 75% → pasti lembap (µ = 1.0)

def sugeno(temp, hum):                      #Fuzzy Sugeno
    d  = dingin(temp)                       #µ suhu dingin,  rentang 0.0–1.0
    n  = normal_temp(temp)                  #µ suhu normal,  rentang 0.0–1.0
    p  = panas(temp)                        #µ suhu panas,   rentang 0.0–1.0

    k  = kering(hum)                        #µ hum kering,   rentang 0.0–1.0
    nh = normal_hum(hum)                    #µ hum normal,   rentang 0.0–1.0
    l  = lembap(hum)                        #µ hum lembap,   rentang 0.0–1.0
    rules = [
    #Operator AND diimplementasikan dengan fungsi min()
        (min(d, k),  30),                   # IF Dingin  AND Kering  THEN PWM 25% (lambat) 
        (min(d, nh), 30),                   # IF Dingin  AND Normal  THEN PWM 25% (lambat)
        (min(d, l),  60),                   # IF Dingin  AND Lembap  THEN PWM 60% (sedang)
        (min(n, k),  60),                   # IF Normal  AND Kering  THEN PWM 60% (sedang)
        (min(n, nh), 60),                   # IF Normal  AND Normal  THEN PWM 60% (sedang)
        (min(n, l),  90),                  # IF Normal  AND Lembap  THEN PWM 90% (cepat)
        (min(p, k),  90),                  # IF Panas   AND Kering  THEN PWM 90% (cepat)
        (min(p, nh), 90),                  # IF Panas   AND Normal  THEN PWM 90% (cepat)
        (min(p, l),  90),                  # IF Panas   AND Lembap  THEN PWM 90% (cepat)
    ]
    
    #Defuzzifikasi: Weighted Average. Rumus: z* = Σ(αi × zi) / Σ(αi)
    atas = 0                                #akumulator pembilang  → Σ(αi × zi)
    bawah = 0                               #akumulator penyebut   → Σ(αi)
    
    #alpha = firing strength = MIN(µ_suhu, µ_kelembapan)
    #z = output konstanta (Sugeno Orde-0)
    # Operator AND diimplementasikan dengan fungsi min()
    for alpha, z in rules:
        atas += alpha * z                   #tambahkan bobot × output ke pembilang
        bawah += alpha                      #tambahkan bobot ke penyebut
    if bawah == 0:
        return 0                            #hindari pembagian nol (semua rule α=0)
    return atas / bawah                     #hasil akhir: kecepatan kipas dalam persen (%)

def set_fan(percent):                       #Mengatur kecepatan kipas DC via sinyal PWM 16-bit
    if percent < 0:
        percent = 0
    if percent > 100:
        percent = 100
    duty = int(percent * 65535 / 100)       #Konversi persen → nilai PWM 16-bit. Rumus: duty = percent/100 × 65535. int() membulatkan ke bawah karena duty_u16 hanya menerima bilangan bulat
    fan.duty_u16(duty)                      #Kirim nilai duty cycle ke pin PWM kipas

#=== Program Utama ===
print("================================")
print("SMART FAN SUGENO ORDE-0 CONTROL")
print("Kelompok RE-3D/5")
print("Button = Toggle Auto / Manual")
print("================================")

while True:                                 #loop utama, berjalan terus-menerus
    try:                                    #Baca DHT22
        sensor.measure()
        temp = sensor.temperature()
        hum = sensor.humidity()
    except:                                 #try-except untuk menangani kegagalan baca sensor (checksum error, dll)
        temp = 0
        hum = 0
    current = button.value()                #membaca status tombol
    if current == 0 and last_button == 1:   #deteksi tombol ditekan
        auto_mode = not auto_mode           #ubah mode auto/manual
        lcd.clear()                         #hapus tampilan LCD
        time.sleep_ms(5)                    #delay stabilisasi LCD
        lcd.move_to(0,0)                    #posisi baris pertama
        lcd.putstr("MODE CHANGED")          #tampilkan informasi mode
        lcd.move_to(0,1)                    #posisi baris kedua
        if auto_mode:
            lcd.putstr("AUTO MODE")         #tampilkan mode otomatis
            print(">>> AUTO MODE <<<")      
        else:
            lcd.putstr("MANUAL MODE")       #tampilkan mode manual
            print(">>> MANUAL MODE <<<")
        time.sleep(1)                       #delay tampilan mode
    last_button = current                   #simpan status tombol
    if auto_mode != last_mode:              #Jika mode berubah
        lcd.clear()                         #LCD dibersihkan
        time.sleep_ms(5)
        last_mode = auto_mode               #Untuk mendeteksi perubahan mode Auto dan Manual
    if auto_mode:                           #mode fuzzy otomatis
        fan_speed = sugeno(temp, hum)       #Panggil fungsi Sugeno dengan input suhu & kelembapan
        set_fan(fan_speed)                  #Kirim sinyal PWM ke kipas sesuai hasil Sugeno
        pwm_8bit = int(fan_speed * 255 / 100)#Konversi persen ke skala 8-bit (0-255) HANYA untuk keperluan tampilan di LCD/serial
        fan_voltage = 5 * fan_speed / 100   #Estimasi tegangan efektif fan berdasarkan duty cycle PWM, V_rata-rata = Vsuplai × (duty cycle/100), bukan hasil pengukuran langsung
        lcd.move_to(0,0)                    #Pindah kursor LCD ke kolom 0, baris 0 (baris atas)
        lcd.putstr(
            "T:{:2.0f} H:{:2.0f} V:{:.1f} ".format(     #{:2.0f} = tampilkan angka lebar 2 digit, 0 desimal. Contoh: temp=28.4 → "28", hum=65.1 → "65"
                temp,                                   # {:.1f} = 1 angka desimal tanpa lebar tetap (untuk tegangan, presisi lebih penting dari lebar)
                hum,
                fan_voltage
            )
        )
        lcd.move_to(0,1)                    #Pindah kursor LCD ke kolom 0, baris 1 (baris bawah)
        lcd.putstr(
            "F:{:3.0f}% P:{:3d}      ".format(    #{:3.0f} = lebar 3 digit, 0 desimal. Contoh: fan_speed=57.6 → "FAN: 58%". Spasi di belakang untuk menghapus sisa karakter lama
                fan_speed,                        #{:3d} = lebar tetap 3 digit untuk integer, menjaga alignment PWM 8-bit (0-255) di LCD
                pwm_8bit
            )
        )
        print(
            "AUTO | Temp={:.1f}C | Hum={:.1f} | PWM={}%".format(    #cetak status mode auto ke serial monitor untuk debugging
        temp,
        hum,
        fan_speed,
        pwm_8bit
        )
    )
    else:                                   
        adc = pot.read_u16()                #Baca nilai ADC dari potensiometer
        fan_speed = adc * 100 / 65535       #konversi nilai ADC ke persen. Contoh: adc=32767 → 32767×100/65535 ≈ 50%
        set_fan(fan_speed)                  #kirim sinyal PWM ke kipas sesuai posisi potensio
        pwm_8bit = int(fan_speed * 255 / 100)#Konversi persen ke skala 8-bit (0-255) HANYA untuk keperluan tampilan di LCD/serial
        fan_voltage = 5 * fan_speed / 100   #Estimasi tegangan efektif fan berdasarkan duty cycle PWM, V_rata-rata = Vsuplai × (duty cycle/100), bukan hasil pengukuran langsung
        lcd.move_to(0,0)                    #Pindah kursor ke baris atas LCD
        lcd.putstr(
            "T:{:2.0f} H:{:2.0f} V:{:.1f} ".format(
                temp,
                hum,
                fan_voltage
            )
        )
        lcd.move_to(0,1)                    #Pindah kursor ke baris bawah LCD
        lcd.putstr(
            "F:{:3.0f}% P:{:3d}     ".format(
                fan_speed,                   #Tampilkan kecepatan kipas dari potensio
                pwm_8bit
            )
        )
        print(
            "MAN | Temp={:.1f}C | Hum={:.1f}% | PWM={}".format(	#cetak status mode auto ke serial monitor untuk debugging
        temp,
        hum,
        fan_speed, 
        pwm_8bit
        )
    )
        
    time.sleep(0.2)                         #delay 200ms agar tidak membebani CPU dan DHT22 (DHT22 butuh jeda min ~2s antar baca, tapi loop tetap jalan cepat untuk responsivitas tombol/potensio)



