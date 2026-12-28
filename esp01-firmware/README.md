# Freecut Air on ESP-01 and ESP-01S

This optional ESP8266 bridge needs **1 MiB of flash** and a Cricut Expression already running Freecut Air. It hosts its own browser UI and sends HPGL over J5 at 9600 baud with XON/XOFF. It does not program the AVR. Use the [ESP32-S3 bridge](https://github.com/sammothxc/freecut-air) if you need that feature.

## Freecut Studio 1.5

See START-HERE.txt for the eight editing features and the upgrade command. All artwork processing runs locally in the browser. The included JavaScript Clipper 6.4.2 library performs polygon unions and offsets under the Boost Software License in studio/clipper-LICENSE.txt.

Weld and offset work on closed contours. Nested contours within one object alternate between solid and hole. Separate objects are merged as solids with their own holes. Inspect complex or self-intersecting artwork. Group keeps the source paths editable after ungrouping. Weld produces paths and loses editable lettering. Undo restores the originals. Outer borders only removes internal hole paths from the generated offset. The border and its source will both cut unless you limit the selection.

PNG and JPEG tracing uses a single brightness threshold and ignores transparent pixels. Start with high-contrast logos up to 10 MiB and 24 megapixels. Images are sampled at up to 1200 pixels along the long edge. Small specks are filtered out. Inspect fine details before cutting. Projects allow 500 objects and 40,000 points. The normalized command limit remains 160 KiB.

Project coordinates stay in inches. Metric mode labels the existing grid at 25.4 mm intervals and snaps to 1 mm. Text sizes remain in points. A draft is stored locally for this browser profile and bridge address. Clearing site data removes the draft. New clears the current draft. Choose Restore mat or Discard draft after reloading to re-enable autosave. Recovery never starts motion. Save a project file before changing browsers or addresses.

## Build

Install Python 3.9+ and PlatformIO Core. From this directory run the following commands, using a separate virtual environment for esptool if necessary.

```sh
python pack.py
pio run
python pack.py bin
```

The first command embeds the HTML and bundled js-sha256 in a compressed header. Repeat it after any UI change. The last command produces bridge.bin and bridge.sha256. The PlatformIO project uses DOUT and the 1M256 layout. LittleFS starts at 0xBB000 and the FC01 configuration occupies a separate sector at 0xFB000. Keep the layout unchanged for upgrades.

## Install

Follow [programming and J5 wiring](Wiring.md). Disconnect J5 and enter download mode with GPIO0 grounded at power-up. The examples use COM3. Substitute your serial port. Install esptool with `python -m pip install esptool==4.8.1`.

**Check capacity** with `python -m esptool --chip esp8266 --port COM3 --before no_reset --after no_reset flash_id`. Skip 512 KiB modules.

| Starting point | Command | What changes |
| --- | --- | --- |
| New module | `python flash.py COM3` | Writes the app and FC01 configuration. Enter Wi-Fi credentials or leave the SSID blank to open the setup hotspot. Keep the generated bridge.key private. |
| Previously provisioned Freecut Web module | `python upgrade.py COM3` | Writes only the app and preserves LittleFS, Wi-Fi and the sender key. A blank module will stay offline without FC01. |

Type FLASH and wait for verification. Power off, remove the GPIO0 ground jumper and disconnect the programmer. Boot with regulated 3.3 V power. Open http://cricut-web.local or the IP shown in your router's DHCP leases. Refresh the browser after an upgrade.

The initial web password is **freecut123** and the setup hotspot password is **setup1234**. These are public defaults. Change both in Settings on a trusted local network. The first upgrade from the earlier web release replaces the generated passwords with these defaults. Later upgrades retain saved passwords.

## Serial bridge

Upgrade a provisioned ESP once using `python upgrade.py COM3` with the new build. Reload the web page and sign in. Open **Settings → Serial bridge · TCP 9100**. Changes are stored in LittleFS and take effect immediately for the next connection. They leave browser access, the recovery hotspot and router credentials unchanged. You can replace a forgotten bridge password here using your web login.

| Web setting | Freecut extension 1.2 | Python sender |
| --- | --- | --- |
| Save bridge password (8–63 printable ASCII characters) | Type the same password in the masked field. | `python send.py --password --check` prompts for it. |
| No password (confirm explicitly) | Leave the field blank. | `python send.py --open --check` |
| Use original key file (default until changed) | Select the key file checkbox and enter its path. | `python send.py --check` reads bridge.key. |

Use `--host` to specify a bridge IP. Only one mode is active. Setting a new password replaces the previous one. You cannot accidentally enable open access by submitting a blank password. **No password allows anyone who can reach port 9100 to move the cutter**, even with web login enabled. Keep this port private and use a trusted LAN. The Settings page uses HTTP. Treat the saved password verifier as sensitive.

The existing FC01 key still protects local settings. Password and open modes need no key file on the computer. The legacy frame format stays unchanged. Password mode sends FCB2 followed by 12 salt bytes before the first challenge. Both clients use PBKDF2-HMAC-SHA256 with 100,000 rounds to derive a 32-byte frame key. Open mode sends FREECUT-OPEN-v01 and requires an explicit OPEN marker padded with 28 zero bytes in place of the frame tag. It retains the 512-byte frame limit and flow control. Open mode still needs a Freecut sender.

## Settings

- Remember this browser stores a device token locally. Otherwise the token lasts for the browser tab session. Sign out clears this browser's stored token. Change the web password to invalidate all existing tokens. The new web password takes effect immediately. Passwords are 8–63 characters. Use printable ASCII for the hotspot.
- Change Wi-Fi tries the new 2.4 GHz WPA2 network for 30 seconds. It saves the new credentials after joining. If it fails, the bridge tries the previous network again. Check DHCP for a changed IP. Settings also shows MAC, IP, RSSI, free heap and network name.
- The recovery hotspot opens after 45 seconds offline. Join Freecut-Setup-xxxxxx using the hotspot password and open http://192.168.4.1/ to enter router credentials. An empty SSID during a fresh install opens setup immediately. It closes after joining the network. Setup changes router credentials only.
- Restart bridge reboots the ESP only. Settings writes are blocked during transmission and while a job is paused. Changes are stored locally in LittleFS. The web verifier and hotspot password are stored on the ESP. The page and requests use HTTP. Anyone with the default credentials and network access can operate the cutter. Keep access local on a trusted network.
- passwords.py shows starter values only. Keep the old sender folder and bridge.key private for TCP 9100. It is separate from web sign-in. Use flash.py COM3 only for a fresh module, not a routine upgrade. A fresh installation needs a 1 MiB module with no old /access file. A full erase clears the filesystem and all settings.

## Console

Use HPGL mode. Type or paste up to 1024 printable ASCII characters with semicolon-terminated commands. Each line must end in a semicolon. Send commands or Ctrl+Enter submits once. Presets insert text only. Select one of the six recent sends to edit and explicitly resend. The history is in memory. Live cutter output displays a rolling 768-byte ASCII buffer. XON and XOFF are handled internally. Some commands return no text.

Try this settings-only example first. It sets speed and pressure to 1.

```text
VS1;
FS1;
```

For a blade-free test with a mat loaded, these absolute moves travel half an inch along each axis and return to the origin.

```text
PU200,200;
PU0,0;
```

Commands go straight to the plotter with no automatic IN, bounds checks, final lift or file conversion. Keep the machine in HPGL mode. PD lowers the blade. Use PU with explicit coordinates to lift. The browser Stop and Resume controls apply to file jobs only. Idle means all bytes left the bridge, and the cutter may still be moving. Wait for motion to finish. Do not mix USB, TCP and browser senders. A staged or active browser job blocks manual commands. If a file upload is interrupted during staging, resubmit the file or restart the bridge when the machine is idle.

## Use

Drop an upstream FCJ1 job on the page or browse to it. Check the mat, orientation, actual material size and speed/pressure. Home is top right. FCJ length and optional checksum are checked before normalization. Maximum normalized serial job is 160 KiB. Files must have one command per line. The browser stages commands in LittleFS and the ESP verifies their digest and syntax before starting. No job starts automatically at power-up.

For simple SVG outlines choose design width, speed and pressure. Coordinates scale to fit with a half-inch offset from top left. SVG import approximates curves and supports basic paths, groups and shapes. It skips definitions and metadata and rejects compound paths, text, images and many styling features. It does not reproduce fills, clipping, layered effects or blade offset correction. For complex artwork use the upstream FCJ exporter. Verify every path and use only trusted files.

Press Send & cut and confirm. First run without the blade on a loaded mat with clear travel. Supervise all motion. Progress is the fraction of normalized bytes sent to the UART. Green lines indicate commands sent. No physical position or blade feedback is available. A small job can finish transmitting before the display updates.

**Stop** requests a pause after the current command. It sends PU with the last commanded coordinates to lift in place. This depends on serial flow control. Previously buffered moves may still execute. This is not an emergency stop. **Resume** continues at the following command only within the same uninterrupted powered session. Keep the mat, origin, carriage and machine untouched. Do not resume after using the keypad Stop, a jam, reset, power loss or uncertain position. Discard, inspect and re-home. Resume state is volatile. Closing a tab does not stop the ESP. Losing the ESP's Wi-Fi link requests a stop, but losing just the phone connection may leave a job running. A UART fault requires inspection and power cycling.

Only browser jobs provide the web progress and Stop/Resume controls. The optional send.py uses the selected TCP 9100 access mode. Use one sender at a time. Never mix USB, CLI or multiple browser operators. The TCP sender is blocked while a browser job is staged, active or held. Use --host with this module's IP.

## Tests

Run these in this directory with Python, g++, and Playwright for Python.

```sh
python pack.py
python test_bridge.py
python test_motion.py
python -m pip install playwright
python -m playwright install chromium
python test_ui.py
python test_studio.py
python test_fonts.py
python test_layout.py
```

The tests exercise the configuration layout, TCP protocol, simulated serial transmission and browser UI with mocked HTTP. Use the CHROME environment variable for a local Chromium executable. Verify the real cutter separately with the blade removed.

See [the bundled js-sha256 license](SHA256-LICENSE.txt).
