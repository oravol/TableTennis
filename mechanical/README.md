# Mekanik Tasarım – Masa Tenisi Top Makinesi

3D yazıcıyla basılacak, üç modülden oluşan mekanik tasarım. Bütün parçalar
180 × 180 mm baskı tablasına sığar (Bambu Lab A1 mini dahil).

![Genel görünüm](render_overview.png)

## Modüller

| Modül | İçerik | Bağlantı |
|---|---|---|
| **1. Gövde** | Taban plakası (4 ayaklı), pan motoru (alt), Raspberry Pi askıları (alt), 75 dişli döner tabla, 15 dişli pinyon | Döner tabla merkezde M8 cıvata + 2× 608 rulman |
| **2. Çatal (yoke)** | Sol/sağ kol, tilt motor braketi, sonsuz vida + 40 dişli çark | Kollar döner tablaya 4× M3 ile |
| **3. Atış kafası** | Sağ/sol yan plaka, 2 bağlantı kirişi, 2 BLDC + teker, top kılavuzu, besleme borusu + huni | Kafa, kollara M8 aks + 608 rulmanlarla |

Her modül diğerlerinden bağımsız olarak sökülüp değiştirilebilir. Örneğin
başka tekerlek çapı veya motor için yalnızca atış kafası, büyük bir hazne için
yalnızca huni yeniden basılır.

## Motor yerleşimi

| Motor | Konum | Aktarma | Not |
|---|---|---|---|
| **BLDC üst / alt** | Kafa sağ plakası, iç taraf; eksenler nip noktasının 46 mm üstünde/altında | Teker doğrudan motor çanına (pervane adaptörüne) | Motor delikleri dikey kanallı: teker boşluğu **±3 mm** ayarlanır |
| **NEMA 17 – pan** | Taban plakasının altı, arkada | 15:75 düz dişli (**5:1**) | Yatay ±30° |
| **NEMA 17 – tilt** | Sağ kolun arkasındaki braket | Sonsuz vida 40:1 (**kendinden kilitli**) | Dikey −10° / +25°; motor kapalıyken kafa düşmez |

Tilt ekseni, top sıkışma noktasından (nip) geçer. Böylece kafa kendi ekseni
etrafında yaklaşık dengelidir ve açı değişince topun çıkış noktası yer
değiştirmez.

![Tilt aralığı](render_tilt_range.png)

![Atış kafası](render_head.png)

![Gövde](render_base.png)

## BLDC seçimi: A2212 1000KV + 30A ESC

Türkiye'de en kolay ve en ucuz bulunan BLDC, drone/model uçaklarda kullanılan
**A2212 1000KV (XXD)** outrunner motordur.

- **Neden uygun?** 12 V'ta boşta yaklaşık 12.000 d/dk döner. 56 mm teker ile
  bu, teorik olarak 30 m/s'nin üzerinde bir yüzey hızı demektir. Masa tenisinde
  sert bir vuruş bile bu hızın altında kalır, yani motor gereğinden güçlüdür ve
  düşük gazda rahat çalışır. Mil 3,17 mm'dir; kutusundan çıkan pervane
  adaptörüne teker vidalanır. 16/19 mm M3 çapraz montaj delikleri vardır.
- **KV seçimi:** 920–1000KV alın. 1400KV ve üzeri bu iş için fazla hızlıdır.
- **ESC:** 30A, standart servo PWM girişli (SimonK / BLHeli). Yazılım ESC'yi
  1000–2000 µs darbe ile sürer.
- **Fiyatlar (Aralık 2026, KDV dahil, stok ve fiyat değişebilir):**
  - A2212 1000KV: direnc.net'te yaklaşık 397–413 TL / adet
  - 30A ESC: direnc.net'te yaklaşık 230 TL (stok durumu değişken), Robotistan'da Hobbywing 30A yaklaşık 700 TL
  - 2 motor + 2 ESC toplamı: yaklaşık **1.250–2.200 TL**

> **Güvenlik:** Baskı tekerler yüksek devirde döner. `config/machine.json`
> içinde `wheels.max_throttle = 0.7` sınırı var. Tekerleri %100 dolulukla bas,
> salgı yapıp yapmadığını düşük devirde kontrol et, çalışırken tekerlerin
> önünde durma ve gözlük kullan.

## Satın alınacak malzemeler

| Adet | Malzeme | Kullanım |
|---|---|---|
| 2 | A2212 1000KV fırçasız motor (pervane adaptörü ve çapraz montajlı) | Atış tekerleri |
| 2 | 30A ESC | BLDC sürücü |
| 2 | NEMA 17 step motor (42×42×40, 5 mm D mil, mil ≥ 22 mm) | Pan, tilt |
| 2 | TMC2209 (sessiz) veya A4988 step sürücü | Pan, tilt |
| 1 | 12 V ≥ 10 A adaptör (veya 3S LiPo) | Motorlar |
| 1 | 12 V → 5 V 3 A buck dönüştürücü | Raspberry Pi |
| 4 | 608ZZ rulman (8×22×7) | 2 pan, 2 tilt |
| 1 | M8×50 cıvata + nyloc somun + 2 pul | Pan pivotu (alttan) |
| 1 | M8×50 cıvata + 2 somun | Sağ tilt aksı (çarkı kilitler) |
| 1 | M8×25 cıvata + 1 somun | Sol tilt aksı |
| ~30 | M3 vida (6–16 mm), 4 M3 somun | Genel montaj |
| 2 | M3×6 set vida | Pinyon ve sonsuz vida mil kilidi |
| 4 | M4 vida (opsiyonel) | Tabanı masaya/plakaya sabitleme |
| ~100 mm | 50 mm PVC boru | Besleme borusu (boy = hazne kapasitesi) |
| 1 çift | 5 mm IR LED + IR fototransistör (opsiyonel) | Top sensörü |

## Baskı listesi

STL'ler `stl/` klasöründe ve baskı yönünde hazır. Destek gerekmemesi için
yönlendirildi.

| Dosya | Adet | Malzeme | Ayar önerisi |
|---|---|---|---|
| 01_base_plate | 1 | PETG / PLA+ | 0,2 mm, 4 duvar, %25 |
| 02_pan_pinion | 1 | PETG / PLA+ | 0,12 mm, %100 |
| 03_turntable | 1 | PETG / PLA+ | 0,16 mm, 5 duvar, %40 |
| 04_bearing_spacer_16 | 1 | herhangi | %100 |
| 05_arm_right, 06_arm_left | 1+1 | PETG | 0,2 mm, 5 duvar, %40 |
| 07_tilt_motor_bracket | 1 | PETG | 0,2 mm, 5 duvar, %50 |
| 08_worm_wheel_40T | 1 | PETG / PLA+ | 0,12 mm, %100 |
| 09_worm_screw | 1 | PETG / PLA+ | 0,12 mm, %100, dik basılır |
| 10_axle_spacer_6, 11_axle_spacer_4 | 1+1 | herhangi | %100 |
| 12/13_head_plate_right/left | 1+1 | PETG | 0,2 mm, 5 duvar, %50 |
| 14_head_beam | 2 | PETG | 0,2 mm, %50 |
| 15_wheel_hub | 2 | PETG | 0,16 mm, **%100**, dengeli |
| 16_tyre_TPU | 2 | TPU 95A | 0,2 mm, %100 |
| 17/18_ball_guide_left/right | 1+1 | PETG / PLA | 0,2 mm, %20; iki yarım CA/epoksi ile yapıştırılır |
| 19_hopper | 1 | PLA / PETG | 0,28 mm, 3 duvar |

`assembly_tilt+0.3mf` ve `assembly_tilt+25.3mf` dosyaları renkli montaj
görünümüdür. Bambu Studio veya Windows 3D Görüntüleyici ile açılabilir.

## Montaj sırası

1. **Taban:** Pan motorunu plakanın altından 4× M3×8 ile bağla (vida başları
   üstteki havşalara oturur). Pinyonu, alt yüzü plakadan yaklaşık 1 mm yukarıda
   kalacak şekilde mile tak ve set vidayla D yüzeyine kilitle. Raspberry Pi'yi alttaki askılara
   M2,5 vidalarla bağla.
2. **Döner tabla:** Tablaya alttan ve üstten 608 rulman bastır, arasına 16 mm
   ara burcu koy. M8×50 cıvatayı tabanın altından geçir. Plaka ile alt rulman
   arasına bir pul koy, üstte nyloc somunla boşluksuz ama serbest dönecek
   şekilde sık.
3. **Kollar:** Her kolun dış yüzüne 608 rulman bastır. Kolları M3×16 ile tablaya
   bağla (somunlar tablanın altındaki altıgen yuvalarda). Tilt braketini sağ
   kola 2× M3 ile bağla, NEMA 17'yi brakete tak. Sonsuz vidayı mile geçir ve
   set vidayla kilitle.
4. **Kafa:** BLDC'leri sağ plakaya bağla (vidalar dış yüzdeki kanallı havşalara
   girer). A2212 vidaları kısa olmalı (M3×6): uzun vida motor sargısına değer. Tekerleri lastikleriyle birlikte pervane adaptörlerine somunla tak.
   Kirişleri ve top kılavuzunu iki plaka arasına vidala.
5. **Kafayı çatala tak:**
   - **Sağ:** M8×50 cıvatanın başı kafanın içindeki altıgen yuvaya oturur.
     Cıvata sırayla 6 mm ara burcundan, rulmandan ve çarktan geçer. Çarktaki
     somun yuvasına bir somun, dışına bir kontra somun takılır.
   - **Sol:** M8×25 cıvata kolun dışından rulmana, 4 mm ara burcuna ve
     plakanın somun yuvasına girer.
6. **Sonsuz vida boşluğu:** Braketin kanallı deliklerinden motoru yukarı-aşağı
   kaydırarak vida ile çark arasındaki boşluğu ayarla.
7. **Besleme:** PVC boruyu kılavuzun soketine, huniyi borunun üstüne tak.
   Opsiyonel IR LED ve fototransistörü kılavuzun yanlarındaki 5 mm deliklere
   yerleştir (sol taraf plakadaki 6 mm delikten geçer).

## Ayarlar ve doğrulanacak ölçüler

- **Teker boşluğu:** Varsayılan 36 mm (top 4 mm sıkışır). Fazla sıkışma topu
  kırar, az sıkışma falsoyu zayıflatır. Ayar motor kanallarıyla yapılır.
- **A2212 ölçüleri:** Montaj delikleri (16/19 mm), çan uzunluğu ve adaptör
  dişi (M5 varsayıldı) motordan motora değişebilir. Motor elinize geçince
  ölçüp `generator/parts.py` içindeki `BLDC_*` ve `ADAPTER_HOLE` değerlerini
  güncelleyin.
- **Devrilme:** Dolu huni makinenin arkasında ve yüksekte durur. Tabanı ayak
  deliklerinden masaya veya ağır bir plakaya sabitleyin, ya da boruyu kısa tutun.
- **Yazılım:** `config/machine.json` bu mekaniğe göre güncellendi: pan
  44,44 adım/°, tilt 355,56 adım/° (1/16 mikroadım).

## Parametrik üretici

Bütün parçalar `generator/` klasöründeki Python koduyla üretildi. Ölçüleri
`parts.py` dosyasının başındaki sabitlerden değiştirip parçaları yeniden
üretebilirsin:

```bash
pip install numpy scipy scikit-image matplotlib
python generator/build.py
```

`build.py` her çalıştığında üç kontrol yapar:
- Tilt −10°, 0° ve +25° pozisyonlarında tüm parçalar arasında çakışma
- Topun yolu boyunca, topa değmemesi gereken parçalarla arasındaki boşluk
- STL ve 3MF dosyalarının yeniden üretimi

Bu tasarım sürümünde çakışma yok. Topun en yakın geçtiği parça sol plakadır
(4 mm).
