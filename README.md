# Masa Tenisi Top Makinesi

Raspberry Pi 4 ile kontrol edilen, 2 BLDC + 2 NEMA 17 motorlu top atma makinesi.
Kontrol birimi daha sonra Pi Zero veya ESP32 ile değiştirilebilecek şekilde
katmanlı tasarlandı.

## Motorlar ve görevleri

| Motor | Görev | Sürücü |
|---|---|---|
| BLDC #1 | Üst atış tekerleği | ESC (50 Hz servo PWM, 1000–2000 µs) |
| BLDC #2 | Alt atış tekerleği | ESC |
| NEMA 17 #1 | Yatay yön (pan / sağ-sol) | STEP/DIR/EN (A4988, DRV8825, TMC2209…) |
| NEMA 17 #2 | Dikey açı (tilt / yukarı-aşağı) | STEP/DIR/EN |

Besleme motoru yoktur: toplar hazneden **yerçekimiyle** tekerleklere düşer.

## Besleme ve atış döngüsü

Makine topun ne zaman geleceğini belirleyemez, yalnızca algılayabilir. Her
atış için döngü şöyledir:

1. Moddan sıradaki atışı üret (tip, hız, falso, yatay ve dikey açı)
2. Tekerlek hızlarını ayarla, yeni hıza oturmasını bekle
3. Pan ve tilt eksenlerini hedef açıya getir
4. Bekle:
   - **Top sensörü varsa** (`ball_sensor.enabled: true`): top geçene kadar.
     Her top bir atış sayılır, sonraki ayar top geçince başlar.
   - **Sensör yoksa:** `shot_interval` saniye. Ayarlar zamanla değişir ve
     hangi topun hangi ayarla atıldığı bilinmez.

**Önemli:** Toplar ayar sırasında (tekerlekler hız değiştirirken ya da
eksenler dönerken) gelirse ara değerlerle atılır. Karışık ve değişken
yerleşimli modlarda bu durum belirgindir. Toplar arası süre, tekerleklerin
oturma süresi ile eksen hareket süresinin toplamından uzun olmalıdır. Bunu
mekanik olarak sağlamanın yolu hazne çıkışını daraltmak ya da ileride basit
bir kapı (servo/solenoid) eklemektir. Kapı eklenirse yalnızca HAL'e bir
`BallGate` sürücüsü ve döngüye "kapıyı aç" adımı eklenir.

**Falso nasıl oluşuyor?** İki tekerlek arasındaki hız farkıyla:

| Mod | Tekerlekler |
|---|---|
| Düz top | üst = alt |
| Topspin (ileri falso) | üst > alt |
| Backspin (kesme) | alt > üst |
| Karışık | Her topta seçili tiplerden rastgele biri |

Hesap `ballmachine/core/spin.py` içinde. Ortalama tekerlek hızı topun hızını,
hız farkı falsoyu belirler.

## Mimari

```
 Ön yüzler           PC arayüzü (pc_gui.py)      [ileride] LCD + rotary encoder
                              │ TCP / JSON satırları          │ doğrudan çağrı
 Komut katmanı      protocol/commands.py  ──── tüm ön yüzler aynı komutları kullanır
                              │
 Kontrol            core/machine.py   (çalışma döngüsü, güvenlik, zamanlama)
                              │
 Mantık             core/modes.py  core/spin.py   (platformdan bağımsız)
                              │
 Donanım (HAL)      hal/interfaces.py  ─┬─ hal/sim.py   (PC'de simülasyon)
                                        ├─ hal/rpi.py   (Pi 4 / Pi Zero, pigpio)
                                        └─ [ileride] ESP32 backend'i
```

- **`core/modes.py` ve `core/spin.py`** yalnızca `math`/`random` kullanır
  (dataclass, typing ve harici kütüphane yok). Bu sayede ESP32'de MicroPython
  ile değiştirilmeden çalışabilir.
- **HAL**, kontrol birimine özel tek katmandır. Yeni bir kontrol birimi, yeni
  bir backend demektir. Mod ve kontrol mantığı değişmez.
- **Komut katmanı** taşıma katmanından bağımsızdır. TCP, seri port ya da LCD
  menüsü aynı `handle()` fonksiyonunu çağırır.

## Klasör yapısı

```
ballmachine/
  config.py            konfigürasyon yükleme
  core/                spin.py, modes.py, machine.py
  hal/                 interfaces.py, sim.py, rpi.py
  protocol/            commands.py, server.py, client.py
config/machine.json    pinler, mekanik ve güvenlik ayarları
run_machine.py         makineyi + komut sunucusunu başlatır
pc_gui.py              PC kontrol arayüzü (Tkinter)
tests/                 birim ve entegrasyon testleri
```

## Hızlı başlangıç

### PC'de simülasyon (donanım gerekmez)

```bash
python run_machine.py --backend sim      # 1. terminal
python pc_gui.py                         # 2. terminal → 127.0.0.1:5555'e bağlan
python -m unittest discover -s tests     # testler
```

Python 3.8+ yeterli, ek paket gerekmez.

### Raspberry Pi 4 üzerinde

```bash
sudo apt install pigpio python3-pigpio
sudo systemctl enable --now pigpiod
python3 run_machine.py --backend rpi
```

PC'de `pc_gui.py` ile Pi'nin IP adresine (port 5555) bağlan. Kodu Pi'ye
göndermek için Tailscale + `rsync` ya da VS Code Remote-SSH kullanılabilir:

```bash
rsync -avz --exclude __pycache__ ./ pi@raspberrypi:~/table_tennis_project/
```

## Pin ataması (BCM, varsayılan)

| Sinyal | GPIO |
|---|---|
| ESC üst | 18 |
| ESC alt | 19 |
| Pan STEP / DIR / EN | 5 / 6 / 26 |
| Tilt STEP / DIR / EN | 23 / 24 / 25 |
| Top sensörü (opsiyonel, aktif-düşük) | 17 |

Tümü `config/machine.json` içinden değiştirilebilir. **ESC ve sürücü
lojik seviyeleri 3,3 V ile uyumlu olmalı. Motor güç kaynağının toprağı Pi'nin
toprağıyla birleştirilmeli.**

## Komut protokolü

TCP üzerinden her satır bir JSON nesnesi, cevap da tek satır JSON'dur.

```json
{"cmd": "set_mode", "mode": "mixed"}
{"cmd": "set", "settings": {"speed": 60, "spin": 40, "tilt_center": 8,
                            "pan_placement": "alternate", "pan_spread": 15}}
{"cmd": "start"}   {"cmd": "stop"}   {"cmd": "estop"}   {"cmd": "status"}
```

Ayarlar: `speed` (0–100), `spin` (0–100), `shot_interval` (sn, sensör
yokken), `pan_center` / `pan_spread` / `pan_placement`, `tilt_center` /
`tilt_spread` / `tilt_placement` (derece; yerleşim `fixed` | `alternate` |
`random`), `mix` (karışık modda kullanılacak tipler), `speed_jitter`.

## Güvenlik davranışları

- **ACİL STOP:** Tekerlek gazları hemen sıfırlanır ve step sürücüler serbest bırakılır. Bundan sonra eksen konumları güvenilir değildir (homing gerekir).
- **Normal durdurma:** Tekerlekler durur, step motorlar enerjili kalır. Böylece tilt ekseni kafanın ağırlığıyla düşmez ve konum kaybolmaz.
- **Bağlantı kopunca durma:** Son istemci ayrılırsa makine durur (`safety.stop_on_disconnect`).
- **Değişim aralığı sınırı:** `shot_interval`, `safety.min_shot_interval` değerinin altına inemez.
- **Açı sınırları:** Pan ve tilt hareketleri `min_deg` / `max_deg` aralığında sınırlanır.
- **ESC hazırlama:** İlk başlatmada ESC'ler minimum gazla silahlandırılır.

## Mekanik notlar

- **Tilt ekseni** kafanın ağırlığını taşır. Motor enerjisizken eksenin
  düşmemesi için sonsuz dişli ya da trapez mil gibi kendini kilitleyen bir
  aktarım tercih edilmeli.
- **Tekerleklerin oturma süresi** (`wheels.spinup_seconds`) tekerlek ataleti
  ve ESC'ye bağlıdır, ölçülerek ayarlanmalı. Karışık modda ulaşılabilecek
  top sıklığını bu süre belirler.

## Mekanik

3D baskı parçaları, montaj görselleri, malzeme listesi ve BLDC seçimi
`mechanical/` klasöründe (`mechanical/README.md`). Kısaca: BLDC olarak
A2212 1000KV + 30A ESC, pan için 5:1 düz dişli, tilt için 40:1 kendinden
kilitli sonsuz vida.

## Yol haritası

- [ ] Mekanik değerlerin ölçülmesi: `steps_per_degree` (pan/tilt), açı sınırları, `spinup_seconds`
- [ ] Pan ve tilt için limit switch ve başlangıçta sıfırlama (homing)
- [ ] Top sensörünün (IR bariyer) yerleşimi ve testi
- [ ] Step motorlar için hızlanma/yavaşlama rampası
- [ ] ESC kalibrasyonu, isteğe bağlı tekerlek RPM geri beslemesi (tako/hall)
- [ ] Top bitti uyarısı (sensörde uzun süre top gelmemesi)
- [ ] Gerekirse hazne çıkışına basit bir kapı (servo/solenoid)
- [ ] LCD + rotary encoder menüsü (`protocol/commands.handle()` üzerinden)
- [ ] Pi'de açılışta otomatik başlatma (systemd servisi)
- [ ] Pi Zero denemesi (aynı `rpi` backend'i), ESP32 için MicroPython backend'i
