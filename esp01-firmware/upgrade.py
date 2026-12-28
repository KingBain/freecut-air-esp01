"""Update an existing Freecut Web 1 MiB ESP-01S. Keep the FC01 settings and LittleFS."""
import argparse, hashlib, subprocess, sys
from pathlib import Path

def command(port):
    image = Path(__file__).resolve().with_name('bridge.bin')
    data = image.read_bytes()
    if not data or data[0]!=0xe9 or len(data)>0xbb000 or hashlib.sha256(data).hexdigest()!=image.with_suffix('.sha256').read_text().strip():
        sys.exit('Wrong image, oversize or damaged download.')
    return [sys.executable,'-m','esptool','--chip','esp8266','--port',port,
            '--baud','115200','--before','no_reset','--after','no_reset',
            'write_flash','--flash_mode','dout','--flash_size','1MB','0x0',str(image)]

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('port')
    args=ap.parse_args()
    cmd=command(args.port)
    print('Firmware only. Wi-Fi, Python sender key and filesystem are preserved.')
    if input('Update the detached ESP on '+args.port+'? Type FLASH: ')!='FLASH':
        sys.exit('Cancelled.')
    code=subprocess.call(cmd)
    if code:sys.exit(code)
    print('Verified. Power off, remove GPIO0 ground and FTDI, then boot with regulated 3.3 V.')
    print('First Settings release defaults: web freecut123 / hotspot setup1234.')
