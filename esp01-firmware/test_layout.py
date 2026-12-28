"""Exercise the compressed firmware page against a local simulated ESP."""
from pathlib import Path
import os
exec(Path(__file__).with_name('test_ui.py').read_text().split('with sync_playwright()')[0])
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox'])
    p=browser.new_page(viewport={'width':1280,'height':900})
    errors=[]
    p.set_default_timeout(4500)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('dialog',lambda d:d.accept(d.default_value) if d.type=='prompt' else d.accept())
    p.route('**/*',respond)
    p.goto('http://mock.local/')
    p.fill('#key','freecut123');p.click('#login button');p.wait_for_selector('#tabs:visible')
    def check(expression):
        assert p.evaluate(expression),(expression,p.inner_text('#msg'),p.inner_text('#issue'),errors)
    def click(name):p.click('#'+name)
    def field(name,value):
        p.fill('#'+name,str(value));p.locator('#'+name).press('Tab')
    click('shapeBtn');p.select_option('#kind','Square');click('addShape');click('copy')
    click('selectAll');check('picked().length===2')
    click('group');click('turn');click('ungroup')
    check('objects.length===2&&objects.every(o=>o.angle===90)&&picked().length===2')
    click('weld');check('objects.length===1&&chosen().paths.length===1&&chosen().paths[0].length===9')
    click('undo');check('picked().length===2')
    p.click('#geometry summary');p.click('[data-align="x"]')
    check('bounds().w===2')
    p.select_option('#alignTarget','mat');p.click('[data-align="cx"]')
    check('bounds().cx===6')
    click('weld');click('outline')
    check("objects.length===2&&Math.abs(bounds([chosen()]).w-2.2)<1e-6")
    field('offset',-.1);click('outline')
    check('objects.length===3&&Math.abs(bounds([chosen()]).w-2)<0.01')
    click('only');check('cutList().length===1')
    orig=p.evaluate('design');assert orig
    p.select_option('#units','mm')
    check("Math.abs(+$('width').value-50.8)<.2&&+$('gap').value===3.175")
    assert p.evaluate('design')==orig
    field('left',25.4);check("Math.abs(bounds([chosen()]).x-1)<1e-6")
    p.evaluate("shift(objects[0],20,0);compile()")
    check("!!design");click('only');check("!design");click('only')
    p.reload();p.wait_for_selector('#restoreDraft:visible');click('restoreDraft')
    check("objects.length===3&&$('only').checked&&!!design&&unitName()==='mm'")
    assert not job
    p.select_option('#units','in');click('new')
    p.evaluate("""edit(()=>{for(const x of [1,3,9])add({paths:[rectangle(x,2,1,1)],angle:0,name:'A'})})""")
    click('multi');p.locator('#choices input').first.check();check("picked().length===2")
    click('selectAll');p.click('#geometry summary');p.click('[data-space=x]')
    check("bounds([objects[1]]).x===5")
    click('new')
    for fmt in ['png','jpeg']:
        p.evaluate("""async fmt=>{
          let c=document.createElement('canvas');c.width=c.height=150
          const k=c.getContext('2d')
          k.fillStyle='white';k.fillRect(0,0,150,150);k.fillStyle='black';k.fillRect(10,10,130,130)
          k.fillStyle='white';k.fillRect(40,40,70,70)
          const blob=await new Promise(r=>c.toBlob(r,'image/'+fmt))
          await loadFile(new File([blob],'ring.'+fmt))
        }""",fmt)
        check("!$('traceTool').hidden&&$('cut').disabled")
        click('placeTrace');check("chosen().paths.length===2&&bounds().w===3&&!!design")
        click('weld');check("chosen().paths.length===2&&chosen().name==='Welded artwork'")
        click('outline');check("chosen().paths.length===1&&objects.length===2")
        click('undo');click('outside');click('outline');check("chosen().paths.length===2")
        click('outside');click('new')
    p.evaluate("""edit(()=>{for(const x of [1,8])add({paths:[rectangle(x,2,1,1)],angle:0,name:'box'})})""")
    p.check('#only')
    click('frame');p.wait_for_selector('#stop:enabled')
    assert job==b'IN;VS3;FS6;PU800,1600;PU800,1200;PU1200,1200;PU1200,1600;PU800,1600;PU0,0;',job
    state='sent';p.wait_for_selector('#cut:enabled')
    click('cut');p.wait_for_selector('#stop:enabled')
    assert job==b'IN;VS3;FS6;PU800,1600;PD800,1200;PD1200,1200;PD1200,1600;PD800,1600;PU0,0;',job
    assert not errors,errors
    print('Layout, tracing, unit, scope and recovery checks passed')
    browser.close()
