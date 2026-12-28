"""Browser-side font discovery, closed contours and secure-context font handles."""
from pathlib import Path
import os
exec(Path(__file__).with_name('test_ui.py').read_text().split('with sync_playwright()')[0])
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox'])
    errors=[]
    def begin(url):
        p=browser.new_page(viewport={'width':1180,'height':900})
        p.set_default_timeout(4000)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.route('**/*',respond)
        p.goto(url)
        p.fill('#key','freecut123');p.click('#login button');p.wait_for_selector('#tabs:visible')
        p.click('#textBtn')
        return p
    p=begin('http://mock.local/')
    p.click('#systemFonts')
    print(p.inner_text('#fontNote'),flush=True)
    assert p.evaluate("!isSecureContext && canRender('DejaVu Sans') && !canRender('Nonexistent Family 4673')")
    p.select_option('#font','Device · DejaVu Sans')
    p.fill('#letters','BO8')
    p.click('#addText')
    assert p.evaluate("chosen().text.method==='trace' && chosen().paths.length===8 && chosen().paths.every(line=>line[0].join()==line.at(-1).join()) && design.endsWith('PU0,0;')"),p.inner_text('#msg')
    p.click('#textBtn');p.click('#fontByName')
    p.fill('#familyName','Missing Family 4573');p.click('#editText')
    assert p.evaluate("chosen().paths.length===8 && $('msg').textContent.includes('unavailable')")
    p.fill('#familyName','DejaVu Serif');p.fill('#letters','MONTRÉAL\n2026')
    p.select_option('#align','Center');p.fill('#track','2')
    p.click('#editText')
    assert p.evaluate("chosen().text.family==='DejaVu Serif' && design.length>0")
    p.click('#textBtn')
    p.set_viewport_size({'width':375,'height':800})
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    p.close()
    p=begin('https://mock.local/')
    if os.environ.get('NATIVE'):
        session=p.context.new_cdp_session(p)
        ctxid=session.send('Target.getTargetInfo')['targetInfo']['browserContextId']
        browser.new_browser_cdp_session().send('Browser.grantPermissions',{'permissions':['localFonts'],'origin':'https://mock.local','browserContextId':ctxid})
        p.click('#systemFonts')
        p.wait_for_function('nativeTypes.size>0')
        print('native faces',p.evaluate('nativeTypes.size'))
        p.select_option('#font','Device · DejaVu Sans')
    else:
        p.evaluate("""() => {
        window.queryLocalFonts=async()=>[{fullName:'Test font',blob:async()=>new Blob([Uint8Array.from(atob(fonts['Matline Sans']),c=>c.charCodeAt(0))])}]
        }""")
        p.click('#systemFonts')
        p.wait_for_function('nativeTypes.size===1')
    p.fill('#letters','O');p.click('#addText')
    p.wait_for_function("chosen()?.text.method==='outline'")
    assert p.evaluate("chosen().paths.length===2 && Boolean(design)")
    assert not errors,errors
    browser.close()
    print('Font tests passed')
