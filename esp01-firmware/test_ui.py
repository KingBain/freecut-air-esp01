"""Run with Playwright and Chromium installed. No device or LAN access."""
import hashlib,hmac,secrets,json,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from test_bridge import fixture
root=Path(__file__).parent
key=secrets.token_hex(32)
password=hashlib.sha256(b'freecut:freecut123').hexdigest()
nonce=secrets.token_hex(16)
job=b''
state='idle'
digest=''
n=0
calls=[]
def respond(route):
    global state,nonce,job,digest,n,key,password
    req=route.request
    path=req.url.split('/')[-1]
    if not path:
        import gzip
        data=bytes(map(int,(root/'src/page.h').read_text().split('{')[1].split('}')[0].split(',')))
        return route.fulfill(body=gzip.decompress(data),content_type='text/html; charset=utf-8')
    if path in ('login','info','settings','console','monitor'):
        cmd=req.post_data
        sign=('console:' if path=='console' else '')+cmd
        secret=password if path=='login' else key
        if req.headers['x-sign']!=hmac.digest(secret.encode(),(nonce+':'+sign).encode(),'sha256').hex():
            return route.fulfill(status=403,body='Incorrect web password.')
        if path=='info':return route.fulfill(body='192.0.2.10\n02:00:00:00:00:01\n-49\n22408\n000001\nlegacy\n60,198,1024,32,Ready\nTestNetwork')
        if path=='monitor':return route.fulfill(body='Freecut Air\n')
        nonce=secrets.token_hex(16)
        if path=='login':return route.fulfill(body=key)
        calls.append(cmd)
        if cmd.startswith('tcp:'):
            return route.fulfill(body=cmd[4:] if cmd in ('tcp:open','tcp:legacy') else 'password')
        if cmd.startswith('web:'):
            password=cmd[4:]
            key=secrets.token_hex(32)
        return route.fulfill(body='Saved')
    if path=='control':
        cmd=req.post_data
        if req.headers['x-sign']!=hmac.digest(key.encode(),(nonce+':'+cmd).encode(),'sha256').hex():
            return route.fulfill(status=403,body='Wrong password')
        nonce=secrets.token_hex(16)
        calls.append(cmd.split(':')[0])
        if cmd.startswith('begin:'):
            digest=cmd[6:];state='upload';job=b'';n=0
        elif cmd.startswith('data:'):
            _,offset,data=cmd.split(':')
            assert int(offset)==len(job)
            job+=data.encode()
        elif cmd=='finish':
            assert hashlib.sha256(job).hexdigest()==digest
            state='ready'
        elif cmd=='start:'+digest:state='running';n=14
        elif cmd=='stop':state='stopped'
        elif cmd=='resume:'+digest:state='running'
        else:raise AssertionError(cmd)
    return route.fulfill(body=f'{state} {n} {len(job)} {nonce} -48 0 {digest}')
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=__import__('os').environ.get('CHROME') or (shutil.which('chromium') if Path('/usr/lib/chromium/chromium').exists() else None),args=['--no-sandbox'])
    p=b.new_page(viewport={'width':1200,'height':820})
    p.set_default_timeout(4000)
    errors=[]
    p.on('pageerror',lambda e:(print('page error',e),errors.append(e)))
    p.on('dialog',lambda d:d.accept())
    p.route('**/*',respond)
    p.goto('http://mock.local/')
    p.fill('#key','wrong');p.click('#login button')
    p.wait_for_function("document.querySelector('#signinError').textContent.includes('Incorrect')")
    p.fill('#key','freecut123');p.check('#remember');p.click('#login button')
    p.wait_for_selector('#tabs:visible')
    p.reload()
    p.wait_for_selector('#tabs:visible')
    assert p.evaluate("localStorage.getItem('fcweb.session.v1')") == key
    p.click('[data-tab=settings]')
    p.wait_for_function("document.querySelector('#network').textContent==='TestNetwork'")
    assert p.inner_text('#tcpStatus')=='Original key file'
    p.fill('#tcpPass','bridge-test');p.fill('#tcpAgain','wrong-test');p.click('#tcpForm button.primary')
    p.wait_for_function("document.querySelector('#notice').textContent.includes('do not match')")
    p.fill('#tcpAgain','bridge-test');p.click('#tcpForm button.primary')
    p.wait_for_function("document.querySelector('#tcpStatus').textContent==='Bridge password'",timeout=15000)
    record=bytes.fromhex(calls[-1][4:])
    assert record[12:]==hashlib.pbkdf2_hmac('sha256',b'bridge-test',record[:12],100000)
    p.click('#tcpOpen');p.wait_for_function("document.querySelector('#notice').textContent.includes('No password')")
    assert calls[-1]=='tcp:open'
    p.click('#tcpLegacy');p.wait_for_function("document.querySelector('#notice').textContent.includes('Original key file')")
    assert calls[-1]=='tcp:legacy'
    p.fill('#apPass','setup5678');p.fill('#apAgain','setup5678');p.click('#apForm button')
    p.wait_for_function("document.querySelector('#notice').textContent.includes('hotspot password saved')")
    assert calls[-1]=='hotspot:setup5678'
    p.fill('#ssid','TestNet');p.fill('#wifiPass','test12345');p.click('#wifiForm button')
    p.wait_for_function("document.querySelector('#notice').textContent.includes('Reopen')")
    assert calls[-1]=='wifi:TestNet\ntest12345'
    p.fill('#webPass','new-code456');p.fill('#webAgain','new-code345');p.click('#webForm button')
    p.wait_for_function("document.querySelector('#notice').textContent.includes('do not match')")
    p.fill('#webAgain','new-code456');p.click('#webForm button')
    p.wait_for_selector('#signin:visible')
    assert not p.evaluate("localStorage.getItem('fcweb.session.v1')")
    p.fill('#key','new-code456');p.click('#login button');p.wait_for_selector('#tabs:visible')
    p.click('[data-tab=console]')
    p.wait_for_function("document.querySelector('#incoming').textContent.includes('Freecut')")
    p.fill('#cmd','PU0,0');p.click('#sendCmd')
    p.wait_for_function("document.querySelector('#notice').textContent.includes('semicolon')")
    p.fill('#cmd','VS1;\nFS1;');p.click('#sendCmd')
    p.wait_for_selector('#history button')
    assert calls[-1]=='VS1;FS1;'
    p.fill('#cmd','PU200,200;\nPU0,0;')
    p.set_viewport_size({'width':375,'height':750})
    for tab in ('console','settings','cutting'):
        p.click('[data-tab='+tab+']')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),tab
    p.set_viewport_size({'width':1200,'height':820})
    svg=b'<svg xmlns="http://www.w3.org/2000/svg"><g transform="translate(12,5)"><rect width="15" height="10"/></g></svg>'
    p.set_input_files('#file',dict(name='box.svg',mimeType='image/svg+xml',buffer=svg))
    p.wait_for_selector('#cut:enabled')
    raw=fixture(b'IN;\nVS4;\nFS6;\nPU400,2400;\n'+b'PD2000,900;\nPD2000,3900;\nPD400,2400;\n'*32+b'PU0,0;\n')
    p.set_input_files('#file',dict(name='wrong.fcj',mimeType='text/plain',buffer=raw[:-2]))
    p.wait_for_function("document.querySelector('#msg').textContent.includes('checksum')")
    assert p.is_disabled('#cut')
    p.evaluate("""a=>{let d=new DataTransfer();d.items.add(new File([a],'triangle.fcj'));document.dispatchEvent(new DragEvent('drop',{dataTransfer:d}))}""",raw.decode())
    p.wait_for_selector('#cut:enabled')
    p.click('#cut');p.wait_for_selector('#stop:enabled')
    assert p.eval_on_selector('#progress','e=>e.value')>0
    p.click('[data-tab=console]');assert p.is_disabled('#sendCmd')
    p.click('[data-tab=settings]');assert p.is_disabled('#restart')
    p.click('[data-tab=cutting]')
    p.click('#stop');p.wait_for_selector('#resume:enabled')
    p.click('#resume');p.wait_for_selector('#stop:enabled')
    assert calls[-3:]==['start','stop','resume']
    p.set_viewport_size({'width':375,'height':750})
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    state='idle';n=0;job=b'';digest=''
    p.wait_for_selector('#cut:enabled')
    p.set_viewport_size({'width':1120,'height':855})
    p.set_input_files('#file',str(root/'star.svg'))
    p.wait_for_selector('#width:visible')
    p.fill('#width','9')
    assert not errors,errors
    print('Browser checks passed',calls)
    b.close()
