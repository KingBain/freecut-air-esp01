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
    for src in ('studio/opentype.min.js','studio/type.js','studio/clipper.js','studio/editor.js','studio/layout.js'):
        js=Path(src).read_text(encoding='utf8').split('//# sourceMappingURL=')[0]
        assert '</script' not in js.lower()
        html=html.replace(f'<script src="{src}"></script>', '<script>'+js+'\n</script>')
    import base64
    for family in ('Sans','Serif'):
        font=base64.b64encode(Path('studio',family+'.ttf').read_bytes()).decode()
        html=html.replace('FONT_'+family.upper()+'_BASE64',font)
    html=html.replace('<link rel="stylesheet" href="studio/style.css">','<style>'+Path('studio/style.css').read_text()+'</style>')
    for license_file in ('clipper-LICENSE.txt','fonts-LICENSE.txt','opentype-LICENSE.txt'):
        html+='<!--'+Path('studio',license_file).read_text().replace('--','—')+'-->'
    data=gzip.compress(html.encode(),mtime=0)
    Path('src/page.h').write_text('const uint8_t page[] PROGMEM={'+','.join(map(str,data))+'};\n')
