# Cricut Expression V1 reference

If Freecut Air already runs on your cutter, go straight to [ESP-01 setup](../esp01-firmware/README.md) or [cutting an SVG](#cutting-an-svg).

## Before flashing

**Programming the ATmega1281 permanently erases the factory firmware.** The original firmware is read-protected and the normal Cricut update software cannot restore it. Original cartridges will no longer work. This modification can damage the machine. Confirm your hardware matches the Expression V1 before proceeding.

## J5 header

Look directly into the header with the notch at the top. The leftmost column contains pins 1 and 2.

| Row | Left | | | | Right |
| --- | --- | --- | --- | --- | --- |
| Top | 1 · PDO / TX | 3 · SCK | 5 · RESET | 7 · unused | 9 · unused |
| Bottom | 2 · VCC | 4 · PDI / RX | 6 · GND | 8 · unused | 10 · VTref |

Power off before swapping connections. The cartridge cable, AVR programmer and [ESP-01 bridge](../esp01-firmware/Wiring.md) share J5. Connect only one at a time.

## Flashing with an external programmer

The ATmega1281 is programmed over ISP through header J5 (layout above). Any AVR ISP programmer that avrdude supports will do: a USBasp, an AVRISP mkII, or an Arduino Uno running the ArduinoISP sketch. Note that J5 is **not** the standard 6- or 10-pin AVR ISP layout, so connect it with jumper wires. On the ATmega1281 the ISP data lines are PDI/PDO, not the MOSI/MISO pins:

| Programmer | J5 pin |
|---|---|
| MOSI | 4 (PDI) |
| MISO | 1 (PDO) |
| SCK | 3 (SCK) |
| RESET | 5 (RST) |
| GND | 6 (GND) |
| VCC / VTref sense | 10 (VTref) |

Power the cutter from its own supply while programming; don't power it from the programmer. If the ESP-01 bridge or the cartridge cable is on J5, unplug it first.

Build, or download `freecut.hex` from an [upstream cutter release](https://github.com/sammothxc/freecut-air/releases), then:

```
cd freecut-firmware
make

# check the connection and the chip (signature should be 0x1e9704)
avrdude -c usbasp -p m1281 -B 10

# write and verify
avrdude -c usbasp -p m1281 -B 10 -U flash:w:freecut.hex:i
```

Replace `usbasp` with your programmer (`avrispmkII`, or `arduino -P /dev/ttyACM0 -b 19200` for ArduinoISP). `-B 10` slows the ISP clock, which helps with long jumper wires.

**Don't change the fuses.** The machine already runs with them, and a wrong clock or SPIEN fuse can lock out ISP. To check them without changing anything: `avrdude -c usbasp -p m1281 -U lfuse:r:-:h -U hfuse:r:-:h -U efuse:r:-:h`.

## Cutting an SVG

Export the design to a `.fcj` job on your PC, then send it from the bridge's web page (see [using the ESP-01 bridge](../esp01-firmware/README.md#use)) or over the cutter's USB port:

```
cd freecutjob-exporter
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# SVG -> .fcj (speed 1-9, pressure 1-10); --preview draws it on a 12in mat
.venv/bin/python fcj-export.py design.svg -s 4 -p 5 --preview preview.svg

# over USB instead of WiFi: power on, Load Paper, then
.venv/bin/python fcj-send.py design.fcj
```

Every visible shape's outline is cut regardless of fill or stroke; hidden layers, images and text are skipped, so convert text to paths first. The design is placed `--offset` (default 0.5in) from the mat's top-left corner. Run `fcj-export.py --help` for scaling, placement and overcut options.

**Speed and pressure come from the job.** The Freecut firmware applies the job's `-s`/`-p`, on the same scale as the keypad's +/- keys and the dials (speed 1–9, pressure 1–10; the display shows the number next to its bars). Vinyl sticker paper cuts well at pressure 4–5. You can still adjust either with the plus and minus keys while a job runs. Older FreeExpression builds ignore the job's values, so set them on the keypad there.

## Cutter controls

### Command language

Currently supports HPGL (HP Graphic Language): `IN`, `PU`, `PD`, plus `VS` (speed level 1–9) and `FS` (pressure level 1–10). Coordinates are in motor steps, 400 per inch. Speed and pressure set by a job stay in effect until the next job, a dial being turned, or the plus and minus keys change them.

Jobs are packaged as `.fcj` files; see [docs/fcj-format.md](fcj-format.md).


### Keypad

| Control | Action |
| --- | --- |
| On/Off | Power on and home the carriage. |
| Move buttons | Move the carriage or feed the mat. |
| Home (ResetAll) | Home the carriage with the mat unloaded. |
| Load Paper / Unload Paper | Feed the mat about half an inch or return it to the loading point. |
| BackSpace | Set the current position as the origin for subsequent cuts. |
| 1 / 2 | Lower the blade with media loaded or raise it. |
| Xtra2 / Xtra1 | Select speed or pressure, then adjust with the plus and minus keys. |
| H / G | Select HPGL (default) or G-code. Use HPGL for the ESP-01 bridge. |
| Stop | Clear queued motion on the cutter. New commands can still cause movement. Do not resume a browser job after pressing this key. |

### Dials

- Dial Speed: sets the cutting speed. Its 5 positions give levels 2, 4, 6, 8 and 9 (the maximum); the +/- keys reach the others.
- Dial Pressure: sets the cutting pressure. Its 5 positions give levels 2, 4, 6, 8 and 10. With the speed dial at its lowest position the pressure dial can't be read (see below), so pressure stays where it was.
- Dial Size: not used.

Turning a dial shows its new level on the display. A dial only changes a setting when it's turned (or at power-up), so a job's speed and pressure stay in effect until you touch the dial. The display shows each setting as five bars (two levels per bar) and its exact number.

On this Expression V1 board the dials only get power when PF1 is driven high, and they're chained: PF1 feeds the speed pot, whose wiper (ADC0) also feeds the pressure pot (wiper on ADC2). So speed is read from ADC0, using calibrated boundaries because the pressure pot loads it, and pressure is ADC2 / ADC0. Upstream FreeExpression assumed three independent pots on ADC0-2, which reads 0 on this board. Thanks to J.C. Nelson's [Dial Weirdness](https://hackaday.io/project/187535/log/211718-dial-weirdness) log for the PF1 clue.


### Media lock

The motors hold the mat and carriage in position for about a minute after movement, depending on speed. This keeps repeated passes aligned on thick material. Wait for standby before moving the carriage or mat by hand.
