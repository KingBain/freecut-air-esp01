## 1. Prepare the ESP separately

Confirm AVRDUDE finished verifying the Cricut firmware. Test normal operation over USB first. Disconnect the FT232RL from the Cricut completely. Leave J5 disconnected throughout programming and loopback.

Use a regulated 3.3 V supply rated at least 500 mA (1 A gives margin), with local decoupling. A dedicated ESP-01 programmer with an adequate regulator also works. Never put 5 V on ESP power or signal pins. The FT232RL 3.3 V output alone is insufficient.

With power off, switch your FT232RL to **3.3 V**. Before connecting the ESP, verify idle TXD measures about 3.3 V to GND. Some jumpers only select VCC. If TXD is 5 V, stop and use a proper 3.3 V UART. Use the normal Windows FTDI COM driver. A libusb-only driver may need restoring to FTDI VCP in Device Manager.

| ESP-01S | Programming connection |
|---|---|
| VCC | External regulated 3.3 V |
| GND | Supply negative and FTDI GND |
| EN / CH_PD and RST | Pulled up to 3.3 V with about 10 kΩ each if missing on module |
| TX / GPIO1 | FTDI RXD |
| RX / GPIO3 | FTDI TXD at 3.3 V |
| GPIO0 | Ground at power-up for download mode |
| GPIO2 | Leave free with pull-up, never hard-wire high |

Leave FTDI VCC, DTR and CTS disconnected. Connect power after wiring. No AVRDUDE for this module.

## 2. Connect J5

Unplug both devices before rewiring. Disconnect the cartridge cable and any ISP adapter. Use two channels of a BSS138 bidirectional level shifter. Use the verified J5 numbering from your ISP hookup. Use the Cricut's original power supply for the assembled machine. Verify J5 pin 2 is 5 V during normal operation before connecting. Use a separately rated 3.3 V regulator for the module. Avoid powering one side through signal lines. For permanent installation use coordinated power or a translator with power-off isolation. Do not assume J5 can supply Wi-Fi peaks.

| ESP side | Level shifter | Cricut side |
|---|---|---|
| RX / GPIO3 | LV1 ↔ HV1 | J5 pin 1, cutter TX |
| **GPIO2** | LV2 ↔ HV2 | J5 pin 4, cutter RX |
| 3.3 V | LV reference | |
| | HV reference | J5 pin 2, 5 V |
| Ground | Common GND | J5 pin 6 |

GPIO0 must be high for normal boot. GPIO2 must boot high. Keep ESP TX (GPIO1) free so normal ROM messages stay off J5. Disconnect J5 before entering download mode because GPIO2 may output serial data then. Leave J5 pins 3 and 5 unused. Do not use USB and Wi-Fi senders simultaneously. The cartridge port and ISP connections cannot share these lines during use.
