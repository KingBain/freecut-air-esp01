# Freecut Air for ESP-01 and ESP-01S

Control a Cricut Expression V1 over Wi-Fi from a browser. The ESP-01 hosts the web interface and sends commands to the cutter through the J5 header. You can preview a design on the cutting mat, adjust speed and pressure, and send a job from your phone or computer.

This fork focuses on **ESP8266 modules with 1 MiB of flash**. For ESP32-S3 wiring, firmware and wireless AVR programming, see [Freecut Air upstream](https://github.com/sammothxc/freecut-air).

## Getting started

1. **Check the cutter.** If your Expression already runs Freecut Air, skip to step 2. Otherwise, follow the [cutter firmware guide](docs/expression.md). Installing it requires a separate AVR programmer and **permanently erases the factory firmware**. Original cartridges will no longer work.
2. **Set up the ESP.** Follow the [build and installation guide](esp01-firmware/README.md) to flash the module and join your 2.4 GHz network. Use a regulated 3.3 V supply and a level shifter as shown in the [wiring guide](esp01-firmware/Wiring.md).
3. **Open the web interface.** Visit [cricut-web.local](http://cricut-web.local/) or the IP address assigned by your router. Change the web and recovery hotspot passwords in Settings.
4. **Try a dry run.** Remove the blade, load the mat and open [star.svg](esp01-firmware/star.svg) in the web interface. Check the preview and select **Send & cut**.

## Working with designs

Drag a Freecut Job (`.fcj`) or a simple SVG outline onto the cutting mat. For complex designs, use the [Python SVG exporter](docs/expression.md#cutting-an-svg) to generate a job and preview it before sending. The [HPGL console](esp01-firmware/README.md#console) lets you send commands directly.

The progress bar tracks commands sent to the cutter. **Stop** pauses transmission after the current command. The cutter can still finish buffered moves. Use **Resume** only if the mat and carriage have stayed in position. See the [job controls and limits](esp01-firmware/README.md#use).

## Project history

This project builds on [sammothxc/Freecut Air](https://github.com/sammothxc/freecut-air), a fork of [thetazzbot/FreeExpression](https://github.com/thetazzbot/FreeExpression). FreeExpression grew out of [Arlet/Freecut](https://github.com/Arlet/Freecut).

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
