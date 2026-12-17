"""Single-file page reader for a finished PDF proof."""
import base64
import json
import fitz

def export(doc, out):
    pages = []
    for page in doc:
        bitmap = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5))
        pages.append([base64.b64encode(bitmap.tobytes("png")).decode(), page.get_text()])
    data = json.dumps([doc.metadata['title'], doc.get_toc(), pages], ensure_ascii=False)
    (out / 'selection.html').write_text(HTML.replace('__DATA__', data.replace('<', r'\u003c')), encoding='utf8')

HTML = """<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>荒木書店</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#e6e3dd;color:#261e19}
main{height:calc(100dvh - 58px);display:flex;align-items:center;justify-content:center;touch-action:pan-y pinch-zoom}
img{width:min(99vw,calc((100dvh - 60px)*.7047));box-shadow:0 2px 12px #25170820}
main.pair img{width:min(49.8vw,calc((100dvh - 60px)*.7047))}
nav{height:56px;display:flex;gap:10px;align-items:center;justify-content:center;background:#faf9f6}
button{font:15px serif;min-height:44px;min-width:44px;background:none;border:none;color:#36312c;cursor:pointer}
button:hover,button:focus-visible{background:#ece7df}button:disabled{opacity:.25}
output{font:14px Georgia;min-width:74px;text-align:center}
dialog{max-height:80dvh;width:min(94vw,460px);border:none;background:#fffdf9}
dialog button{display:block;width:100%;text-align:left}dialog button.sub{padding-left:24px}
dialog button:not(.sub){color:#982317;font-weight:bold}
</style>
<main></main><nav><button id="menu">目次</button><button id="prev" aria-label="前へ">←</button>
<output aria-live="polite"></output><button id="next" aria-label="次へ">→</button>
<button id="mode"></button></nav><dialog><button id="close">閉じる</button></dialog>
<script>
const [title,toc,pages]=__DATA__, $=s=>document.querySelector(s), paper=$('main'), dlg=$('dialog')
document.title=title
let current=1, first=1, wide=false, auto=true, start
function show(n){
 current=Math.min(pages.length,Math.max(1,n))
 wide=auto&&matchMedia('(min-aspect-ratio: 6/5)').matches
 first=wide&&current>1?current-current%2:current
 const pair=wide&&first>1&&first<pages.length
 paper.classList.toggle('pair',pair)
 paper.replaceChildren()
 for(let i=first;i<=first+Number(pair);i++){
  let img=new Image()
  img.alt=pages[i-1][1];img.src='data:image/png;base64,'+pages[i-1][0]
  img.draggable=false;paper.append(img)
 }
 $('output').textContent=first+(pair?'–'+(first+1):'')+' / '+pages.length
 $('#prev').disabled=first===1;$('#next').disabled=first+Number(pair)>=pages.length
 $('#mode').textContent=auto?'単頁へ':'自動へ'
}
function turn(dir){
 if($(dir>0?'#next':'#prev').disabled)return
 show(first+dir*(wide&&first>(dir>0?1:2)?2:1))
}
for(const [level,name,n] of toc){
 const b=document.createElement('button')
 b.textContent=n+'　'+name;b.className=level===2?'sub':''
 b.onclick=()=>{dlg.close();show(n)};dlg.append(b)
}
$('#menu').onclick=()=>dlg.showModal();$('#close').onclick=()=>dlg.close()
$('#next').onclick=()=>turn(1);$('#prev').onclick=()=>turn(-1)
$('#mode').onclick=()=>{auto=!auto;show(current)}
onresize=()=>show(current)
onkeydown=e=>{if(!dlg.open&&['ArrowRight','ArrowLeft'].includes(e.key))turn(e.key==='ArrowRight'?1:-1)}
paper.onpointerdown=e=>{start=e.isPrimary?[e.clientX,e.clientY]:null}
paper.onpointercancel=()=>start=null
paper.onpointerup=e=>{
 if(!start||window.visualViewport?.scale>1)return
 const dx=e.clientX-start[0],dy=e.clientY-start[1];start=null
 if(Math.abs(dy)>Math.max(15,Math.abs(dx)))return
 if(Math.abs(dx)>38)turn(dx<0?1:-1)
 else if(Math.abs(dx)<8)turn(e.clientX<innerWidth/2?-1:1)
}
show(1)
</script></html>"""
