from pathlib import Path
import gzip,hashlib,sys
if 'bin' in sys.argv:
    b=Path('.pio/build/esp01_1m/firmware.bin').read_bytes()
    if not b or b[0] != 0xe9 or len(b) > 0xBB000:
        sys.exit("Expected an ESP8266 image that fits before LittleFS.")
    Path('bridge.bin').write_bytes(b)
    Path('bridge.sha256').write_text(hashlib.sha256(b).hexdigest()+'\n')
else:
    html=Path('index.html').read_text(encoding='utf8').replace('<script src="sha256.min.js"></script>', '<script>'+Path('sha256.min.js').read_text()+'\n</script>')
    data=gzip.compress(html.encode(),mtime=0)
    Path('src/page.h').write_text('const uint8_t page[] PROGMEM={'+','.join(map(str,data))+'};\n')
