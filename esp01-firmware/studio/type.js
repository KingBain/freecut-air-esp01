'use strict'
// All discovery is initiated by a click. Font data stays in this browser.
const typedFont='Enter a family name…',nativeTypes=new Map()
const candidates=`Arial|Arial Black|Arial Narrow|Arial Rounded MT Bold|Aptos|Bahnschrift|Baskerville|Bernard MT Condensed|Bodoni MT|Book Antiqua|Bookman Old Style|Bradley Hand ITC|Britannic Bold|Broadway|Brush Script MT|Calibri|Cambria|Candara|Castellar|Century|Century Gothic|Chiller|Cooper Black|Comic Sans MS|Consolas|Constantia|Copperplate|Corbel|Courier New|Curlz MT|DejaVu Sans|DejaVu Serif|Didot|Edwardian Script ITC|Elephant|Engravers MT|Eras Bold ITC|Felix Titling|Footlight MT Light|Forte|Franklin Gothic Medium|Freestyle Script|French Script MT|Gabriola|Garamond|Georgia|Gill Sans|Gill Sans MT|Goudy Old Style|Haettenschweiler|Harlow Solid Italic|Harrington|Helvetica|Helvetica Neue|Impact|Ink Free|Jokerman|Juice ITC|Kristen ITC|Kunstler Script|Liberation Sans|Liberation Serif|Liberation Mono|Lucida Bright|Lucida Calligraphy|Lucida Console|Lucida Handwriting|Magneto|Maiandra GD|Matura MT Script Capitals|Microsoft Sans Serif|Mistral|Monotype Corsiva|MS Gothic|Noto Sans|Noto Serif|Old English Text MT|Onyx|Palace Script MT|Palatino Linotype|Papyrus|Perpetua|Playbill|Pristina|Rage Italic|Ravie|Rockwell|Script MT Bold|Segoe Print|Segoe Script|Segoe UI|Showcard Gothic|Snap ITC|Stencil|Tahoma|Tempus Sans ITC|Times New Roman|Trebuchet MS|Tw Cen MT|Vivaldi|Verdana|Viner Hand ITC|Vladimir Script|Wide Latin|Roboto|Bebas Neue|Montserrat|Lato|Lobster|Oswald|Pacifico|Poppins|Anton|Caveat|Permanent Marker`.split('|')
function knownType(id){return Array.from($('font').options).some(o=>o.value===id)}
function registerType(name,face){
 const id='Device · '+name
 if(!knownType(id))$('font').add(new Option(id,id))
 if(face)nativeTypes.set(id,face)
 return id
}
function isDevice(id){return id===typedFont||id.startsWith('Device · ')}
function currentFamily(){
 let id=$('font').value
 return id===typedFont?$('familyName').value.trim():id.slice('Device · '.length)
}
function familyCSS(name){return '"'+name.replace(/["\\]/g,'\\$&')+'"'}
const probe=document.createElement('canvas').getContext('2d')
function canRender(name){
 if(!name||/[\n\r]/.test(name))return false
 const sample='WiQqMWaz! 1580@é'
 // If the requested face is absent the two fallback stacks differ.
 return ['monospace','serif','sans-serif'].every((fallback,i)=>{
  probe.font='48px '+familyCSS(name)+','+fallback
  const width=probe.measureText(sample).width
  probe.font='48px '+familyCSS(name)+',monospace'
  return width===probe.measureText(sample).width
 })
}
function previewType(){
 const id=$('font').value,t=$('typePreview'),note=$('fontNote')
 $('familyRow').hidden=id!==typedFont
 note.dataset.error='no'
 t.hidden=true
 if(!isDevice(id)){
  note.textContent=id?'Font outlines · choose Find device fonts to check this computer.':'Import the font again to edit this text.'
  return
 }
 const name=currentFamily(),face=nativeTypes.has(id)
 if(!face&&!canRender(name)){
  note.textContent=name?'Family unavailable here. Check the name or import the font.':'Type the installed family name exactly.'
  note.dataset.error='yes';return
 }
 t.hidden=false;t.style.fontFamily=familyCSS(name);t.textContent=$('letters').value.slice(0,160)||'Freecut Studio 123'
 note.textContent=face?'Local font file · uses original outlines when supported.':'Browser trace · approximate outlines. Inspect small details on the mat. Import TTF / OTF for exact paths.'
}
$('font').add(new Option(typedFont,typedFont))
$('font').onchange=previewType
$('letters').oninput=$('familyName').oninput=previewType
$('fontByName').onclick=()=>{$('font').value=typedFont;previewType();$('familyName').focus()}
$('systemFonts').onclick=async()=>{
 const b=$('systemFonts')
 b.disabled=true
 try{
  let names=[],reason=''
  if(window.isSecureContext&&typeof window.queryLocalFonts==='function'){
   try{
    const faces=await window.queryLocalFonts()
    names=faces.sort((a,b)=>a.fullName.localeCompare(b.fullName)).map(f=>registerType(f.fullName,f))
   }catch{reason='Direct font access unavailable. '}
  }
  if(!names.length)names=candidates.filter(n=>canRender(n)).map(n=>registerType(n))
  if(names.length)$('font').value=names[0]
  previewType()
  $('fontNote').textContent=reason+names.length+' device fonts found. '+(names.length?$('fontNote').textContent:'Try a family by name or import a font.')
 }finally{b.disabled=false}
}
// Marching squares on the alpha channel. Keep holes as separate closed contours.
// Keys identify shared edge crossings, so even diagonal pixel contacts are unambiguous.
function traceMask(rgba,w,h,offsetX,offsetY,scale){
 const points=new Map(),links=new Map()
 const alpha=i=>rgba[4*i+3]
 function link(a,b){
  if(!links.has(a))links.set(a,[])
  links.get(a).push(b)
 }
 for(let y=0;y<h-1;y++)for(let x=0;x<w-1;x++){
  const i=y*w+x,a=alpha(i),b=alpha(i+1),c=alpha(i+w+1),d=alpha(i+w)
  const code=(a>=128?1:0)|(b>=128?2:0)|(c>=128?4:0)|(d>=128?8:0)
  if(!code||code===15)continue
  const cross=[]
  function edge(n,u,v,X,Y,dx,dy){
   if((u>=128)===(v>=128))return
   const t=(127.5-u)/(v-u)
   points.set(n,[X+.5+dx*t,Y+.5+dy*t]);cross.push(n)
  }
  edge(2*i,a,b,x,y,1,0)
  edge(2*i+3,b,c,x+1,y,0,1)
  edge(2*(i+w),d,c,x,y+1,1,0)
  edge(2*i+1,a,d,x,y,0,1)
  if(code===5)cross.push(cross.shift())
  for(let j=0;j<cross.length;j+=2){link(cross[j],cross[j+1]);link(cross[j+1],cross[j])}
  must(points.size<150000,'Too much detail. Try a shorter line.')
 }
 const paths=[]
 for(const start of links.keys()){
  let key=start,prev=-1,line=[]
  do{
   const pair=links.get(key)
   must(pair?.length===2,'Open outline in font trace. Use an imported font.')
   line.push(points.get(key));links.delete(key)
   const next=pair[0]===prev?pair[1]:pair[0]
   prev=key;key=next
  }while(key!==start)
  line.push(line[0])
  const path=simplifyContour(line)
  if(path.length>=4)paths.push(path.map(([x,y])=>[(x-offsetX)*scale,(y-offsetY)*scale]))
 }
 return paths
}
function simplifyContour(line){
 // Iterative Ramer–Douglas–Peucker with a subpixel tolerance.
 const keep=new Set([0,line.length-1]),stack=[[0,line.length-1]]
 while(stack.length){
  const [a,b]=stack.pop(),[x,y]=line[a],dx=line[b][0]-x,dy=line[b][1]-y,len=dx*dx+dy*dy
  let best=.72**2,at=-1
  for(let i=a+1;i<b;i++){
   const u=line[i][0]-x,v=line[i][1]-y,t=len?Math.max(0,Math.min(1,(u*dx+v*dy)/len)):0
   const dist=(u-dx*t)**2+(v-dy*t)**2
   if(dist>best){at=i;best=dist}
  }
  if(at>0){keep.add(at);stack.push([a,at],[at,b])}
 }
 return line.filter((_,i)=>keep.has(i))
}
function traceLetters(text,size,tracking){
 const canvas=document.createElement('canvas'),context=canvas.getContext('2d',{willReadFrequently:true})
 const paths=[],px=320,scale=size/72/px
 let budget=0
 for(const [row,line] of text.letters.split('\n').entries()){
  if(!line.trim())continue
  function configure(){
   context.font=px+'px '+familyCSS(text.family)
   if(tracking)must('letterSpacing' in context,'This browser needs an imported font for tracking.')
   if('letterSpacing' in context)context.letterSpacing=tracking*px/size+'px'
   context.textAlign='left';context.textBaseline='alphabetic'
  }
  configure()
  const m=context.measureText(line),ox=Math.ceil(m.actualBoundingBoxLeft)+5,oy=Math.ceil(m.actualBoundingBoxAscent)+5
  const w=ox+Math.ceil(m.actualBoundingBoxRight)+5,h=oy+Math.ceil(m.actualBoundingBoxDescent)+5
  budget+=w*h
  must(w>0&&h>0&&w<=15000&&h<=2000&&budget<18000000,'Trace too large. Split the lettering or import a font.')
  canvas.width=w;canvas.height=h;configure()
  context.fillText(line,ox,oy)
  const shiftX=({Left:0,Center:.5,Right:1})[text.align]*m.width
  const outlines=traceMask(context.getImageData(0,0,w,h).data,w,h,ox+shiftX,oy-row*px*1.2,scale)
  must(outlines.length,'Empty trace. Try a different font.')
  paths.push(...outlines)
 }
 canvas.width=canvas.height=1
 return paths
}
