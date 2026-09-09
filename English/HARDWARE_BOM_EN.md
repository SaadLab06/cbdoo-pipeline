# CBDOO — Hardware BOM (verified research, July 2026)

> Method: 8 subsystems researched in parallel (web, FR/EU market), then each recommendation **cross-verified by a second agent** (product existence + price ±40%). Verdict: 8/8 plausible. Prices incl. VAT (TTC) unless marked excl. VAT (HT); AliExpress/USD prices fluctuate ±30%.

---

## Budget summary — the project's first cost estimate

| Block | Contents | Range |
|---|---|---:|
| **Phase 1 — stations** (priority 1) | Labeller + printer, 5 scales, QR scanners, shipping station, indicator lights | **~€5,300 – 6,000** |
| **Phase 2 — the train** (priority 2) | Conveyors, pneumatics, automatic weighing station, 130-bin gantry sorter | **~€2,400 – 3,300** |
| **Software** | n8n, Mosquitto, ESPHome, raw ZPL: open source | **~€16** (2× Fully Kiosk PLUS) |
| **TOTAL complete line** | | **≈ €7,700 – 9,300** |

*Compare this to the cost of a single industrial print-and-apply labelling station (~€23,000) or a dynamic checkweigher sorter (unusable anyway: ±0.2 g at best in China, ±0.05–0.08 g on a five-figure European EMFC — static weighing at 0.01 g is confirmed as the right choice).*

---

## 1. Labelling (steps 2 + 5) — **~€2,450**

**Recommendation: Zebra ZD421t 300 dpi Ethernet (~€650) + DTM/Primera PL400e Pouch Labeler (€1,795 MSRP, dtm-print.eu).**

| Option | Price | Notes |
|---|---:|---|
| ✅ Zebra ZD421t 300dpi + **PL400e** | ~€2,450 | The PL400e is an applicator **designed for flat pouches**: widths 81–229 mm (covers 85/110/130), zip/euro-hole OK, 1,300 labels/h, tool-free adjustment, 3-year EU warranty. The Monday peak clears in <30 min |
| Zebra ZD421t + Zonesun ZS-TB180 | ~€1,600–1,950 | Semi-automatic hand-placed, 20–40 pcs/min |
| Zonesun ZS-TB180PBF (friction feeder) | ~€2,600–2,800 | Automatic feeding from a stack — **gusset risk** (double-feed), require testing |
| ADR LAB510-COF (turnkey EU) | ~€12,500–13,500 | 4,000 pouches/h — oversized; integrated print-and-apply variant ~€23,000 |

- The Zebra prints QR codes in native ZPL (`^BQN`) driven by n8n over **TCP port 9100** — direct integration, zero driver.
- ⚠️ Caveats: (1) send sample pouches of all 3 formats for a placement test **before purchase** (all 3 documents already require this); (2) in variable-data mode, a wasted label desynchronises the roll → the downstream QR scanner (already planned) acts as a safeguard; (3) 300 dpi required if fine CBD legal text appears on the front label.

## 2. Filling scales ×4 (step 10) — **~€600 – 1,450**

**Recommendation: KERN PCB 1000-2 (1200 g × 0.01 g) + KUP-03 USB adapter — ~€290–350/unit, ~€1,200–1,400 for 4.**

| Option | Price/unit | Notes |
|---|---:|---|
| ✅ KERN PCB 1000-2 + KUP-03 | ~€290–350 | **Publicly documented KCP protocol** (`SIR` command = continuous stream + remote tare), EU supply chain. ⚠️ The current "IoT-Line" generation **no longer has built-in RS-232** — the KUP module (~€67–80) is mandatory |
| 💡 G&G JJ1000B (test first) | ~€100–150 | RS-232 **standard**, protocol in the public manual (gandg.de), German vendor. **Buy 1 test unit**: if the stream parses well, the fleet costs half the price |
| Radwag WTC 600/2000 | ~€424–500 | 2 s stabilisation, 2×RS232+2×USB standard, best-documented protocol — the premium option |
| Ohaus Scout SPX222 + RS232 kit | ~€460–570 | ~1 s stabilisation (the fastest) but interfaces are a paid option |

## 3. Double-check scale (step 17) — **~€500 – 550**

**Recommendation: Radwag WTC 600 (600 g × 0.01 g) — €423.60 incl. VAT (shop.radwagfrance.fr) + DIY vibration decoupling (~€70–120).**

- The only scale under €500 combining: **2 s** stabilisation (the constraint of the 3–4 s cycle), 128×128 mm pan (the dead 250×150 platform bolts onto it), RS232 + USB-A + USB-B standard, documented continuous stream ~10 readings/s (CBCP protocol), French office (Cholet).
- Decoupling: granite slab (marble-cutter offcut, 20–40 kg) on sorbothane feet + 3-sided plexi windshield — **instead of** the €882 KERN YPS-05 anti-vibration plate.
- ⚠️ Linearity ±0.02 g ⇒ realistic field tolerance ±0.03–0.05 g: catches any reference or filling error, but this is not absolute metrological 0.01 g (class II e=0.1 g is the DGCCRF reference for prepackaged goods anyway).
- Pusher: v1 recommends **2× DS3218/DS3225 servos** (~€30–50 all-in, direct PWM from ESP32); pneumatic upgrade (2× MAL16 cylinders + solenoid valves + quiet compressor) if wear appears. Electric micro-cylinders are **disqualified** (10–30 mm/s: missed cycle).

## 4. QR scanners — **~€190 – 230**

**Recommendation: Newland FM430 Barracuda (€137.77 at Logiscenter.eu) at the weighing station + GROW GM805-L module (~€15, AliExpress) on the gantry + wired 2D handheld scanner Tera/NETUM (~€35) at shipping.**

| Option | Price | Notes |
|---|---:|---|
| ✅ Newland FM430 (main fixed station) | €138–178 | Megapixel sensor, Sense mode (IR auto-trigger), USB virtual-COM, 15 mil QR read from 40 to 210 mm, 5-year warranty — 1/3 the price of the Zebra DS457 (~€400–520) |
| ✅ GM805-L embedded (gantry bin) | €10–18 | 3.3/5 V TTL UART **direct on ESP32**, reads 7–50 cm, continuous/auto-sense modes |
| ✅ Wired 2D handheld scanner | €30–45 | Must be a **2D imager** (not 1D laser); wired = no battery failure on Monday |
| Datalogic Matrix 120 (industrial) | €830+ | Read on the move without stopping — pointless here, the pouch stops for weighing |

- ⚠️ The real risk is the **glossy film glare**, not the decoder: mount the scanner at ~15° off perpendicular, QR on the matte label area, quiet zone ≥4 modules. Validate on your actual pouches.

## 5. Conveyors + pneumatics + sensors + IO — **~€700 – 1,000**

**Recommendation:**

| Item | Choice | Price |
|---|---|---:|
| Belt 1 (buffer, flat) | VEVOR 1500×198 mm stainless steel, speed 0–25 m/min (vevor.fr) | ~€251 |
| Belt 2 (rough-top) | Alibaba/AliExpress vendor small conveyor, grip belt on request — VEVOR has no rough-top | ~€250–350 |
| Complete pneumatics | 2× MAL16 cylinders + 4V210-08 24V solenoid valves + bellows suction cups + CV-10HS venturi (Airtac clones from AliExpress) | < €80 |
| Quiet compressor | IMPLOTEX 480 W, 48 dB, 9 L (⚠️ actual price ~€180–239, not 140) | ~€180–240 |
| Photocells | E3F-DS30C4 M18 NPN adjustable 10–30 cm, ×4 | ~€8/unit |
| **IO brain** | **Waveshare ESP32-S3-ETH-8DI-8RO**: DIN rail, 8 opto inputs 24 V + 8 relays 10 A + RS485 + Ethernet — accepts NPN sensors and drives solenoid valves/belts natively | ~€50–65 |

- Festo/SMC equivalent of the pneumatics kit: €400+ — the Airtac clone is sufficient at this throughput.
- ⚠️ The VEVOR's speed controller is an AC dimmer **with no external command input**: start/stop sequencing goes through a relay/SSR (acceptable at 300/day), or retrofit a DC/stepper motor later.

## 6. 130-bin gantry sorter (step 21) — **~€1,300 – 2,000 complete**

**Recommendation: DIY V-slot build, OpenBuilds ACRO architecture scaled to 2.7 × 2.0 m.**

| Item | Choice | Price |
|---|---|---:|
| XY mechanics | 2040/2060 V-slot custom-cut rails + plates + GT2 belts (BulkMan 3D, à la carte — the ACRO kit stops at 1500×1500) | ~€300–450 |
| Motors | 2× NEMA23 3 Nm + DM542T (Y, dual-X) + **1× closed-loop CL57T on the long X axis** (one lost step = all subsequent orders mis-sorted) | ~€200–260 |
| Controller | **Elecrow 6x CNC FluidNC** (ESP32, ~$49): G-code over USB **and WiFi Telnet/WebSocket** → n8n resolves order → bin coordinates → streams the move | ~€50 |
| Bin dropper | DS3225 25 kg·cm servo + 3D-printed dropper + embedded GM805-L | ~€35 |
| Structure | 4040 aluminium profile (Motedis/Systeal FR — >2 m = freight) | ~€150–250 |
| Bins | 130× 3.5 L spout bins (~150×230×125 mm) in lots of 25–48 (Manutan/SOS Rayonnages) — matrix pitch ~207×200 mm OK | ~€200–390 |
| LED per bin | WS2812B 30 LED/m ×3 rolls + **dedicated ESP32 running WLED** (REST/UDP API called by n8n) — decoupled from motion | ~€60–75 |
| Power supply + cable chain | Mean Well LRS-350-24 + 5 V LED supply + 6 m cable chain 10×20 | ~€110–130 |

- Alternatives: complete ACRO 1515 kit (~€400–650) as a **half-scale validation prototype**; or 3 pre-assembled FUYU linear modules (~€1,000–1,300 for the motion alone) to save assembly time.

## 7. Shipping station (steps 24–29) — **~€850 – 1,000**

| Item | Choice | Price |
|---|---|---:|
| Tablets ×2 (filling + shipping) | Samsung Galaxy Tab A9+ 11" (from ~€133 on idealo) + shockproof case | ~€310–470 |
| Carrier label printer | Zebra GK420d **refurbished** €238.80 incl. VAT (UltraTactile.fr, 1-year warranty) — native ZPL, generic 2–3 cent rolls. *New alternative: ZD220d ~€175–230 incl. VAT, 2-year warranty* | ~€175–240 |
| A4 packing-slip printer | Brother HL-L2400DW mono laser, duplex, WiFi | ~€105–127 |
| Boom-arm webcam | Logitech C920s (UVC, zero driver, direct `getUserMedia`) + NEEWER C-clamp articulated boom arm 90 cm | ~€95–130 |
| USB foot pedal | PCsensor FS2007U1/FS2020U1 — HID keyboard, mapped to F13, hands-free | ~€20–32 |
| Handheld scanner | (counted in section 4) | — |

- ⚠️ Check the format of the carrier labels output by n8n (Colissimo/Chronopost/GLS): if PDF-only → print via the Zebra's Windows driver (OK but test the 203 dpi rendering).

## 8. Software stack — **~€16 + €0/month**

**Recommendation (all open source, all self-hosted on the workshop mini-PC):**

```
Store ─payment webhook→ n8n (Docker, self-hosted, €0)
        Shopify: native 'orders/paid' node · Woo: order.updated filtered status=processing
        Presta: community node n8n-nodes-prestashop8 (real, MIT, maintained) + daily polling reconciliation
n8n ─HTTP→ Python line service (a single Windows service):
        · Raw ZPL templates (QR = ^BQN) → printers over TCP 9100 / RAW spool
        · pyserial: 1 thread per COM port (5 scales) → parse weight+stable flag
        · publishes everything to Mosquitto MQTT (listener 1883 devices + 9001 WebSocket)
Tablets: kiosk web app served by the PC + Fully Kiosk Browser PLUS (€7.90/tablet, perpetual license)
        live via MQTT-over-WebSocket (MQTT.js) — no APK to deploy
ESP32: ESPHome (YAML, native MQTT, OTA + rollback) for the sensor/relay stations
        Arduino/PlatformIO if custom logic · FluidNC only for the gantry (G-code)
Label design: ZebraDesigner Essentials 3 (free) + Labelary preview (free)
        → NiceLabel (€876/year) and BarTender (~€185/year): DO NOT buy, listed for reference
```

- ⚠️ Caveat #1 of the whole stack: **confirm CBDOO's e-commerce platform** — it determines the input connector. (2) The ZPL plan assumes a printer that speaks ZPL: Zebra/Honeywell yes, but many budget AliExpress printers speak TSPL → stick with Zebra.

---

## Recommended purchase order

1. **Week 1** — order: 1× G&G JJ1000B (protocol test, €150) + Radwag WTC 600 + Newland FM430 + GM805-L + handheld scanner + foot pedal + webcam + boom arm + Brother + GK420d/ZD220d + 2 tablets. *(~€1,700, unblocks steps 10, 17 semi-auto, 24, 25, 29)*
2. **Also week 1** — ask DTM Print for the **PL400e placement test on your 3 formats** (free) + a ZD421t 300 dpi quote from RAJA/Performances Diffusion.
3. **Depending on the G&G test**: order the scale fleet (4× G&G ~€600 or 4× KERN ~€1,400).
4. **Week 2–3** — pneumatics + sensors + Waveshare IO + VEVOR (~€600), prototype the complete station 17.
5. **Then** — ACRO 1515 kit as a sorting prototype (~€500), then scale to 2.7×2.0 m (~€1,500).
