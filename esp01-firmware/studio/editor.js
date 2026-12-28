'use strict'
// All artwork is a list of separate polylines, in inches from the page's top left.
let objects=[],selected=-1,undoStack=[],redoStack=[],drag=null,zoom=1,panX=0,panY=0,failed=false
let lastBody='',lastHeight=12
const mat=$('mat'),viewport=$('viewport'),settings=['speed','pressure','passes']
const chosen=()=>selectionObject(),round=n=>Math.round(n*10000)/10000
const value=id=>{const e=$(id);must(e.value!==''&&Number.isFinite(+e.value)&&(!e.min||+e.value>=+e.min)&&(!e.max||+e.value<=+e.max),'Check '+id+'.');return +e.value}
const motion=()=>settings.map((id,i)=>{let n=value(id);must(Number.isInteger(n)&&n>=1&&n<=(i?10:9),'Check material settings.');return n})
const setMotion=a=>settings.forEach((id,i)=>$(id).value=a[i])
const rectangle=(x,y,w,h)=>[[x,y],[x+w,y],[x+w,y+h],[x,y+h],[x,y]]
function bounds(list=objects){
 let x=Infinity,y=Infinity,r=-Infinity,b=-Infinity
 for(const o of list)for(const path of o.paths)for(const [u,v] of path){
  x=Math.min(x,u);r=Math.max(r,u);y=Math.min(y,v);b=Math.max(b,v)
 }
 return {x,y,r,b,w:r-x,h:b-y,cx:(r+x)/2,cy:(b+y)/2}
}
function mapPoints(o,fn){if(o===bundle){for(const item of picked())mapPoints(item,fn);return}o.paths=o.paths.map(path=>path.map(([x,y])=>fn(x,y)))}
function shift(o,dx,dy){mapPoints(o,(x,y)=>[x+dx,y+dy])}
function rotateBy(o,degrees){
 const {cx,cy}=bounds([o]),a=degrees*Math.PI/180,c=Math.cos(a),s=Math.sin(a)
 mapPoints(o,(x,y)=>[cx+(x-cx)*c-(y-cy)*s,cy+(x-cx)*s+(y-cy)*c])
 if(o===bundle)for(const item of picked())turnMetadata(item,degrees)
 turnMetadata(o,degrees)
}
function checkProject(data){
 must(data.format==='FreecutStudio1'&&[12,24].includes(data.height)&&Array.isArray(data.objects)&&data.objects.length<=500,'Invalid project or more than 500 objects.')
 let points=0
 for(const o of data.objects){
  if(o.parts)validateGroup(o,o.paths.length,0)
  must(typeof o.name==='string'&&Number.isFinite(o.angle)&&Array.isArray(o.paths)&&o.paths.length,'Invalid artwork.')
  for(const line of o.paths){
   must(Array.isArray(line)&&line.length>=2,'Invalid outline.')
   points+=line.length
   must(points<=40000,'Simplify the project to 40,000 points or fewer.')
   for(const p of line)must(Array.isArray(p)&&p.length===2&&p.every(n=>Number.isFinite(n)&&Math.abs(n)<1000),'Invalid coordinates.')
  }
 }
 must(Array.isArray(data.settings)&&data.settings.length===3&&data.settings.every((n,i)=>Number.isInteger(n)&&n>0&&n<=(i?10:9)),'Invalid job settings.')
}
function snapshot(){return JSON.stringify({format:'FreecutStudio1',objects,selected,others,only:$('only').checked,height,settings:motion()})}
function restore(data){
 checkProject(data)
 objects=data.objects;height=data.height;selected=Number.isInteger(data.selected)&&objects[data.selected]?data.selected:objects.length-1
 others=Array.isArray(data.others)?Array.from(new Set(data.others.filter(i=>Number.isInteger(i)&&i!==selected&&objects[i]))):[]
 bundle.angle=0;$('only').checked=data.only===true
 setMotion(data.settings);$('preset').value='custom';refreshEditor()
}
function remember(s){
 undoStack.push(s);redoStack=[]
 while(undoStack.length>25||undoStack.reduce((a,b)=>a+b.length,0)>8000000)undoStack.shift()
}
function edit(fn){
 if(working||locked||drag)return
 let before
 try{
  before=snapshot();checkProject(JSON.parse(before));fn()
  checkProject({format:'FreecutStudio1',objects,height,settings:motion()})
  remember(before);failed=false;note('');refreshEditor();saveDraft()
 }catch(e){if(before)restore(JSON.parse(before));note(e.message)}
}
function historyStep(from,to){
 if(!from.length||working||locked||drag)return
 to.push(snapshot());failed=false;restore(JSON.parse(from.pop()));saveDraft()
}
function add(o){objects.push(o);selectOne(objects.length-1)}
function placement(o){
 const b=bounds([o]),pos=.5+(objects.length%8)*.25
 shift(o,Math.min(pos,Math.max(0,12-b.w))-b.x,Math.min(pos,Math.max(0,height-b.h))-b.y)
 add(o)
}
function refreshEditor(){
 $('object').replaceChildren(...objects.map((o,i)=>new Option((i+1)+' · '+o.name,i)))
 $('object').selectedIndex=selected;showChoices()
 $('matSize').value=height
 $('size').textContent=matLabel()
 $('name').textContent=chosen()?.name||'Cutting mat'
 $('name').title=chosen()?.text?.method==='trace'?'Traced from device font':''
 if(chosen()){
  const b=bounds([chosen()])
  for(const [id,n] of Object.entries({left:b.x,top:b.y,width:b.w,high:b.h,angle:chosen().angle}))$(id).value=round(n*(id==='angle'?1:unitFactor()))
 }
 $('transform').hidden=!chosen()
 compile();fitCanvas()
}
function compile(){
 design=hash='';moves=[];$('issue').textContent=''
 $('meta').textContent='Import SVG, FCJ, PNG or JPEG, add text, or start with a shape.'
 if(failed)$('issue').textContent='Import failed. Check the file or edit the mat to continue.'
 const job=cutList()
 $('scopeCount').textContent=job.length+' of '+objects.length+' objects'
 if(job.length&&!failed)try{
  const [speed,pressure,passes]=motion(),area=bounds(job)
  must(area.x>=-1e-8&&area.y>=-1e-8&&area.r<=12+1e-8&&area.b<=height+1e-8,'Outside the mat. Move or resize the artwork before cutting.')
  let body='IN;VS'+speed+';FS'+pressure+';',distance=0,travel=0,last=[0,0],points=[]
  function move(x,y,down){
   const a=Math.round(y*400),b=Math.round((12-x)*400)
   if(down&&a===last[0]&&b===last[1])return
   const d=Math.hypot(a-last[0],b-last[1])/400
   if(down)distance+=d
   travel+=d;last=[a,b]
   body+=(down?'PD':'PU')+a+','+b+';'
   must(body.length<=163840,'Job exceeds 160 KiB. Reduce copies, detail or passes.')
   points.push([a,b,down,body.length])
  }
  for(let i=0;i<passes;i++)for(const o of job)for(const line of o.paths){
   let start=points.length
   line.forEach(([x,y],n)=>move(x,y,n>0))
   must(points.length>start+1,'A path is smaller than one cutter step.')
  }
  move(12,0,false)
  design=body;hash=sha256(body);moves=points
  let est=Math.ceil(Math.max(body.length/960,travel/(speed*.45)))
  $('meta').textContent=job.length+' objects · '+measure(area.w)+' × '+measure(area.h)+' '+unitName()+' footprint · '+(area.h*area.w*unitFactor()**2).toFixed(1)+' '+unitName()+'²\n'+measure(distance)+' '+unitName()+' cut · ~'+est+' s (rough estimate) · '+(points.length+3)+' commands · '+(body.length/1024).toFixed(1)+' / 160 KiB · '+storage+' KiB free on ESP'
 }catch(e){$('issue').textContent=e.message}
 paint();buttons()
}
function studioButtons(st){
 const busy=working||locked,off=busy||current.flow==='1'||['fault','offline'].includes(st)
 for(const el of document.querySelectorAll('#editTools button,#transform input,#transform button,#textTool input,#textTool button,#shapeTool button,#matSize,#passes,#preset,#savePreset,#delPreset,#object,#project'))el.disabled=busy
 layoutButtons(busy)
 $('undo').disabled=busy||!undoStack.length;$('redo').disabled=busy||!redoStack.length
 $('editText').disabled=busy||!chosen()?.text
 $('cut').disabled=$('frame').disabled=off||!design||!!drag||failed||!$('traceTool').hidden
 $('testCut').disabled=off||!!drag
 $('repeat').disabled=off||!lastBody||lastHeight!==height||!!drag
}
function fitCanvas(){
 const base=Math.min((viewport.clientWidth||480)/12,(viewport.clientHeight||480)/height)
 mat.width=960;mat.height=height*80
 mat.style.cssText='flex:none;max-width:none;width:'+12*base*zoom+'px;height:'+height*base*zoom+'px;transform:translate('+panX+'px,'+panY+'px)'
 $('zoomLabel').textContent=Math.round(zoom*100)+'%'
 paint()
}
function handles(b){return [[b.x,b.y],[b.r,b.y],[b.r,b.b],[b.x,b.b],[b.cx,b.y>.42?b.y-.34:b.b+.34]]}
function paint(){
 if(tab!=='cutting'||!token)return
 const k=960/(mat.getBoundingClientRect().width||600)
 ctx.clearRect(0,0,960,mat.height)
 for(let i=0;i<=height;i++){
  ctx.strokeStyle=i%3?'#d3e5db':'#abcdbe';ctx.lineWidth=1;ctx.beginPath()
  ctx.moveTo(i*80,0);ctx.lineTo(i*80,mat.height);ctx.moveTo(0,i*80);ctx.lineTo(960,i*80);ctx.stroke()
  if(i){ctx.fillStyle='#6e9384';ctx.font='14px system-ui';if(i<12)ctx.fillText(round(i*unitFactor()),i*80+4,17);ctx.fillText(round(i*unitFactor()),4,i*80-4)}
 }
 ctx.fillStyle='#296eaf';ctx.beginPath();ctx.arc(954,6,6,0,7);ctx.fill()
 ctx.lineWidth=Math.max(1,1.45*k);ctx.lineJoin='round'
 let active=hash&&current.id===hash?current.n:0
 if(moves.length&&!drag){
  drawExcluded(k)
  let prev=[960,0]
  for(const [x,y,d,n] of moves){
   const p=[960-y/5,x/5]
   if(d){ctx.strokeStyle=n<=active?'#08ae68':'#173638';ctx.beginPath();ctx.moveTo(...prev);ctx.lineTo(...p);ctx.stroke()}
   prev=p
  }
 }else for(const o of objects)for(const line of o.paths){
  ctx.strokeStyle=drag?'#15463c':'#b44125';ctx.beginPath()
  line.forEach(([x,y],i)=>ctx[i?'lineTo':'moveTo'](x*80,y*80));ctx.stroke()
 }
 if(chosen()&&!locked){
  const b=bounds([chosen()])
  if(others.length)for(const o of picked()){let r=bounds([o]);ctx.strokeStyle='#218cb0';ctx.lineWidth=k;ctx.strokeRect(r.x*80,r.y*80,r.w*80,r.h*80)}
  ctx.strokeStyle='#0968af';ctx.lineWidth=k;ctx.setLineDash([5*k,3*k]);ctx.strokeRect(b.x*80,b.y*80,b.w*80,b.h*80);ctx.setLineDash([])
  handles(b).forEach(([x,y],i)=>{
   ctx.fillStyle=i===4?'#0968af':'white';ctx.beginPath()
   if(i===4)ctx.arc(x*80,y*80,k*5,0,7)
   else ctx.rect(x*80-4*k,y*80-4*k,8*k,8*k)
   ctx.fill();ctx.stroke()
  })
 }
}
function xy(e){const r=mat.getBoundingClientRect();return [(e.clientX-r.left)*12/r.width,(e.clientY-r.top)*height/r.height]}
function snap(v){return $('snap').checked?unitFactor()===1?Math.round(v*8)/8:Math.round(v*25.4)/25.4:v}
viewport.onpointerdown=e=>{
 if(locked||working||drag||!objects.length||e.button!==0)return
 let [x,y]=xy(e)
 if($('pan').checked)drag={pan:true,x:e.clientX-panX,y:e.clientY-panY}
 else{
  const tol=12*10/mat.getBoundingClientRect().width
  let handle=chosen()?handles(bounds([chosen()])).findIndex(([a,b])=>Math.hypot(a-x,b-y)<tol):-1
  if(handle<0||e.shiftKey){
   const hit=objects.map(o=>bounds([o])).findLastIndex(b=>x>=b.x-.04&&x<=b.r+.04&&y>=b.y-.04&&y<=b.b+.04)
   if(hit<0)return
   if(e.shiftKey||($('multi').checked&&!indices().includes(hit))){toggleIndex(hit);return}
   if(!indices().includes(hit)){selectOne(hit);saveDraft()}
   refreshEditor()
  }
  drag={handle,x,y,b:bounds([chosen()]),source:JSON.stringify(picked()),angle:bundle.angle,before:snapshot()}
 }
 viewport.setPointerCapture(e.pointerId);buttons()
}
viewport.onpointermove=e=>{
 if(!drag)return
 if(drag.pan){panX=e.clientX-drag.x;panY=e.clientY-drag.y;fitCanvas();return}
 const [x,y]=xy(e),d=drag,b=d.b
 const list=indices()
 JSON.parse(d.source).forEach((item,i)=>objects[list[i]]=item)
 bundle.angle=d.angle
 const o=chosen()
 if(d.handle<0)shift(o,snap(b.x+x-d.x)-b.x,snap(b.y+y-d.y)-b.y)
 else if(d.handle===4)rotateBy(o,(Math.atan2(y-b.cy,x-b.cx)-Math.atan2(d.y-b.cy,d.x-b.cx))*180/Math.PI)
 else{
  const [a,c]=handles(b)[(d.handle+2)%4]
  let sx=b.w?Math.max(.01,Math.abs((snap(x)-a)/b.w)):1,sy=b.h?Math.max(.01,Math.abs((snap(y)-c)/b.h)):1
  if($('ratio').checked)sx=sy=Math.max(sx,sy)
  mapPoints(o,(u,v)=>[a+(u-a)*sx,c+(v-c)*sy])
 }
 paint()
}
viewport.onpointerup=viewport.onpointercancel=e=>{
 if(!drag)return
 const d=drag;drag=null
 if(!d.pan){
  if(e.type==='pointercancel')return restore(JSON.parse(d.before))
  if(d.before!==snapshot()){remember(d.before);failed=false;saveDraft()}
 }
 refreshEditor()
}
$('object').onchange=()=>{selectOne($('object').selectedIndex);refreshEditor();saveDraft()}
$('matSize').onchange=()=>edit(()=>{height=+$('matSize').value;zoom=1;panX=panY=0})
for(const id of ['left','top','width','high','angle'])$(id).onchange=()=>edit(()=>{
 const o=chosen(),b=bounds([o]),v=value(id)/(id==='angle'?1:unitFactor())
 if(id==='left'||id==='top')shift(o,id==='left'?v-b.x:0,id==='top'?v-b.y:0)
 else if(id==='angle')rotateBy(o,v-o.angle)
 else{
  let sx=id==='width'?v/b.w:1,sy=id==='high'?v/b.h:1
  if($('ratio').checked)sx=sy=id==='width'?sx:sy
  mapPoints(o,(x,y)=>[b.x+(x-b.x)*sx,b.y+(y-b.y)*sy])
 }
})
$('turn').onclick=()=>edit(()=>rotateBy(chosen(),90))
for(let axis of ['X','Y'])$('flip'+axis).onclick=()=>edit(()=>{
 let o=chosen(),b=bounds([o]);mapPoints(o,(x,y)=>axis==='X'?[b.x+b.r-x,y]:[x,b.y+b.b-y])
})
$('copy').onclick=()=>edit(()=>{
 const copies=JSON.parse(JSON.stringify(picked()))
 copies.forEach(o=>{shift(o,.25,.25);objects.push(o)})
 selectList(copies.map(o=>objects.indexOf(o)))
})
$('remove').onclick=()=>edit(()=>{removePicked();selectOne(objects.length-1)})
$('undo').onclick=()=>historyStep(undoStack,redoStack)
$('redo').onclick=()=>historyStep(redoStack,undoStack)
$('new').onclick=()=>{if(!objects.length||confirm('Clear the mat and local draft?'))edit(()=>{objects=[];selectOne(-1);$('only').checked=false;cancelTrace();panX=panY=0;zoom=1})}
$('plus').onclick=()=>{zoom=Math.min(6,zoom*1.25);fitCanvas()}
$('minus').onclick=()=>{zoom=Math.max(.5,zoom/1.25);fitCanvas()}
$('fit').onclick=()=>{zoom=1;panX=panY=0;fitCanvas()}
window.addEventListener('resize',fitCanvas)
new ResizeObserver(fitCanvas).observe(viewport)
function importJob(lines,name){
 must(lines.length>=5&&lines[0]==='IN;'&&/^VS[1-9];$/.test(lines[1])&&/^FS([1-9]|10);$/.test(lines[2])&&lines.at(-1)==='PU0,0;','Invalid job header or missing home.')
 const paths=[]
 let point=null,path=null
 for(const l of lines.slice(3,-1)){
  const m=/^P([DU])(\d{1,5}),(\d{1,4});$/.exec(l)
  must(m&&+m[2]<=9600&&+m[3]<=4800,'Expected 12 × 12 or 12 × 24 mat coordinates and PU/PD commands.')
  const next=[12-m[3]/400,m[2]/400]
  if(m[1]==='U'){point=next;path=null}
  else{
   must(point,'Missing blade-up start position.')
   if(!path){path=[point];paths.push(path)}
   path.push(next)
  }
 }
 must(paths.length,'No cut paths found.')
 const o={name,paths,angle:0}
 edit(()=>{
  if(objects.length&&/\.fcj$/i.test(name)){
   if(!confirm('Open the FCJ as a new job with its original pressure, speed and placement? This replaces the current mat.'))return
   objects=[]
  }
  if(!objects.length){
   setMotion([+lines[1].slice(2,-1),+lines[2].slice(2,-1),1])
   $('preset').value=profiles.findIndex(a=>a.slice(1).every((n,i)=>n===motion()[i]))
   if($('preset').selectedIndex<0)$('preset').value='custom'
   if(bounds([o]).b>12)height=24
  }else return placement(o)
  add(o)
 })
}
async function loadFile(file){
 if(!token||!file||working||locked||tab!=='cutting')return
 const request=++version
 try{
  if(/\.(png|jpe?g)$/i.test(file.name))return await loadTrace(file,request)
  cancelTrace()
  must(file.size<=1048576,'Maximum input size is 1 MiB.')
  const bytes=new Uint8Array(await file.arrayBuffer())
  if(request!==version)return
  if(/\.svg$/i.test(file.name)){svg=new TextDecoder().decode(bytes);importJob(svgJob(),file.name)}
  else importJob(fcj(bytes),file.name)
 }catch(e){failed=true;compile();note(e.message)}
}
$('file').onchange=e=>{loadFile(e.target.files[0]);e.target.value=''}
$('drop').onkeydown=e=>{if(e.key==='Enter')$('file').click()}
$('save').onclick=()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([snapshot()],{type:'application/json'}))
 a.download='Freecut-Studio.freecut';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
$('open').onclick=()=>$('project').click()
$('project').onchange=async e=>{
 const file=e.target.files[0];e.target.value=''
 if(!file)return
 try{
  must(file.size<=4000000,'Project exceeds 4 MB.')
  const data=JSON.parse(await file.text());checkProject(data)
  if(!objects.length||confirm('Replace current artwork?'))edit(()=>restore(data))
 }catch(err){note(err.message)}
}
$('shapeBtn').onclick=()=>{$('shapeTool').hidden=!$('shapeTool').hidden;$('textTool').hidden=true}
$('addShape').onclick=()=>edit(()=>{
 let name=$('kind').value,n=name==='Triangle'?3:name==='Star'?value('sides')*2:name==='Polygon'?value('sides'):120
 must(Number.isInteger(value('sides')),'Use a whole number of sides.')
 let line=[]
 if(['Rectangle','Square'].includes(name))line=rectangle(0,0,2,name==='Square'?2:1.25)
 else for(let i=0;i<n;i++){
  const a=i*Math.PI*2/n,r=name==='Star'&&i%2?.45:1
  line.push([r*Math.sin(a),-r*Math.cos(a)*(name==='Ellipse'?.65:1)])
 }
 if(!['Rectangle','Square'].includes(name))line.push(line[0])
 placement({name,paths:[line],angle:0})
})
function grid(fill){edit(()=>{
 let o=chosen(),b=bounds([o]),gap=value('gap')/unitFactor(),w=b.w+gap,h=b.h+gap
 let cols=fill?Math.floor((11.5+gap)/w):value('cols'),rows=fill?Math.floor((height-.5+gap)/h):value('rows')
 must(rows&&cols&&Number.isInteger(rows)&&Number.isInteger(cols)&&rows*cols+objects.length<=501,'Grid must fit and contain at most 500 objects.')
 must(rows*cols*o.paths.reduce((n,p)=>n+p.length,0)<=40000,'Reduce copies or artwork detail.')
 if(fill)shift(o,.25-b.x,.25-b.y)
 let original=selected
 for(let i=1;i<rows*cols;i++){
  let copy=JSON.parse(JSON.stringify(o));shift(copy,i%cols*w,Math.floor(i/cols)*h);add(copy)
 }
 selectOne(original)
})}
$('grid').onclick=()=>grid(false);$('fill').onclick=()=>grid(true)
$('weed').onclick=()=>edit(()=>{
 const b=bounds([chosen()]),p=value('gap')/unitFactor()
 must(p>0,'Choose a gap greater than zero.')
 add({name:'Weeding box',angle:0,paths:[rectangle(b.x-p,b.y-p,b.w+2*p,b.h+2*p)]})
})
function getLocal(k,fallback){try{return JSON.parse(localStorage.getItem('studio.'+k))??fallback}catch{return fallback}}
function putLocal(k,v){try{localStorage.setItem('studio.'+k,JSON.stringify(v));return true}catch{return false}}
function theme(dark){document.body.classList.toggle('dark',dark);$('theme').textContent=dark?'Light':'Dark'}
theme(getLocal('dark',false))
$('theme').onclick=()=>{const d=!document.body.classList.contains('dark');theme(d);putLocal('dark',d)}
let presets=getLocal('profiles',[]),profiles=[['Vinyl stickers',3,6,1],...presets]
function menu(i){
 $('preset').replaceChildren(...profiles.map(([n],j)=>new Option(n,j)),new Option('Custom','custom'))
 $('preset').value=i
}
menu(0)
$('preset').onchange=e=>{if(e.target.value!=='custom')setMotion(profiles[e.target.value].slice(1));compile();saveDraft()}
for(const id of settings)$(id).oninput=()=>{$('preset').value='custom';compile();saveDraft()}
$('savePreset').onclick=()=>{
 const name=prompt('Material profile name')?.trim();if(!name)return
 try{
  const i=presets.findIndex(p=>p[0]===name)
  if(i>=0)presets[i]=[name,...motion()];else presets.push([name,...motion()])
  profiles=[profiles[0],...presets];menu(i<0?presets.length:i+1)
  must(putLocal('profiles',presets),'Storage unavailable.')
 }catch(e){note(e.message)}
}
$('delPreset').onclick=()=>{
 let i=+$('preset').value
 if(!(i>0))return note('Only custom profiles can be deleted.')
 presets.splice(i-1,1);profiles.splice(i,1);putLocal('profiles',presets);menu('custom')
}
const fonts={'Matline Sans':'FONT_SANS_BASE64','Matline Serif':'FONT_SERIF_BASE64'}
const userFonts=getLocal('fonts',{})
function fontOption(n,b){fonts[n]=b;$('font').add(new Option(n,n))}
for(const [name,data] of Object.entries(userFonts))fontOption(name,data)
function decodeFont(b){return opentype.parse(Uint8Array.from(atob(b),ch=>ch.charCodeAt(0)).buffer)}
$('fontFile').onchange=async e=>{
 const f=e.target.files[0];e.target.value=''
 if(!f)return
 try{
  must(f.size<=3000000&&/\.(otf|ttf)$/i.test(f.name),'Choose a TTF or OTF file under 3 MB.')
  const data=new Uint8Array(await f.arrayBuffer()),n='Local · '+f.name
  let raw=''
  for(let i=0;i<data.length;i+=8192)raw+=String.fromCharCode(...data.subarray(i,i+8192))
  let b=btoa(raw);decodeFont(b)
  if(!fonts[n])fontOption(n,b)
  fonts[n]=userFonts[n]=b;$('font').value=n;previewType()
  note(putLocal('fonts',userFonts)?'Font saved in this browser.':'Font available for this session only. Browser storage full.')
 }catch(err){note(err.message)}
}
$('textBtn').onclick=()=>{
 $('textTool').hidden=!$('textTool').hidden;$('shapeTool').hidden=true
 const t=chosen()?.text
 if(t){
  if(t.font.startsWith('Device · ')&&!knownType(t.font))registerType(t.font.slice(9))
  for(const id of ['letters','pt','track','font','align'])$(id).value=t[id]
  if(t.font===typedFont)$('familyName').value=t.family||''
  previewType()
 }
 if(!$('textTool').hidden)$('letters').focus()
}
async function lettering(update){
 const fontId=$('font').value,source=chosen()
 let native=null
 if(nativeTypes.has(fontId)){
  try{
   const blob=await nativeTypes.get(fontId).blob()
   must(blob.size<=16000000,'Large font.')
   native=opentype.parse(await blob.arrayBuffer())
  }catch{
   if(!confirm('Cannot open this font file. Trace the browser rendering instead?'))return
  }
  if(fontId!==$('font').value||source!==chosen()||!token)return
 }

 edit(()=>{
  const text=Object.fromEntries(['letters','font','pt','track','align'].map(id=>[id,$(id).value]))
  must(text.letters.trim()&&text.letters.length<=500,'Enter up to 500 characters.')
  const size=value('pt'),tracking=value('track')
  let paths=[]
  if(isDevice(text.font)&&!native){
   text.family=currentFamily()
   must(canRender(text.family),'Font unavailable. Check the family name or import the font file.')
   paths=traceLetters(text,size,tracking)
   text.method='trace'
  }else{
  must(native||fonts[text.font],'Import the original font to edit this text.')
  const f=native||decodeFont(fonts[text.font])
  text.method='outline'
  const lines=text.letters.split('\n')
  let total=0
  lines.forEach((line,i)=>{
   const glyphs=Array.from(line,c=>{
    must(f.charToGlyphIndex(c),'Missing glyph “'+c+'”. Try another font.')
    return f.charToGlyph(c)
   })
   const advance=g=>size*g.advanceWidth/f.unitsPerEm+tracking
   const width=glyphs.reduce((n,g)=>n+advance(g),0)-tracking
   let x=({Left:0,Center:-.5,Right:-1})[text.align]*width
   for(const g of glyphs){
    let curve,prev
    function addPoint(a,b){
     must(++total<40000,'Too many points. Shorten the text.')
     curve.push([a/72,b/72])
    }
    for(const c of g.getPath(x,i*size*1.2,size).commands){
     if(c.type==='M'){curve=[];paths.push(curve);addPoint(c.x,c.y)}
     else if(c.type==='Z'){if(curve.length)curve.push(curve[0])}
     else if(c.type==='L')addPoint(c.x,c.y)
     else if(c.type==='Q'||c.type==='C'){
      const cubic=c.type==='C',steps=Math.min(64,Math.max(4,Math.ceil(Math.sqrt(size)*1.2)))
      for(let j=1;j<=steps;j++){
       const t=j/steps,u=1-t
       const calc=k=>cubic?u**3*prev[k]+3*u*u*t*c[k+'1']+3*u*t*t*c[k+'2']+t**3*c[k]:u*u*prev[k]+2*u*t*c[k+'1']+t*t*c[k]
       addPoint(calc('x'),calc('y'))
      }
     }
     prev=c
    }
    x+=advance(g)
   }
  })
  }
  const o={name:text.letters.slice(0,28),text,angle:0,paths:paths.filter(p=>p.length>2)}
  must(o.paths.length,'No glyph outlines.')
  // Cut inner contours before outside edges.
  const area=p=>Math.abs(p.slice(1).reduce((a,[x,y],i)=>a+x*p[i][1]-y*p[i][0],0))
  o.paths.sort((a,b)=>area(a)-area(b))
  if(update){
   let b=bounds([chosen()]);rotateBy(o,chosen().angle)
   let next=bounds([o]);shift(o,b.x-next.x,b.y-next.y);objects[selected]=o
  }else placement(o)
  $('textTool').hidden=true
 })
}
$('addText').onclick=()=>lettering(false);$('editText').onclick=()=>lettering(true)
function runJob(body,question,save=false){
 if(!body||working||locked||drag||!confirm(question+'\nConfirm mat, home and clearance. Stay with the cutter.'))return
 const id=sha256(body)
 act(async()=>{
  must(!locked&&current.flow!=='1'&&!['offline','fault'].includes(current.state),'Bridge unavailable or busy.')
  if(['upload','ready'].includes(current.state))must(confirm('Replace the job already staged on the bridge?'),'Cancelled.')
  await send('begin:'+id)
  for(let i=0;i<body.length;i+=1024){
   await send('data:'+i+':'+body.slice(i,i+1024))
   note('Uploading '+Math.ceil(current.total/body.length*100)+'%')
  }
  await send('finish');must(current.id===id&&current.state==='ready','Job changed.')
  await send('start:'+id)
  if(save){lastBody=body;lastHeight=height}
  note('Wait for all motion to finish before unloading.')
 })
}
$('cut').onclick=()=>runJob(design,($('only').checked?'Cut selected objects only · ':'Cut all ')+cutList().length+' objects with '+$('passes').value+' pass(es)?',true)
$('repeat').onclick=()=>runJob(lastBody,'Repeat the last submitted design at its ORIGINAL settings and position, even if the current preview has changed?')
function toolBody(paths,cut){
 const [speed,force]=motion()
 let s='IN;VS'+speed+';FS'+force+';'
 for(const line of paths)line.forEach(([x,y],i)=>{
  must(x>=-1e-8&&y>=-1e-8&&x<=12+1e-8&&y<=height+1e-8,'Move the test position onto the mat.')
  s+=(cut&&i?'PD':'PU')+Math.round(y*400)+','+Math.round((12-x)*400)+';'
 })
 return s+'PU0,0;'
}
$('frame').onclick=()=>{
 if(!design)return
 const b=bounds(cutList())
 runJob(toolBody([rectangle(b.x,b.y,b.w,b.h)],false),($('only').checked?'Frame selection':'Frame all artwork')+' with the blade raised? The carriage and mat will move.')
}
$('testCut').onclick=()=>{
 try{
  const pos=prompt('Test cut · left, top in '+unitName()+' for a '+measure(.5)+' '+unitName()+' square and triangle. Choose unused material.',measure(.5)+', '+measure(.5))
  if(pos===null)return
  must(/^\s*\d*\.?\d+\s*,\s*\d*\.?\d+\s*$/.test(pos),'Enter two numbers separated by a comma.')
  const [x,y]=pos.split(',').map(n=>Number(n)/unitFactor())
  const triangle=[[x+.25,y+.08],[x+.42,y+.4],[x+.08,y+.4],[x+.25,y+.08]]
  runJob(toolBody([triangle,rectangle(x,y,.5,.5)],true),'Make one test cut at '+measure(x)+', '+measure(y)+' '+unitName()+'? Speed '+value('speed')+', pressure '+value('pressure')+'.')
 }catch(e){note(e.message)}
}
document.addEventListener('keydown',e=>{
 if(tab!=='cutting'||!token||working||locked||drag||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return
 const k=e.key.toLowerCase()
 if(e.ctrlKey||e.metaKey){
  const id=({a:'selectAll',z:e.shiftKey?'redo':'undo',y:'redo',d:'copy',s:'save',o:'open'})[k]
  if(id&&(id!=='copy'||chosen())){e.preventDefault();$(id).click()}
 }else if(chosen()){
  if(k==='delete')$('remove').click()
  if(k==='r')$('turn').click()
  const step=({arrowleft:[-1,0],arrowright:[1,0],arrowup:[0,-1],arrowdown:[0,1]})[k]
  if(step){e.preventDefault();edit(()=>shift(chosen(),...step.map(n=>n*(unitFactor()===1?(e.shiftKey?.125:.01):(e.shiftKey?1:.1)/25.4))))}
 }
})
