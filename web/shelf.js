'use strict';
const $=s=>document.querySelector(s);
const root=new URL('./',location.href);
const browserScript=new URL('browser-edition.js?v=2',document.currentScript.src);
let browserModule;
function browserExports(){
  if(window.ArakiEdition)return Promise.resolve(window.ArakiEdition);
  if(!browserModule)browserModule=new Promise((resolve,reject)=>{
    const script=document.createElement('script');
    script.src=browserScript;script.onload=()=>resolve(window.ArakiEdition);
    script.onerror=()=>{script.remove();reject(new Error('書き出し機能を読み込めません'))};
    document.head.append(script);
  }).catch(e=>{browserModule=null;throw e});
  return browserModule;
}
const NEW_BOOKS=4;
const PAGE_SIZE=24;
const themes=[
  ['仕事・組織', /仕事|職場|会社|組織|会議|上司|パワハラ|働|社員|請求書/],
  ['AI・技術', /\b(?:ai|dx|bpr)\b|技術|開発/i],
  ['交渉・会話', /交渉|会話|断り|押し売り|正論|言葉|謝罪|発言|ロジハラ/],
  ['人間関係', /人間関係|家族|不倫|好き|人の気持ち|謝罪|パワハラ|年を取/],
  ['思考・社会', /思考|社会|政治|独裁|世界|パラドックス|エフェクト|南の金|常識|過去/]
];
let current,manifest,mode='home',shown=0,matches=[],loading=false,storedScroll=0;
const shelfShards=new Map(),detailShards=new Map();
let searchIndex;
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
function resetCards(){shown=0;$('#cards').replaceChildren()}
function append(items){
  const fragment=document.createDocumentFragment();
  for(const r of items){
    const a=document.createElement('a');a.href='?book='+encodeURIComponent(r.id);
    const img=r.thumb?new Image():document.createElement('div');
    if(r.thumb){img.loading='lazy';img.decoding='async';img.alt='';img.src=new URL(r.thumb,root)}
    else {img.className='type-cover';img.textContent=r.title;img.setAttribute('aria-hidden','true')}
    const title=document.createElement('span');title.textContent=r.title;
    const detail=document.createElement('small');detail.textContent=r.subtitle||r.category||'';
    a.append(img,title,detail);
    a.onclick=e=>{if(e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();open(r,true).catch(fail)};
    fragment.append(a);
  }
  $('#cards').append(fragment);
  shown+=items.length;
}
function fail(e){$('#status').textContent=e.message||'読み込みに失敗しました'}
async function shelfSlice(start,limit){
  const items=[];
  let offset=0;
  for(const x of manifest.shards){
    const end=offset+x.count;
    if(end>start&&offset<start+limit){
      if(!shelfShards.has(x.path)){
        const rows=await read(x.path,x.sha256);
        if(rows.length!==x.count)throw Error('書棚件数の不一致');
        shelfShards.set(x.path,rows);
      }
      items.push(...shelfShards.get(x.path).slice(Math.max(0,start-offset),start+limit-offset));
    }
    offset=end;
    if(offset>=start+limit)break;
  }
  return items;
}
async function getSearchIndex(){
  if(!searchIndex){
    const rows=[];
    for(let i=0;i<Math.ceil(manifest.total/1000);i++){
      const part=String(i).padStart(5,'0');
      rows.push(...await read('releases/'+current.release+'/search/'+part+'.json'));
    }
    searchIndex=rows;
  }
  return searchIndex;
}
async function detail(id){
  if(!manifest.total||!/^[a-z0-9][a-z0-9-]{0,63}$/.test(id))throw Error('書籍が見つかりません');
  const h=(await digest(new TextEncoder().encode(id))).slice(0,2);
  if(!detailShards.has(h)){
    const bucket=read('releases/'+current.release+'/detail/'+h+'.json');
    detailShards.set(h,bucket);
    bucket.catch(()=>detailShards.delete(h));
  }
  const rows=await detailShards.get(h);
  if(!Object.hasOwn(rows,id))throw Error('書籍が見つかりません');
  return rows[id];
}
const searchable=row=>norm([row.title,row.subtitle,row.category,row.id].filter(Boolean).join(' '));
const controls=()=>document.querySelectorAll('#search button,#themes button,#all,#more');
async function duringLoad(action){
  if(loading||!manifest)return;
  loading=true;
  controls().forEach(button=>{button.disabled=true});
  try{await action()}catch(e){fail(e)}
  finally{
    loading=false;
    controls().forEach(button=>{button.disabled=false});
  }
}
function updateShelf(){
  const total=mode==='results'?matches.length:manifest.total;
  $('#more').hidden=mode==='home'||shown>=total;
  $('#status').textContent=!manifest.total?'現在公開中の書籍はありません。':
    mode==='home'?'':mode==='results'&&total===0?'該当する本はありません。':shown+' / '+total+'冊';
}
async function showBooks(nextMode,title,filter){
  const results=filter?(await getSearchIndex()).filter(filter):[];
  const limit=nextMode==='home'?NEW_BOOKS:PAGE_SIZE;
  const items=filter?await Promise.all(results.slice(0,limit).map(r=>detail(r.id))):await shelfSlice(0,limit);
  mode=nextMode;
  matches=results;
  $('#shelf-title').textContent=title;
  $('#reset').hidden=mode==='home';
  resetCards();
  append(items);
  updateShelf();
}
async function more(){
  const items=mode==='results'?
    await Promise.all(matches.slice(shown,shown+PAGE_SIZE).map(r=>detail(r.id))):
    await shelfSlice(shown,PAGE_SIZE);
  append(items);
  updateShelf();
}
let openSequence=0;
async function open(row,push){
  const sequence=++openSequence;
  if(push){storedScroll=window.scrollY;history.pushState({book:row.id},'', '?book='+encodeURIComponent(row.id))}
  stopReaderAudio();
  const anchor=location.hash;$('#reading').hidden=false;$('#shelf').hidden=true;
  const book=$('#book');book.removeAttribute('srcdoc');book.removeAttribute('src');
  let media=$('#formats');
  if(!media){
    media=document.createElement('div');media.id='formats';
    $('#reading').prepend(media);media.append($('#back'),speechButton,speechSpeed)
  }
  media.querySelectorAll('a,[data-export]').forEach(x=>x.remove());
  if(row.browser){
    try{
      const ArakiEdition=await browserExports();
      const body=await ArakiEdition.unpack(await read(row.browser,row.browser_sha256),row);
      const html=await ArakiEdition.reader(root,row,body);
      if(sequence!==openSequence)return;
      book.title=row.title;
      // srcdoc's URL has no hash. Restore the shared chapter before the reader initializes.
      const anchored=/^#it-[a-z0-9-]+$/.test(anchor)?html.replace("let saved=location.hash.slice(1)",()=> "let saved="+JSON.stringify(anchor.slice(1))):html;
      book.srcdoc=anchored;
      for(const [label,action] of [
        ['HTML',()=>ArakiEdition.save(new Blob([html],{type:'text/html;charset=utf-8'}),row.id+'.html')],
        ['EPUB',()=>ArakiEdition.save(ArakiEdition.epub(row,body),row.id+'.epub')],
        ['PDF保存',()=>ArakiEdition.print(row,body)]
      ]){
        const button=document.createElement('button');
        button.type='button';button.dataset.export=label;button.textContent=label;
        button.onclick=()=>{try{action()}catch(e){alert(e.message)}};
        media.append(button);
      }
    }catch(e){if(sequence===openSequence){showShelf();fail(e)}}
    return;
  }
  const url=new URL(row.html,root);if(url.origin!==root.origin||!url.pathname.startsWith(root.pathname))throw Error('不正な参照');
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
function showShelf(){ ++openSequence;stopReaderAudio();$('#book').removeAttribute('srcdoc');$('#reading').hidden=true;$('#shelf').hidden=false;$('#book').removeAttribute('src');requestAnimationFrame(()=>scrollTo(0,storedScroll)) }
async function route(){const id=new URLSearchParams(location.search).get('book');if(id){try{await open(await detail(id),false)}catch(e){showShelf();fail(e)}}else showShelf()}
// The iframe may add an entry to the joint session history. A shelf button must
// close the reader directly, never navigate the iframe's history by accident.
$('#back').onclick=()=>{history.replaceState(null,'',location.pathname);showShelf()};
window.addEventListener('popstate',()=>route().catch(fail));
window.addEventListener('message',e=>{if($('#reading').hidden||e.origin!==location.origin||e.source!==$('#book').contentWindow)return;if(e.data?.type==='araki-position'&&/^it-[a-z0-9-]+$/.test(e.data.anchor)){history.replaceState(history.state,'',location.pathname+location.search+'#'+e.data.anchor)}});
$('#more').onclick=()=>duringLoad(more);
$('#search').onsubmit=e=>{
  e.preventDefault();
  const words=norm($('#query').value.trim()).split(/\s+/).filter(Boolean);
  if(words.length)duringLoad(()=>showBooks('results','検索結果',row=>words.every(word=>searchable(row).includes(word))));
};
$('#reset').onclick=()=>duringLoad(async()=>{
  $('#query').value='';
  await showBooks('home','新刊');
});
$('#all').onclick=()=>duringLoad(async()=>{
  $('#query').value='';
  await showBooks('all','すべての本');
});
for(const [name,pattern] of themes){
  const button=document.createElement('button');
  button.type='button';
  button.textContent=name;
  button.disabled=true;
  button.onclick=()=>duringLoad(async()=>{
    $('#query').value='';
    await showBooks('results',name,row=>pattern.test(searchable(row)));
  });
  $('#themes').append(button);
}

(async()=>{
  try{
    current=await read('current.json');
    manifest=await read(current.manifest,current.sha256);
    if(manifest.schema!==1||manifest.shards.some(s=>s.count>100)||manifest.shards.reduce((n,s)=>n+s.count,0)!==manifest.total)
      throw Error('書棚データが不正です');
    await duringLoad(()=>showBooks('home','新刊'));
    await route();
  }catch(e){fail(e)}
})();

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

// The fixed-layout reader renders one or two SVG pages in the same-origin frame.
const speechButton=document.createElement('button');
speechButton.type='button';
speechButton.textContent='読み上げ';
speechButton.hidden=true;
const speechSpeed=document.createElement('select');
speechSpeed.setAttribute('aria-label','読み上げ速度');
speechSpeed.hidden=true;
for(const rate of [0.8,1,1.2,1.5,2]){
  speechSpeed.add(new Option(rate+'倍',rate,rate===1,rate===1));
}
let audio;
function stopReaderAudio(){
  audio?.dispose();
  audio=null;
  speechButton.hidden=speechSpeed.hidden=true;
}
function pageSentences(paper){
  const queue=[];
  for(const svg of paper.querySelectorAll('article svg')){
    const lines=[...svg.querySelectorAll('text')].filter(line=>
      line.textContent.trim()&&(line.hasAttribute('data-block')||line.getAttribute('fill')!=='#726860'));
    let group=[];
    function addSentences(){
      const text=group.map(line=>line.textContent).join('');
      for(const match of text.matchAll(/[^。！？!?]+[。！？!?]*|[。！？!?]+/g)){
        let offset=0;
        const sentenceLines=group.filter(line=>{
          const start=offset;
          offset+=line.textContent.length;
          return offset>match.index&&start<match.index+match[0].length;
        });
        const sentence=match[0].trim();
        if(sentence)queue.push({sentence,lines:sentenceLines});
      }
      group=[];
    }
    for(const line of lines){
      const block=line.getAttribute('data-block');
      if(!block||block!==group[0]?.getAttribute('data-block'))addSentences();
      group.push(line);
    }
    addSentences();
  }
  return queue;
}
function prepareSpeech(paper,next){
  const synth=window.speechSynthesis;
  let running=false,queue=[],position=0,spoken,marked=[],firstPage;
  function clearMark(){
    for(const {line,background} of marked){
      background.remove();
      line.classList.remove('araki-speaking');
    }
    marked=[];
  }
  function stop(label='読み上げ'){
    running=false;
    if(spoken){
      spoken=null;
      synth.cancel();
    }
    clearMark();
    speechButton.textContent=label;
  }
  function readPage(){
    firstPage=paper.firstElementChild;
    queue=pageSentences(paper);
    position=0;
  }
  function speak(){
    while(position===queue.length){
      if(next.disabled){
        stop();
        return;
      }
      const previous=firstPage;
      next.click();
      readPage();
      if(!firstPage||firstPage===previous){
        stop();
        return;
      }
    }
    const {sentence,lines}=queue[position];
    const utterance=new SpeechSynthesisUtterance(sentence);
    utterance.lang='ja-JP';
    const voice=synth.getVoices().find(v=>/^ja(?:[-_]|$)/i.test(v.lang)&&v.localService);
    if(voice)utterance.voice=voice;
    utterance.rate=Number(speechSpeed.value);
    spoken=utterance;
    utterance.onstart=()=>{
      if(spoken!==utterance)return;
      clearMark();
      marked=lines.map(line=>{
        const box=line.getBBox();
        const background=line.ownerDocument.createElementNS(line.namespaceURI,'rect');
        background.setAttribute('x',box.x-2);
        background.setAttribute('y',box.y);
        background.setAttribute('width',box.width+4);
        background.setAttribute('height',box.height);
        background.setAttribute('rx',2);
        background.setAttribute('fill','#e9c879');
        background.setAttribute('fill-opacity','0.25');
        background.setAttribute('pointer-events','none');
        background.setAttribute('aria-hidden','true');
        line.before(background);
        line.classList.add('araki-speaking');
        return {line,background};
      });
    };
    utterance.onend=()=>{
      if(spoken!==utterance)return;
      spoken=null;
      clearMark();
      position++;
      speak();
    };
    utterance.onerror=()=>{
      if(spoken!==utterance)return;
      spoken=null;
      stop('読み上げを再試行');
    };
    synth.speak(utterance);
  }
  const onChange=new MutationObserver(()=>{
    if(firstPage===paper.firstElementChild)return;
    stop();
    readPage();
  });
  onChange.observe(paper,{childList:true});
  readPage();
  speechButton.onclick=()=>{
    if(running){
      stop('読み上げ再開');
      return;
    }
    if(firstPage!==paper.firstElementChild||position===queue.length)readPage();
    running=true;
    speechButton.textContent='一時停止';
    speak();
  };
  speechButton.hidden=speechSpeed.hidden=false;
  return {dispose(){
    onChange.disconnect();
    stop();
    speechButton.onclick=null;
  }};
}
$('#book').addEventListener('load',()=>{
  stopReaderAudio();
  if($('#reading').hidden||!('speechSynthesis' in window)||!('SpeechSynthesisUtterance' in window))return;
  const doc=$('#book').contentDocument;
  const paper=doc?.querySelector('main');
  const next=doc?.querySelector('#reader-controls #next');
  if(paper?.querySelector('article svg')&&next)audio=prepareSpeech(paper,next);
});
window.addEventListener('pagehide',stopReaderAudio);
