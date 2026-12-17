'use strict';
const $=s=>document.querySelector(s);
const root=new URL('./',location.href);
let current,manifest,shard=0,rows=[],search=null,loading=false,storedScroll=0;
const norm=s=>s.normalize('NFKC').toLowerCase();
async function digest(bytes){const sum=await crypto.subtle.digest('SHA-256',bytes);return Array.from(new Uint8Array(sum),b=>b.toString(16).padStart(2,'0')).join('')}
async function read(path,hash){
  const url=new URL(path,root);
  if(url.origin!==root.origin||!url.pathname.startsWith(root.pathname))throw Error('不正な参照');
  const r=await fetch(url,{cache:path==='current.json'?'no-store':'default'});
  if(!r.ok)throw Error('書棚を取得できません');
  const bytes=await r.arrayBuffer();
  if(hash&&await digest(bytes)!==hash)throw Error('書棚の照合に失敗しました');
  return JSON.parse(new TextDecoder().decode(bytes));
}
function resetCards(){rows=[];$('#cards').replaceChildren()}
function append(items){
  const fragment=document.createDocumentFragment();
  for(const r of items){
    const a=document.createElement('a');a.href='?book='+encodeURIComponent(r.id);
    const img=new Image();img.loading='lazy';img.decoding='async';img.alt='';img.src=new URL(r.thumb,root);
    const title=document.createElement('span');title.textContent=r.title;
    const detail=document.createElement('small');detail.textContent=r.subtitle||r.category||'';
    a.append(img,title,detail);
    a.onclick=e=>{if(e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();open(r,true).catch(fail)};
    fragment.append(a);rows.push(r);
  }
  $('#cards').append(fragment);
}
function fail(e){$('#status').textContent=e.message||'読み込みに失敗しました'}
async function more(){
  if(loading)return;loading=true;$('#more').disabled=true;
  try{
    if(search){const take=search.splice(0,100);append(await Promise.all(take.map(r=>detail(r.id))))}
    else if(shard<manifest.shards.length){const x=manifest.shards[shard++];const a=await read(x.path,x.sha256);if(a.length!==x.count||a.length>100)throw Error('書棚件数の不一致');append(a)}
    $('#more').hidden=search?search.length===0:shard>=manifest.shards.length;
    $('#status').textContent=search?rows.length+'冊を表示':manifest.total?manifest.total+'冊':'現在公開中の書籍はありません。';
  }finally{loading=false;$('#more').disabled=false}
}
async function detail(id){
  if(!manifest.total)throw Error('書籍が見つかりません');
  if(!/^[a-z0-9][a-z0-9-]{0,63}$/.test(id))throw Error('書籍が見つかりません');
  const h=(await digest(new TextEncoder().encode(id))).slice(0,2);
  const d=await read('releases/'+current.release+'/detail/'+h+'.json');
  if(!Object.hasOwn(d,id))throw Error('書籍が見つかりません');return d[id]
}
async function open(row,push){
  if(push){storedScroll=window.scrollY;history.pushState({book:row.id},'', '?book='+encodeURIComponent(row.id))}
  const anchor=location.hash;$('#reading').hidden=false;$('#shelf').hidden=true;
  const url=new URL(row.html,root);if(url.origin!==root.origin||!url.pathname.startsWith(root.pathname))throw Error('不正な参照');
  let media=$('#formats');
  if(!media){
    media=document.createElement('div');media.id='formats';
    $('#reading').prepend(media);media.append($('#back'))
  }
  media.querySelectorAll('a').forEach(x=>x.remove());
  for(const k of ['pdf','epub']){
    if(!row[k])continue;
    const f=new URL(row[k],root);
    if(f.origin!==root.origin||!f.pathname.startsWith(root.pathname))continue;
    const link=document.createElement('a');link.textContent=k.toUpperCase();
    link.download=row.id+'.'+k;link.href=f;
    fetch(f,{method:'HEAD'}).then(r=>{if(r.ok&&$('#book').src===url.href)media.append(link)}).catch(()=>{})
  }
  url.hash=anchor;$('#book').src=url;$('#book').title=row.title
}
function showShelf(){ $('#reading').hidden=true;$('#shelf').hidden=false;$('#book').removeAttribute('src');requestAnimationFrame(()=>scrollTo(0,storedScroll)) }
async function route(){const id=new URLSearchParams(location.search).get('book');if(id){try{await open(await detail(id),false)}catch(e){showShelf();fail(e)}}else showShelf()}
// The iframe may add an entry to the joint session history. A shelf button must
// close the reader directly, never navigate the iframe's history by accident.
$('#back').onclick=()=>{history.replaceState(null,'',location.pathname);showShelf()};
window.addEventListener('popstate',()=>route().catch(fail));
window.addEventListener('message',e=>{if($('#reading').hidden||e.origin!==location.origin||e.source!==$('#book').contentWindow)return;if(e.data?.type==='araki-position'&&/^it-[a-z0-9-]+$/.test(e.data.anchor)){history.replaceState(history.state,'',location.pathname+location.search+'#'+e.data.anchor)}});
$('#more').onclick=()=>more().catch(fail);
$('#search').onsubmit=async e=>{
  e.preventDefault();if(loading)return;const q=norm($('#query').value.trim());if(!q)return;
  loading=true;try{let results=[];for(let i=0;i<Math.ceil(manifest.total/1000);i++){const p=String(i).padStart(5,'0');const a=await read('releases/'+current.release+'/search/'+p+'.json');results.push(...a.filter(r=>norm([r.id,r.title,r.subtitle,r.category].filter(Boolean).join(' ')).includes(q)))}resetCards();search=results}
  catch(e){fail(e);return}finally{loading=false}
  await more().catch(fail)
};
$('#reset').onclick=()=>{if(loading)return;$('#query').value='';search=null;shard=0;resetCards();more().catch(fail)};
(async()=>{try{current=await read('current.json');manifest=await read(current.manifest,current.sha256);if(manifest.schema!==1||manifest.shards.some(s=>s.count>100)||manifest.shards.reduce((n,s)=>n+s.count,0)!==manifest.total)throw Error('書棚データが不正です');await more();await route()}catch(e){fail(e)}})();

// The private drop-folder server swaps current.json only after all checks pass.
if(location.hostname==='127.0.0.1'){
  setInterval(async()=>{
    if(document.hidden||loading||!current||!$('#reading').hidden||$('#query').value)return;
    try{
      const latest=await read('current.json');
      if(latest.release!==current.release && $('#reading').hidden)location.reload()
    }catch{/* Keep the last good view while the server restarts. */}
  },4000);
}
