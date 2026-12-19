/* Stateless export for immutable, verified v4 edition JSON. */
(() => {
  'use strict';
  const enc = new TextEncoder();
  const xml = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  let templatePromise;
  const publicTemplate=new URL("edition-reader.html",document.currentScript.src);

  async function unpack(envelope, row) {
    if (!('DecompressionStream' in window)) throw new Error('このブラウザでは電子書籍を開けません。ブラウザを更新してください。');
    const p = envelope.proof;
    if (envelope.schema !== 1 || p?.id !== row.id || p?.key !== row.key || p?.version !== row.version)
      throw new Error('書籍の版を照合できません');
    const stream = new Blob([bytes(envelope.layout)]).stream().pipeThrough(new DecompressionStream('gzip'));
    const body = JSON.parse(await new Response(stream).text());
    if (body.data.id !== row.id+'@'+row.version || !body.data.a5?.pages?.length || !body.data.phone?.pages?.length)
      throw new Error('書籍データを読み込めません');
    return body;
  }

  async function reader(root, row, body) {
    if (!templatePromise) {
      templatePromise = fetch(publicTemplate).then(r => {
        if (!r.ok) throw new Error('共通の読書画面を読み込めません');
        return r.text();
      }).catch(e => { templatePromise=null; throw e; });
    }
    return (await templatePromise)
      .replace('/*fonts*/', () => body.css)
      .replace('<!--name-->', () => xml(row.title))
      .replace('<!--pages-->', () => JSON.stringify(body.data).replace(/</g,'\\u003c'));
  }

  const crcTable = Uint32Array.from({length:256}, (_, n) => {
    for (let i=0; i<8; i++) n = (n & 1) ? (n >>> 1)^0xedb88320 : n >>> 1;
    return n >>> 0;
  });
  function crc32(data) {
    let n = 0xffffffff;
    for (const b of data) n = (n >>> 8)^crcTable[(n^b)&255];
    return (n ^ 0xffffffff) >>> 0;
  }
  // All paths are ASCII. Use ZIP method 0 (required for mimetype, also valid for the rest).
  function zip(files) {
    const local=[], center=[];
    let offset=0, centerSize=0;
    for (const [path,value] of files) {
      const name=enc.encode(path), payload=typeof value==='string'?enc.encode(value):value;
      const crc=crc32(payload);
      const h=new Uint8Array(30), c=new Uint8Array(46);
      const L=new DataView(h.buffer), C=new DataView(c.buffer);
      const w=(v,i,n)=>v.setUint16(i,n,true), d=(v,i,n)=>v.setUint32(i,n,true);
      d(L,0,0x04034b50); w(L,4,20); w(L,12,0x21);
      d(L,14,crc); d(L,18,payload.length); d(L,22,payload.length); w(L,26,name.length);
      d(C,0,0x02014b50); w(C,4,20); w(C,6,20); w(C,14,0x21);
      d(C,16,crc); d(C,20,payload.length); d(C,24,payload.length); w(C,28,name.length); d(C,42,offset);
      local.push(h,name,payload);center.push(c,name);
      offset+=h.length+name.length+payload.length;centerSize+=c.length+name.length;
    }
    const end=new Uint8Array(22), E=new DataView(end.buffer);
    E.setUint32(0,0x06054b50,true);E.setUint16(8,files.length,true);E.setUint16(10,files.length,true);
    E.setUint32(12,centerSize,true);E.setUint32(16,offset,true);
    return new Blob([...local,...center,end],{type:'application/epub+zip'});
  }

  function epub(row, body) {
    const plan=body.data.a5;
    const files=[
      ['mimetype','application/epub+zip'],
      ['META-INF/container.xml','<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'],
      ['EPUB/cover.jpg',bytes(body.cover)]
    ];
    const manifest=[
      '<item id="cover" href="cover.jpg" properties="cover-image" media-type="image/jpeg"/>',
      '<item id="css" href="book.css" media-type="text/css"/>',
      '<item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>'
    ], spine=[];
    const css=body.css.replace(/data:font\/ttf;base64,([A-Za-z0-9+/=]+)/g, (_,b64) => {
      const name='font'+files.length;
      files.push(['EPUB/'+name+'.ttf',bytes(b64)]);
      manifest.push('<item id="'+name+'" href="'+name+'.ttf" media-type="font/ttf"/>');
      return name+'.ttf';
    });
    files.push(['EPUB/book.css',css+'html,body{margin:0;width:100%;height:100%}']);
    const wrap = (title, head, content) => '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="ja" lang="ja"><head><title>'+xml(title)+'</title>'+head+'</head><body>'+content+'</body></html>';
    const nav=plan.toc.map(([,label,n])=>'<li><a href="p'+n+'.xhtml">'+xml(label)+'</a></li>').join('');
    files.push(['EPUB/nav.xhtml',wrap('目次','','<nav xmlns:epub="http://www.idpf.org/2007/ops" epub:type="toc"><h1>目次</h1><ol>'+nav+'</ol></nav>')]);
    plan.pages.forEach((svg,i)=>{
      const n=i+1, name='p'+n;
      const contents=svg.replace(/ href="#page-(\d+)"/g,' href="p$1.xhtml"').replace(/ data-block="[^"]*"/g,'');
      files.push(['EPUB/'+name+'.xhtml',wrap(row.title+' '+n,'<meta name="viewport" content="width=840,height=1192"/><link rel="stylesheet" href="book.css" type="text/css"/>',contents)]);
      manifest.push('<item id="'+name+'" href="'+name+'.xhtml" properties="svg" media-type="application/xhtml+xml"/>');
      spine.push('<itemref idref="'+name+'" properties="page-spread-'+(n%2?'right':'left')+'"/>');
    });
    files.push(['EPUB/package.opf','<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="ja"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">urn:araki:'+xml(row.id)+':'+xml(row.version)+'</dc:identifier><dc:title>'+xml(row.title)+'</dc:title><dc:creator>'+xml(row.author)+'</dc:creator><dc:language>ja</dc:language><meta property="dcterms:modified">2026-12-19T00:00:00Z</meta><meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">landscape</meta></metadata><manifest>'+manifest.join('')+'</manifest><spine page-progression-direction="ltr">'+spine.join('')+'</spine></package>']);
    return zip(files);
  }

  function printable(row, body) {
    return '<!doctype html><html lang="ja"><meta charset="utf-8"><title>'+xml(row.title)+'</title><style>'+body.css+
      '@page{size:A5;margin:0}html,body{margin:0;background:white}article{width:148mm;height:210mm;break-after:page;overflow:hidden}article:last-child{break-after:auto}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}</style>'+
      body.data.a5.pages.map((s,i)=>'<article id="page-'+(i+1)+'">'+s+'</article>').join('')+'</html>';
  }

  function save(blob, filename) {
    const url=URL.createObjectURL(blob), a=document.createElement('a');
    a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }
  function print(row, body) {
    // Open synchronously from the click. The independent print tab survives platform print dialogs.
    const tab=window.open('','_blank');
    if (!tab) throw new Error('PDF保存にはポップアップを許可してください');
    tab.opener=null;
    tab.document.open();tab.document.write(printable(row,body));tab.document.close();
    tab.document.fonts.ready.then(()=>{tab.focus();tab.print();});
  }
  window.ArakiEdition={unpack,reader,epub,printable,save,print};
})();
