'use strict';
// DOM-only reader: original XHTML is complete without JavaScript.
(function(){
  const body=document.body;const book=document.createElement('main');book.id='reading-body';
  while(body.firstChild){const n=body.firstChild;if(n.nodeName==='SCRIPT'){n.remove();continue}book.append(n)}
  body.append(book);
  const bar=document.createElement('nav');bar.id='reader-controls';bar.setAttribute('aria-label','読書操作');
  const mk=(name,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=name;b.onclick=fn;bar.append(b);return b};
  let paged=true,index=0;
  const stored=()=>{try{return localStorage.getItem('araki-reading:'+location.pathname)}catch{return null}};
  const remember=a=>{try{localStorage.setItem('araki-reading:'+location.pathname,a)}catch{}};
  function pageSize(){return book.clientWidth}
  function pages(){return Math.max(1,Math.ceil((book.scrollWidth-book.clientWidth)/pageSize())+1)}
  function pos(){
    const left=book.getBoundingClientRect().left;
    const els=[...book.querySelectorAll('article[id]')];
    return els.filter(el=>[...el.getClientRects()].some(r=>r.right>left+2&&r.left<left+book.clientWidth)).find(Boolean)?.id
  }
  function update(){
    if(!paged)return;
    index=Math.round(book.scrollLeft/pageSize());prev.disabled=index===0;next.disabled=index>=pages()-1;counter.textContent=(index+1)+' / '+pages();
    const anchor=pos();if(anchor){remember(anchor);if(parent!==window)parent.postMessage({type:'araki-position',anchor},location.origin)}
  }
  function go(n){if(!paged)return;book.scrollTo({left:Math.max(0,Math.min(pages()-1,index+n))*pageSize(),behavior:'instant'});update()}
  function jump(anchor){if(!anchor)return;const el=document.getElementById(anchor);if(el){if(paged){const x=el.getBoundingClientRect().left-book.getBoundingClientRect().left+book.scrollLeft;book.scrollLeft=Math.floor(Math.max(0,x)/pageSize())*pageSize();update()}else el.scrollIntoView()}}
  function mode(v){
    const anchor=pos();paged=v;body.classList.toggle('page-mode',v);toggle.textContent=v?'連続読み':'ページ送り';prev.hidden=next.hidden=counter.hidden=!v;
    requestAnimationFrame(()=>{jump(anchor);update()})
  }
  const prev=mk('前へ',()=>go(-1));const counter=document.createElement('span');counter.setAttribute('aria-live','polite');bar.append(counter);
  const next=mk('次へ',()=>go(1));
  const dialog=document.createElement('dialog');dialog.id='toc-dialog';dialog.setAttribute('aria-label','目次');
  const close=document.createElement('button');close.type='button';close.textContent='閉じる';close.onclick=()=>dialog.close();
  const toc=book.querySelector('#toc')?.cloneNode(true);if(toc){toc.removeAttribute('id');dialog.append(close,toc)}
  dialog.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(a){e.preventDefault();dialog.close();jump(a.getAttribute('href').slice(1))}});body.append(dialog);
  mk('目次',()=>dialog.showModal());
  const toggle=mk('連続読み',()=>mode(!paged));body.append(bar);
  const style=document.createElement('style');style.textContent=`
    body.page-mode{padding:0;margin:0;max-width:none;overflow:hidden}
    #reader-controls{position:sticky;bottom:0;background:#FBF9F3;border-top:1px solid #b7aa94;display:flex;align-items:center;justify-content:center;gap:6px;padding:6px;z-index:5;font:14px/1.3 system-ui}
    #reader-controls button{min-width:44px;min-height:44px;background:white;border:1px solid #b9ab94;border-radius:5px;font:inherit;color:#24211e}
    #reader-controls span{min-width:48px;text-align:center}
    .page-mode #reading-body{width:100vw;height:calc(100dvh - 58px);padding:14px clamp(16px,5vw,40px);column-width:calc(100vw - 2 * clamp(16px,5vw,40px));column-gap:calc(2 * clamp(16px,5vw,40px));column-fill:auto;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;touch-action:pan-x}
    .page-mode #reading-body::-webkit-scrollbar{display:none}
    .page-mode article.compare{display:block}
    .page-mode .cover{break-after:column;text-align:center}.page-mode .cover img{max-height:calc(100dvh - 94px);width:auto}.page-mode .cover h1,.page-mode .cover p{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.page-mode #reading-body #toc{display:none}#toc-dialog{width:min(92vw,38em);max-height:80dvh;padding:20px;border:1px solid #b7aa94;border-radius:8px;background:#fbf9f3;color:#24211e;overflow:auto}#toc-dialog button{min-height:44px;padding:8px 16px}#toc-dialog a{display:inline-block;min-height:32px}.page-mode .turn-break{break-before:column}
    .page-mode h2,.page-mode h3{break-after:avoid}.page-mode p{orphans:2;widows:2}
    @media(max-height:360px){.page-mode .cover img{max-height:110px}}
  `;document.head.append(style);
  let start=null;
  book.addEventListener('pointerdown',e=>{if(e.target.closest('a,button,input')||getSelection().toString())return;start={x:e.clientX,y:e.clientY,left:book.scrollLeft}});
  book.addEventListener('pointerup',e=>{
    if(!start||!paged)return;const dx=e.clientX-start.x,dy=e.clientY-start.y;start=null;
    if(getSelection().toString()||Math.abs(dy)>Math.abs(dx))return;
    if(Math.abs(dx)>45)go(dx<0?1:-1);
    else if(e.clientX<innerWidth*.19)go(-1);else if(e.clientX>innerWidth*.81)go(1)
  });
  book.addEventListener('pointercancel',()=>start=null);
  book.addEventListener('scroll',update,{passive:true});
  document.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){e.preventDefault();go(1)}else if(e.key==='ArrowLeft'){e.preventDefault();go(-1)}});
  book.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(a){e.preventDefault();jump(a.getAttribute('href').slice(1))}});
  window.addEventListener('resize',()=>{const anchor=stored();if(innerWidth<280||innerHeight<240)mode(false);else if(paged){jump(anchor);update()}});
  body.classList.add('page-mode');requestAnimationFrame(()=>{const anchor=location.hash.slice(1)||stored();if(anchor)jump(anchor);update();if(book.scrollHeight>book.clientHeight+8)mode(false)})
})();
