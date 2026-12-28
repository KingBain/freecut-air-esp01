# Freecut Air for ESP-01 and ESP-01S

Control a Cricut Expression V1 over Wi-Fi from a browser. The ESP-01 hosts the web interface and sends commands to the cutter through the J5 header. You can preview a design on the cutting mat, adjust speed and pressure, and send a job from your phone or computer.

This fork focuses on **ESP8266 modules with 1 MiB of flash**. For ESP32-S3 wiring, firmware and wireless AVR programming, see [Freecut Air upstream](https://github.com/sammothxc/freecut-air).

## Why the ESP-01?

I had a Cricut Expression (CREX001) and a few ESP-01 modules sitting in a drawer. All I wanted was a way to send a design to the cutter over Wi-Fi. Could one of those little boards do the job?

The first version was a simple Wi-Fi-to-serial bridge. I sent a one-inch square from PowerShell and watched the carriage and rollers trace it with the blade removed. That was the first sign the whole thing worked.

The next question was whether the same little 1 MiB module could host the entire web interface, too.

**Turns out, it could.**

The browser does the heavy lifting of drawing the preview and converting simple SVG outlines. The ESP stores one job at a time and feeds commands to the cutter as it's ready for them.

All running on a little ESP-01 that was collecting dust in a drawer.

### What I actually wired

On my CREX001, I connected the serial lines directly to the ESP-01S without a resistor voltage divider or a logic-level converter. The wireless motion test passed, and the setup is still working on my machine.

I haven't tested long-term reliability or other board revisions.

> [!CAUTION]
> **Use the [recommended wiring](esp01-firmware/Wiring.md) when building your own.**
>
> The cutter uses 5 V logic. [Espressif's ESP8266EX datasheet](https://documentation.espressif.com/0a-esp8266ex_datasheet_en.pdf#page=24) lists 3.6 V as the maximum high input voltage. A direct connection from the cutter's TX pin can damage the ESP's RX input even if communication works.
>
> Use a level shifter for the serial lines and a regulated **3.3 V supply** for the ESP. A resistor divider can reduce a signal voltage but cannot power the module. Never connect 5 V directly to ESP VCC.

### Can the ESP8266 handle 5 V?

However, after looking around at what others have done, it appears that some ESP8266 modules can handle a bit of a **5 V hot supper** on their GPIO pins.

Your mileage may vary.

Here's some of the research and experimentation that informed my decision.

**Serial and GPIO signals**

- [Arduino Forum — ESP-01 USB programmer](https://forum.arduino.cc/t/is-it-correct-to-power-esp-01-by-5-volts/437766). The owner initially reported 5 V on VCC. A second measurement showed 3.3 V on VCC and 4.9 V on RX and TX.
- [Baoshi — ESP8266 I/O bench test](https://ba0sh1.com/2016/08/03/is-esp8266-io-really-5v-tolerant/). Baoshi tested GPIO inputs on an ESP-12E breakout while powering the chip at 3.3 V.
- [Hackaday — Avian's curve tracer experiment](https://hackaday.com/2022/05/12/is-esp8266-5-v-tolerant-this-curve-tracer-says-yes/). The test measured input current over a range of voltages with a 1 kΩ series resistor. That resistor makes the setup different from my direct serial connection.

**Module power (VCC)**

- [AskElectronics — ESP-01 accidentally powered from a 5 V rail](https://www.reddit.com/r/AskElectronics/comments/18oyzz5/). The owner reported that the LEDs still lit after a few seconds at 5 V, but firmware uploads failed. The cause of the failure was never confirmed.

There's a difference between tolerating a 5 V signal and operating from a 5 V power supply. Officially, the ESP8266 remains a 3.3 V device.

## Getting started

1. **Check the cutter.** If your Expression already runs Freecut Air, skip to step 2. Otherwise, follow the [cutter firmware guide](docs/expression.md). Installing it requires a separate AVR programmer and **permanently erases the factory firmware**. Original cartridges will no longer work.

2. **Set up the ESP.** Follow the [build and installation guide](esp01-firmware/README.md) to flash the module and join your 2.4 GHz network. Use a regulated 3.3 V supply and a level shifter as shown in the [wiring guide](esp01-firmware/Wiring.md).

3. **Open the web interface.** Visit [cricut-web.local](http://cricut-web.local/) or the IP address assigned by your router. Change the web and recovery hotspot passwords in Settings.

4. **Try a dry run.** Remove the blade, load the mat and open [star.svg](esp01-firmware/star.svg) in the web interface. Check the preview and select **Send & cut**.

## Working with designs in Freecut Studio 1.5

[Freecut Studio](esp01-firmware/README.md#freecut-studio-15) runs in your browser. Import a PNG or JPEG to trace its outlines, add text using device fonts, and group, align or weld shapes. Switch between inches and millimetres as you lay out the mat. The browser saves a recovery draft locally.

For a sticker border, select your design and choose **Align & offset → Add outline**. Enable **Selected only** while the new outline is selected. Check that the artwork inside is grey, then use **Frame** to preview the border’s footprint before cutting.

Drag a Freecut Job (`.fcj`) or a simple SVG outline onto the cutting mat. For complex designs, use the [Python SVG exporter](docs/expression.md#cutting-an-svg) to generate a job and preview it before sending.

The [HPGL console](esp01-firmware/README.md#console) lets you send commands directly to the cutter.

The progress bar tracks commands sent to the cutter. **Stop** pauses transmission after the current command. The cutter can still finish buffered moves. Use **Resume** only if the mat and carriage have stayed in position.

See the [job controls and limits](esp01-firmware/README.md#use).

## Sending directly from Inkscape

Install the [Freecut extension for Inkscape 1.4+](inkscape-freecut-extension/README.md) to send selected paths or all visible artwork over Wi-Fi. In the web interface, choose [Settings → Serial bridge](esp01-firmware/README.md#serial-bridge). Set a separate bridge password or explicitly choose **No password** on a trusted network. In Inkscape, open **Extensions → Freecut → Send to Cricut**, enter the bridge password (leave it blank for open access), and click **Check connection**. The original key file remains available for older installations. Use **Dry run** to check placement before sending. Browser Stop and Resume controls only work for browser jobs.

## Project history

This is a fork of a fork of a fork.

- [KingBain/freecut-air-esp01](https://github.com/KingBain/freecut-air-esp01) — ESP-01 and ESP-01S support.
- [sammothxc/freecut-air](https://github.com/sammothxc/freecut-air) — Freecut Air, ESP32-S3 integration and web-based cutting.
- [thetazzbot/FreeExpression](https://github.com/thetazzbot/FreeExpression) — Open-source Cricut Expression firmware.
- [Arlet/Freecut](https://github.com/Arlet/Freecut) — The original Freecut project.

A big thank you to everyone who contributed to these projects and made it possible to give these older machines a second life.

## Trademark

Cricut is a trademark of PROVO CRAFT. This independent project was developed without PROVO CRAFT documentation or original firmware. PROVO CRAFT does not produce or support this firmware.

## License

Copyright 2026 sammothxc

Freecut Air is free software: you can redistribute it and/or modify it
under the terms of the GNU General Public License version 2.

Freecut Air is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public
License for more details.

You should have received a copy of the GNU General Public License
along with Freecut Air. If not, see https://www.gnu.org/licenses/old-licenses/gpl-2.0.html.
