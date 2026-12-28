# Send to Cricut for Inkscape 1.4+
<img width="1906" height="1444" alt="image" src="https://github.com/user-attachments/assets/c93bbb3c-3eba-4a30-adbe-7b8d05395d08" />

Freecut 1.2 sends vector outlines directly over Wi-Fi to the [ESP-01 or ESP-01S bridge](../esp01-firmware/README.md). It requires Inkscape with GTK 3 Python bindings.

## Install on Windows 10 or 11

1. Download the repository via **Code → Download ZIP**, extract it and open the `inkscape-freecut-extension` folder. Close Inkscape and run **Install-Freecut.cmd**.
   This copies only freecut_wifi.inx and freecut_wifi.py to your profile.
   No administrator access, separate Python installation or virtual COM
   port is required. For password and open access, upgrade the ESP once using `upgrade.py`. The Cricut firmware stays unchanged.

   Manual install or portable build
   In Inkscape, look at Edit > Preferences > System > User extensions.
   Copy those two files directly into that directory. Restart Inkscape.
   To uninstall, remove those two files from the same directory.

2. Open **Test-square.svg**. Choose **Extensions > Freecut > Send to Cricut**.
   Enter the ESP address, port and access details below.
   Click **Check connection**. A check sends no plotter commands. Success verifies the
   bridge connection, not the physical cutter, blade, or material.

   Use `cricut-web.local` or the IP address assigned by your router.
   Enter a hostname or IP only, without http://. Use the actual DHCP lease
   on your network. Use port 9100, not the web interface's port 80.

   In [web Settings → Serial bridge](../esp01-firmware/README.md#serial-bridge), choose your access mode.

   - **Bridge password** — enter the same password in Inkscape. This is separate from the web login.
   - **No password** — confirm in the web interface, then leave the Inkscape password field blank. Anyone with access to TCP 9100 can now operate the cutter.
   - **Original key file** — check **Use original bridge.key file** and enter the full path. Use this for older firmware or until you change modes. The screenshot above shows the earlier key-only version.

3. With the square selected (Ctrl+A), click **Dry run**. Results should show
   one outline, 1.000 in from left, 1.000 in from top, 1.000 × 1.000 in.
   **Dry run** is completely offline. It reports bounds without changing the
   drawing or moving the machine. Read the results below the connection fields.

4. For the first physical test remove the blade, load a mat, verify home
   and clearance, and set the cutter to HPGL. Click **Send cut job**, then
   review the bounds and choose **Start cutting** or Cancel. No moves are sent until
   you approve. Cancel leaves the machine idle. A check is made
   before the confirmation, so a busy device or wrong password can stop the job.
   After a successful dry motion test, use a scrap for pressure calibration.

## Settings

The extension uses Inkscape’s GTK 3 Python bindings. Close the panel to
edit your drawing or change the selection, then reopen it. Results appear
in the panel.
Check the address and key path. The panel saves those settings along with
port, mat, speed and pressure in %APPDATA%\Freecut\settings.json on each
action. It never saves the password or key contents. Re-enter the password when reopening the panel. Passes, mirror and selection mode
reset on reopening. Run tests/test_panel.py with a display for the GUI test.

## Layout

Use a single page 12 inches wide and 12 or 24 inches high. Set the matching
mat size in the extension. Page top left is the mat's left leading corner.
The stock home is on the right. Do not apply a custom origin offset.
An A4 page is aligned to the upper left, not automatically enlarged or
centered. Move objects on the page for exact placement. Objects outside
the chosen mat block transmission. Leave your own margin for the rollers.

Selected objects only includes all visible paths in selected groups and
refuses an empty selection. All visible artwork includes visible locked
layers. Hide templates and guides drawn as shapes. For text use Path >
Object to Path. Unlink clones. Trace bitmaps and remove the source image.
Convert clipped/masked effects to actual geometry. Strokes are centerlines.
Use Stroke to Path only if you want both edges. Curves are approximated by
short segments. Paths are cut in document order. Compound subpaths are
separate strokes. No automatic kerf, knife offset or overcut compensation.
A pass count above one retraces the same geometry. For side-by-side copies
duplicate the artwork and position it in Inkscape. Mirror reflects the whole
selected layout about its own horizontal midpoint, keeping its bounds.

## Transmission

The extension generates the Freecut Job HPGL body in memory at 400 steps
per inch and sends blocks of at most 512 bytes. It does not
save SVG or FCJ copies or require the upstream Python converter. Inkscape
itself provides the current document to extensions. The bridge handles
XON/XOFF. The web preview, progress and Stop/Resume controls are for web
jobs only. Do not send from multiple clients or use USB at the same time.
Password and original key modes authenticate commands. No mode encrypts the drawing.
Use a trusted LAN. Keep the port private.

If the sender waits, the ESP may be observing cutter flow control. Never
resend automatically after a disconnect. The cutter can finish buffered
moves even after a timeout or cancel. Inspect and re-home before retrying.
Transmission complete does not certify that the blade cut successfully.

## Testing

Tests are in tests/test_extension.py. Run with Python and Inkscape's inkex
on PYTHONPATH. The schema test uses Inkscape's extension Relax NG schema.
The test suite only contacts a local simulation using random test keys.
