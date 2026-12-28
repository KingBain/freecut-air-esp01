'use strict'
// Indices refer to the current project. A temporary selection never owns paths.
let others=[]
const bundle={angle:0}
function indices(){return [selected,...others].filter(i=>objects[i]).sort((a,b)=>a-b)}
function picked(){return indices().map(i=>objects[i])}
function selectionObject(){
 if(!others.length)return objects[selected]
 bundle.name=(others.length+1)+' selected'
 bundle.paths=picked().flatMap(o=>o.paths)
 return bundle
}
function selectOne(i){selected=i;others=[];bundle.angle=0}
function selectList(list){selectOne(list.at(-1)??-1);others=list.slice(0,-1)}
function toggleIndex(i){
 const list=indices()
 if(!list.includes(i))list.push(i)
 else if(list.length>1)list.splice(list.indexOf(i),1)
 selectList(list);refreshEditor();saveDraft()
}
function removePicked(){
 const set=new Set(indices())
 objects=objects.filter((o,i)=>!set.has(i))
}
function replacePicked(items){
 const start=indices()[0]
 removePicked();objects.splice(start,0,...items);selectList(items.map((_,i)=>start+i))
}
function turnMetadata(o,d){
 o.angle=((o.angle+d)%360+360)%360
 if(o.parts)o.parts.forEach(p=>turnMetadata(p,d))
}
function validateGroup(o,n,depth){
 must(depth<12&&Array.isArray(o.parts)&&o.parts.length>=2&&o.parts.length<=500,'Invalid group or groups nested too deeply.')
 let total=0
 for(const p of o.parts){
  must(typeof p.name==='string'&&Number.isFinite(p.angle)&&Number.isInteger(p.count)&&p.count>0,'Invalid group member.')
  if(p.parts)validateGroup(p,p.count,depth+1)
  total+=p.count
 }
 must(total===n,'Group outlines are missing.')
}
function splitGroup(o){
 let at=0
 return o.parts.map(({count,...meta})=>({...meta,paths:o.paths.slice(at,at+=count)}))
}
$('group').onclick=()=>edit(()=>{
 const items=picked(),parts=items.map(({paths,...meta})=>({...meta,count:paths.length}))
 replacePicked([{name:'Group ('+items.length+')',angle:0,parts,paths:items.flatMap(o=>o.paths)}])
})
$('ungroup').onclick=()=>edit(()=>replacePicked(splitGroup(chosen())))
$('selectAll').onclick=()=>{selectList(objects.map((_,i)=>i));refreshEditor();saveDraft()}
$('multi').onchange=()=>{if(!$('multi').checked)selectOne(selected);refreshEditor();saveDraft()}
function showChoices(){
 const div=$('choices'),set=new Set(indices())
 div.replaceChildren();div.hidden=!$('multi').checked
 if(div.hidden)return
 objects.forEach((o,i)=>{
  const label=document.createElement('label'),box=document.createElement('input')
  box.type='checkbox';box.checked=set.has(i);box.onchange=()=>toggleIndex(i)
  label.append(box,' '+(i+1)+' · '+o.name);div.append(label)
 })
}
function cutList(){return $('only').checked?picked():objects}
$('only').onchange=()=>{compile();saveDraft()}
function drawExcluded(k){
 if(!$('only').checked)return
 const set=new Set(indices())
 ctx.strokeStyle='#9aa9a6'
 objects.forEach((o,i)=>{if(!set.has(i))for(const path of o.paths){
  ctx.beginPath();path.forEach(([x,y],j)=>ctx[j?'lineTo':'moveTo'](x*80,y*80));ctx.stroke()
 }})
}
function layoutButtons(busy){
 const n=indices().length
 for(const e of document.querySelectorAll('#choices input,#multi,#only,#units,#alignTarget,#traceTool input,#traceTool button,#recovery button'))e.disabled=busy||!!drag
 $('selectAll').disabled=busy||!objects.length
 $('group').disabled=busy||n<2
 $('ungroup').disabled=busy||n!==1||!objects[selected]?.parts
 $('grid').disabled=$('fill').disabled=busy||n!==1
 for(const e of document.querySelectorAll('[data-align]'))e.disabled=busy||!n||(n<2&&$('alignTarget').value==='selection')
 for(const e of document.querySelectorAll('[data-space]'))e.disabled=busy||n<3
}
$('alignTarget').onchange=buttons
for(const e of document.querySelectorAll('[data-align]'))e.onclick=()=>edit(()=>{
 const key=e.dataset.align,horizontal=['x','cx','r'].includes(key)
 const toMat=$('alignTarget').value==='mat'
 const target=toMat?{x:0,y:0,cx:6,cy:height/2,r:12,b:height}:bounds(picked())
 for(const o of toMat?[chosen()]:picked()){
  const d=target[key]-bounds([o])[key]
  shift(o,horizontal?d:0,horizontal?0:d)
 }
})
for(const e of document.querySelectorAll('[data-space]'))e.onclick=()=>edit(()=>{
 const k=e.dataset.space,w=k==='x'?'w':'h'
 const list=picked().map(o=>({o,b:bounds([o])})).sort((a,b)=>a.b[k]-b.b[k])
 const area=bounds(picked()),gap=(area[w]-list.reduce((n,a)=>n+a.b[w],0))/(list.length-1)
 must(gap>=-1e-8,'Spread the selection farther apart first.')
 let pos=area[k]
 for(const {o,b} of list){shift(o,k==='x'?pos-b.x:0,k==='y'?pos-b.y:0);pos+=b[w]+gap}
})
const unitName=()=>$('units').value,unitFactor=()=>unitName()==='mm'?25.4:1
const measure=n=>round(n*unitFactor())
const matLabel=()=>measure(12)+' × '+measure(height)+' '+unitName()+' · '+measure(1)+' '+unitName()+' grid'
let factor=1
function configureUnits(){
 const f=unitFactor()
 for(const id of ['gap','offset','traceWidth']){
  const el=$(id)
  if(el.value!=='')el.value=+(+el.value/factor*f).toFixed(8)
  el.step='any'
 }
 factor=f
 $('gap').max=12*f
 for(const id of ['width','high','left','top']){
  $(id).step=f===1?'.01':'.1'
  if($(id).min)$(id).min=.0025*f
 }
 for(const e of document.querySelectorAll('.unit'))e.textContent=unitName()
 for(const e of $('matSize').options)e.textContent=measure(12)+' × '+measure(+e.value)+' '+unitName()
 $('snapLabel').textContent=f===1?'Snap ⅛″':'Snap 1 mm'
 $('marginLabel').textContent=f===1?'¼″':'6.35 mm'
}
$('units').value=getLocal('units','in')==='mm'?'mm':'in'
configureUnits()
$('size').textContent=matLabel()
$('units').onchange=()=>{configureUnits();putLocal('units',unitName());refreshEditor()}

// Save just editable artwork, never credentials, command queues or progress.
function saveDraft(){
 if(!$('recovery').hidden){$('autosave').textContent='Resolve the saved draft above to enable autosave.';return}
 let ok=false
 try{
  if(!objects.length){localStorage.removeItem('studio.draft');$('autosave').textContent='';return}
  ok=putLocal('draft',JSON.parse(snapshot()))
 }catch{}
 $('autosave').textContent=ok?'Mat saved in this browser':'Autosave unavailable. Save a project file.'
}
function offerRecovery(){
 if(objects.length)return
 const d=getLocal('draft',null)
 if(d?.objects?.length)$('recovery').hidden=false
}
$('restoreDraft').onclick=()=>{
 try{
  const d=getLocal('draft',null);checkProject(d)
  if(objects.length&&!confirm('Replace the current mat with the saved draft?'))return
  undoStack=[];redoStack=[];failed=false;restore(d)
  $('recovery').hidden=true;saveDraft();note('Mat restored. Check the selection before cutting.')
 }catch{note('Unable to restore this draft.')}
}
$('ignoreDraft').onclick=()=>{$('recovery').hidden=true;saveDraft()}

// Normalize each object's contour nesting before merging separate objects.
const clipScale=10000
ClipperLib.Error=message=>{throw Error(message)}
function rings(o){
 if(o.parts)return splitGroup(o).flatMap(rings)
 const C=ClipperLib.Clipper
 const rows=o.paths.map(line=>{
  const path=line.map(([x,y])=>({X:Math.round(x*clipScale),Y:Math.round(y*clipScale)}))
  const end=path.pop()
  must(end.X===path[0].X&&end.Y===path[0].Y&&path.length>=3,'Weld and offset need closed outlines.')
  const area=C.Area(path)
  must(area,'Outline is too small or crosses itself.')
  return {path,area,box:bounds([{paths:[line]}])}
 }).sort((a,b)=>Math.abs(b.area)-Math.abs(a.area))
 for(let i=0;i<rows.length;i++){
  const row=rows[i],b=row.box
  row.depth=0
  for(let j=i-1;j>=0;j--){
   const parent=rows[j],a=parent.box
   if(a.x>b.x||a.y>b.y||a.r<b.r||a.b<b.b||Math.abs(parent.area)<=Math.abs(row.area))continue
   if(row.path.every(p=>C.PointInPolygon(p,parent.path)!==0)){row.depth=parent.depth+1;break}
  }
  if((row.area>0)!==(row.depth%2===0))row.path.reverse()
 }
 return rows.map(r=>r.path)
}
function combine(offset){
 const L=ClipperLib,c=new L.Clipper(),fill=L.PolyFillType.pftNonZero
 let out=[]
 must(c.AddPaths(picked().flatMap(rings),L.PolyType.ptSubject,true),'No closed outlines.')
 must(c.Execute(L.ClipType.ctUnion,out,fill,fill),'Could not join these outlines.')
 if(offset){
  const delta=Math.round(value('offset')/unitFactor()*clipScale)
  must(Math.abs(delta)>=25&&Math.abs(delta)<=12*clipScale,'Offset must be between one cutter step and one mat width.')
  const co=new L.ClipperOffset(2,6)
  co.AddPaths(out,L.JoinType.jtRound,L.EndType.etClosedPolygon)
  out=[];co.Execute(out,delta)
  if($('outside').checked)out=out.filter(p=>L.Clipper.Orientation(p))
 }
 must(out.length,'No outline remains. Try a smaller inset.')
 const paths=out.sort((a,b)=>Math.abs(L.Clipper.Area(a))-Math.abs(L.Clipper.Area(b))).map(p=>[...p,p[0]].map(q=>[q.X/clipScale,q.Y/clipScale]))
 const o={name:offset?'Offset outline':'Welded artwork',angle:0,paths}
 if(offset)add(o);else replacePicked([o])
}
$('weld').onclick=()=>edit(()=>combine(false))
$('outline').onclick=()=>edit(()=>combine(true))

let tracing=null
function cancelTrace(){
 tracing=null;$('traceTool').hidden=true;$('bitmap').width=1;buttons()
}
function previewTrace(){
 if(!tracing)return
 const {pixels,mask,ctx}=tracing,threshold=+$('threshold').value,light=$('invert').checked
 for(let i=0;i<pixels.length;i+=4){
  const y=(pixels[i]*299+pixels[i+1]*587+pixels[i+2]*114)/1000
  mask.data[i+3]=pixels[i+3]>=128&&(light?y>=threshold:y<threshold)?255:0
 }
 ctx.putImageData(mask,0,0)
}
async function loadTrace(file,request){
 cancelTrace()
 must(file.size<=10485760,'Image exceeds 10 MiB.')
 const image=await createImageBitmap(file)
 try{
  if(request!==version||working||locked||!token)return
  must(image.width*image.height<=24000000,'Resize the image to 24 megapixels or fewer.')
  const k=Math.min(1,1200/Math.max(image.width,image.height))
  const canvas=$('bitmap'),w=canvas.width=Math.max(1,Math.round(image.width*k))+4,h=canvas.height=Math.max(1,Math.round(image.height*k))+4
  const ctx=canvas.getContext('2d')
  ctx.drawImage(image,2,2,w-4,h-4)
  tracing={name:file.name,w,h,ctx,pixels:ctx.getImageData(0,0,w,h).data,mask:ctx.createImageData(w,h)}
  $('traceSize').textContent=(w-4)+' × '+(h-4)+' px'
  $('traceTool').hidden=false;previewTrace();buttons();note('Adjust contrast. Black areas become outlines.')
 }finally{image.close()}
}
$('threshold').oninput=$('invert').onchange=previewTrace
$('cancelTrace').onclick=()=>{cancelTrace();note('')}
$('placeTrace').onclick=()=>{
 const before=objects.length
 edit(()=>{
  const {mask,w,h,name}=tracing,width=value('traceWidth')/unitFactor()
  must(width>0&&width<=12,'Choose a positive width within the mat.')
  const area=p=>Math.abs(p.reduce((s,[x,y],i)=>i?s+p[i-1][0]*y-p[i-1][1]*x:s,0))
  const paths=traceMask(mask.data,w,h,0,0,1).filter(p=>area(p)>=6).sort((a,b)=>area(a)-area(b))
  must(paths.length,'No traceable shapes. Adjust threshold or invert.')
  const o={name,angle:0,paths},b=bounds([o]),s=width/b.w
  mapPoints(o,(x,y)=>[(x-b.x)*s,(y-b.y)*s]);placement(o)
 })
 if(objects.length>before)cancelTrace()
}
