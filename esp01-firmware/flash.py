"""Run with a bare 1 MiB ESP-01S in download mode, disconnected from J5."""
import argparse, getpass, hashlib, os, secrets, struct, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def config(ssid, password, key):
    s, p = ssid.encode(), password.encode()
    if (s or p) and (not 1 <= len(s) <= 32 or not 8 <= len(p) <= 63 or b'\0' in s+p):
        raise ValueError("Use a 1-32 byte SSID and an 8-63 byte Wi-Fi password.")
    return struct.pack('<4s33s64s32s3x', b'FC01', s, p, key)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port', help='FT232RL COM port, e.g. COM5')
    args = parser.parse_args()
    image = ROOT/'bridge.bin'
    data = image.read_bytes()
    if not data or data[0] != 0xe9 or len(data) > 0xBB000 or hashlib.sha256(data).hexdigest() != (ROOT/'bridge.sha256').read_text().strip():
        sys.exit('Firmware check failed.')
    keyfile = ROOT/'bridge.key'
    key = keyfile.read_bytes() if keyfile.exists() else secrets.token_bytes(32)
    if len(key) != 32:
        sys.exit('Invalid bridge.key')
    ssid = input('2.4 GHz SSID (Enter for setup hotspot): ')
    secret = getpass.getpass('Wi-Fi password: ') if ssid else ''
    if ssid and secret != getpass.getpass('Repeat password: '):
        sys.exit('Passwords differ.')
    blob = config(ssid, secret, key)
    if input('Overwrite the detached ESP-01S on '+args.port+'? Type FLASH: ') != 'FLASH':
        sys.exit('Cancelled.')
    if not keyfile.exists():
        with keyfile.open('xb') as f:
            f.write(key)
        os.chmod(keyfile, 0o600)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/'config.bin'
        path.write_bytes(blob)
        subprocess.run([sys.executable,'-m','esptool','--chip','esp8266','--port',args.port,
                        '--baud','115200','--before','no_reset','--after','no_reset',
                        'write_flash','--flash_mode','dout','--flash_size','1MB',
                        '0x0',str(image),'0xfb000',str(path)], check=True)
    from passwords import display
    display(key)
    print('Power off. Remove GPIO0 ground and FTDI. Keep bridge.key private.')
if __name__=='__main__':
    main()
