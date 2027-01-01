'use strict';
const el=id=>document.getElementById(id);
const manifest=JSON.parse(el('manifest').textContent);
const bank=manifest.bank;
const rack=manifest.studio.map((s,i)=>({...s,title:s.name,family:s.chain.replace('Wildcards - ',''),
  materials:[s.name],engines:s.slots,tags:s.slots,isRack:true,
  text:s.generation===2?'A resynthesized Duet print sent back through Rack. Compare the return with the untreated input.':'An isolated input and its stereo return through Duet Rack FX. The finished instruments blend and reshape that return.'}));
const all=bank.concat(rack);
const byId=new Map(all.map(c=>[c.id,c]));
const bySource=new Map(rack.map(c=>[c.name,c]));
const escapeHtml=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon=name=>'<svg aria-hidden="true"><use href="#i-'+name+'"></use></svg>';
const asOption=(key,name)=>'<option value="'+escapeHtml(key)+'">'+escapeHtml(name)+'</option>';
const routeLabel={raw:'Raw',rack:'Rack',synth:'Duet'};
const modeInfo={focus:'Main',wheel:'Wheel up',soft:'Soft',low:'Low',high:'High',body:'Mid touch',repeat:'4 hits'};
const saveKey='duet-lab-wildcards-v1';
const storage={
 read(k,d){try{return JSON.parse(localStorage.getItem(saveKey+'-'+k))??d}catch{return d}},
 save(k,x){try{localStorage.setItem(saveKey+'-'+k,JSON.stringify(x));return true}catch{return false}}
};
function ids(key){const data=storage.read(key,[]);return Array.isArray(data)?data.filter(v=>byId.has(v)):[]}
const favorites=new Set(ids('stars'));
let historyList=ids('history'), alphabetical=false;
let tab='picks',chosen=bank[0],currentSource=0,mode='focus',stage='synth',results=[],pinned=null;
let ctx,output,currentNode=null,playTicket=0,loopTimer=null,looping=false,frame=0;
let activeWave=null,model=null;
const takeCache=new Map(),pending=new Map(),requests=new Map(),audioCache=new Map();
const notes=['C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B'];
const noteLabel=k=>notes[k%12]+(Math.floor(k/12)-1);
const field=el('query');
const announce=s=>el('status').textContent=s;
const path=(...a)=>a.map(s=>encodeURIComponent(s)).join('/');
const mark=(node,on)=>node.setAttribute('aria-pressed',String(!!on));
const clip=(v,a,b)=>Math.max(a,Math.min(b,v));
const variants=c=>c.isRack?[]:Object.keys(c.notes);
const selectedSignal=()=>({id:chosen.id,mode,stage,currentSource});
const sameSignal=(a,b)=>a&&b&&a.id===b.id&&a.stage===b.stage&&(a.stage==='synth'?a.mode===b.mode:a.currentSource===b.currentSource);
function parts(s){
  const c=byId.get(s.id);
  const source=bySource.get(c.materials[s.currentSource]);
  const synth=s.stage==='synth';
  const row=synth?c:source;
  const kind=synth?s.mode:s.stage;
  let text;
  if(synth){
    const [note,vel]=c.notes[kind];
    text=noteLabel(note)+' · MIDI '+note+' · Vel '+vel+(kind==='wheel'?' · CC1 127':kind==='repeat'?' · ×4':'');
  }else text=routeLabel[s.stage]+' · '+row.title+' · MIDI '+row.pitch;
  return {c,source,row,kind,synth,text};
}
function cachePut(cache,key,value,n){
  cache.delete(key);cache.set(key,value);
  while(cache.size>n)cache.delete(cache.keys().next().value);
}
function context(){
  if(!ctx){
    ctx=new AudioContext({sampleRate:48000});
    output=ctx.createGain();output.connect(ctx.destination);
    adjust();
  }
  return ctx;
}
el('volume').value=clip(+storage.read('volume',70),0,100);
function adjust(){
  const value=+el('volume').value;
  if(output)output.gain.setTargetAtTime((value/100)**1.6,ctx.currentTime,.01);
  el('volume').title='Playback volume '+value+'%';
}
el('volume').oninput=adjust;
el('volume').onchange=()=>storage.save('volume',+el('volume').value);
window.duetTake=(id,record)=>{
  if(!pending.has(id))return;
  cachePut(takeCache,id,record,5);
  pending.get(id).ok(record);
};
function getTake(id){
  if(takeCache.has(id))return Promise.resolve(takeCache.get(id));
  if(pending.has(id))return pending.get(id).promise;
  if(!/^[xyzre]\d{5}$/.test(id))return Promise.reject(Error('Unknown recording.'));
  const script=document.createElement('script');
  let ok,fail;
  const promise=new Promise((a,b)=>{ok=a;fail=b});
  pending.set(id,{promise,ok});
  script.async=true;script.src=path('Data',id+'.js');
  const release=()=>{script.remove();pending.delete(id)};
  script.onload=()=>{fail(Error('Recording is missing.'));release()};
  script.onerror=()=>{fail(Error('Keep Data next to Play Wildcards.html. Missing '+id));release()};
  document.head.append(script);
  return promise;
}
async function getBuffer(row,kind){
  const key=row.id+'-'+kind;
  if(audioCache.has(key))return audioCache.get(key);
  if(requests.has(key))return requests.get(key);
  const request=(async()=>{
    const file=(await getTake(row.id))[kind];
    if(!file)throw Error('This take could not be found.');
    const text=atob(file.audio),data=new Uint8Array(text.length);
    for(let i=0;i<data.length;i++)data[i]=text.charCodeAt(i);
    const buffer=await context().decodeAudioData(data.buffer);
    const n=440,peaks=new Float32Array(n);
    for(let ch=0;ch<buffer.numberOfChannels;ch++){
      const signal=buffer.getChannelData(ch);
      const step=signal.length/n;
      for(let i=0;i<n;i++){
        const end=Math.floor((i+1)*step);
        for(let j=Math.floor(i*step);j<end;j++)peaks[i]=Math.max(peaks[i],Math.abs(signal[j]));
      }
    }
    const scale=Math.max(.00001,...peaks);
    for(let k=0;k<n;k++)peaks[k]/=scale;
    const value={buffer,db:file.db,peaks,peak:scale};
    cachePut(audioCache,key,value,20);
    return value;
  })();
  requests.set(key,request);
  try{return await request}finally{requests.delete(key)}
}
function gainFor(info,wave){
  const ref=info.synth?info.c:info.row[info.kind];
  const target=info.synth&&['Bass','Subs'].includes(info.c.family)?-20.5:-23.5;
  const db=el('match').checked?target-ref.level-wave.db:0;
  return Math.min(.948/wave.peak,10**(db/20));
}
function showTime(offset,duration){
  el('time').textContent=offset.toFixed(2)+' / '+duration.toFixed(2)+' s';
}
function paint(wave,t=0){
  const cn=el('wave'),cw=cn.clientWidth,ch=cn.clientHeight;
  const dpr=window.devicePixelRatio||1,w=Math.round(cw*dpr),h=Math.round(ch*dpr);
  if(cn.width!==w||cn.height!==h){cn.width=w;cn.height=h}
  const g=cn.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,cw,ch);
  g.fillStyle='#34383b';g.fillRect(0,Math.round(ch*.5),cw,.8);
  for(let i=0;i<=32;i++){
    const x=Math.round((cw-1)*i/32);
    if(i%4===0){g.fillStyle='#ffffff0d';g.fillRect(x,0,1,ch)}
    g.fillStyle='#424649';const rise=i%4===0?6:2;
    g.fillRect(x,0,.9,rise);g.fillRect(x,ch-rise,.9,rise)
  }
  if(!wave)return;
  const n=Math.max(16,Math.floor(cw/3)),step=cw/n,p=wave.peaks;
  for(let j=0;j<n;j++){
    let height=0;
    for(let k=Math.floor(j*p.length/n);k<Math.ceil((j+1)*p.length/n);k++)height=Math.max(height,p[k]||0);
    const q=Math.max(1,height**.68*(ch-12)),x=j*step;
    g.fillStyle=x<cw*t?'#ffd8be':'#ff915c';
    g.fillRect(x,(ch-q)*.5,Math.max(.8,step-1),q)
  }
  if(t>0&&t<1){g.fillStyle='#fff5e5';g.fillRect(Math.floor(cw*t),0,1.3,ch)}
}
new ResizeObserver(()=>paint(activeWave)).observe(el('wave'));
function moving(node){
  if(node!==currentNode)return;
  const t=clip(ctx.currentTime-node.since,0,node.wave.buffer.duration);
  paint(node.wave,t/node.wave.buffer.duration);showTime(t,node.wave.buffer.duration);
  frame=requestAnimationFrame(()=>moving(node));
}
function playing(isOn){
  el('play').innerHTML=icon(isOn?'stop':'play');
  mark(el('play'),isOn)
}
function hush(){
  ++playTicket;cancelAnimationFrame(frame);clearTimeout(loopTimer);loopTimer=null;
  const last=currentNode;currentNode=null;
  if(last){
    last.source.onended=null;
    const t=ctx.currentTime;
    last.volume.gain.cancelScheduledValues(t);
    last.volume.gain.setTargetAtTime(0,t,.004);
    try{last.source.stop(t+.026)}catch{}
  }
  playing(false);
}
function stop(){
  hush();show(selectedSignal(),false);
  announce('Stopped · '+chosen.title)
}
async function show(signal,play=true,start=0,comparison=false){
  hush();
  const serial=playTicket,info=parts(signal);
  model=signal;
  el('takeName').textContent=info.text;
  activeWave=null;paint(null);showTime(0,0);
  try{
    const ac=context();
    if(play&&ac.state!=='running')await ac.resume();
    const wave=await getBuffer(info.row,info.kind);
    if(serial!==playTicket)return;
    activeWave=wave;paint(wave);showTime(0,wave.buffer.duration);
    if(!play)return;
    const duration=wave.buffer.duration;
    const src=ac.createBufferSource(),gain=ac.createGain(),now=ac.currentTime;
    const from=clip(start*duration,0,duration-.025),level=gainFor(info,wave);
    src.buffer=wave.buffer;src.connect(gain);gain.connect(output);
    gain.gain.setValueAtTime(from===0?level:0,now);
    if(from>0)gain.gain.linearRampToValueAtTime(level,now+.004);
    gain.gain.setValueAtTime(level,now+Math.max(.005,duration-from-.018));
    gain.gain.linearRampToValueAtTime(0,now+duration-from);
    const node={source:src,wave,volume:gain,since:now-from};
    currentNode=node;
    src.onended=()=>{
      if(node!==currentNode)return;
      currentNode=null;cancelAnimationFrame(frame);playing(false);paint(wave);showTime(duration,duration);
      src.disconnect();gain.disconnect();
      if(!comparison && (looping||el('roll').checked)){
        loopTimer=setTimeout(()=>{if(serial===playTicket){if(looping)show(signal);else step(1)}},300);
      }
    };
    if(comparison)el('takeName').textContent='A · '+info.c.title+' / '+(info.synth?modeInfo[info.kind]:routeLabel[info.kind]);
    src.start(now,from);playing(true);moving(node);
    announce((comparison?'A  ·  ':'')+info.c.title+'   /   '+info.text);
    if(!comparison&&historyList[0]!==chosen.id){
      historyList=[chosen.id,...historyList.filter(id=>id!==chosen.id)].slice(0,80);
      storage.save('history',historyList)
    }
  }catch(error){if(serial===playTicket){announce('Playback error · '+error.message);playing(false)}}
}
function playCurrent(){show(selectedSignal())}
function toggle(){if(currentNode||loopTimer)stop();else playCurrent()}
function step(direction){
  if(!results.length)return;
  const i=results.indexOf(chosen);
  choose(results[i<0?0:(i+direction+results.length)%results.length],true,true)
}
function shuffle(){
  const items=results.filter(c=>c.id!==chosen.id);
  if(items.length)choose(items[Math.floor(Math.random()*items.length)],true,true);
  else if(results.length)choose(results[0])
}
el('seek').onclick=e=>{
  if(!activeWave||e.detail===0){playCurrent();return}
  const b=el('seek').getBoundingClientRect();
  show(model||selectedSignal(),true,(e.clientX-b.x)/b.width,!sameSignal(model,selectedSignal()))
};
el('play').onclick=toggle;el('next').onclick=()=>step(1);el('prev').onclick=()=>step(-1);
el('shuffle').onclick=shuffle;
function repeat(on){
  looping=on;el('repeat').classList.toggle('on',on);mark(el('repeat'),on);
  if(on)el('roll').checked=false;
  if(!on&&loopTimer){clearTimeout(loopTimer);loopTimer=null}
}
el('repeat').onclick=()=>repeat(!looping);
el('roll').onchange=()=>{repeat(false);if(el('roll').checked&&!currentNode)playCurrent()};
el('match').onchange=()=>{
  const n=currentNode;
  if(n&&model){
    const t=ctx.currentTime, end=n.since+n.wave.buffer.duration;
    if(end-t>.05){
      n.volume.gain.cancelScheduledValues(t);
      const gain=gainFor(parts(model),n.wave);
      n.volume.gain.setTargetAtTime(gain,t,.02);
      n.volume.gain.setValueAtTime(gain,end-.018);
      n.volume.gain.linearRampToValueAtTime(0,end)
    }
  }
  announce(el('match').checked?'Loudness matching on · dynamics within each sound are preserved':'Original levels · hot returns are limited to safe preview gain')
};

function setStar(marker,yes){mark(marker,yes);marker.title=yes?'Remove star':'Add star'}
function updateStars(){
  el('likedCount').textContent=favorites.size;
  setStar(el('star'),favorites.has(chosen.id));
  document.querySelectorAll('#list .entry').forEach(box=>setStar(box.querySelector('.star'),favorites.has(box.dataset.id)));
  el('export').disabled=!favorites.size
}
function star(c){
  if(favorites.has(c.id))favorites.delete(c.id);else favorites.add(c.id);
  const wrote=storage.save('stars',[...favorites]);
  if(tab==='faves')filter();else updateStars();
  announce(wrote?(favorites.has(c.id)?'Starred ':'Removed ')+c.title:'Browser storage unavailable · Save stars to keep this list')
}
el('star').onclick=()=>star(chosen);
const sourceItems=c=>c.materials.map(n=>bySource.get(n)).filter(Boolean);
function effects(c){return [...new Set(sourceItems(c).flatMap(s=>s.slots))]}
function terms(c){
  const a=c.engines.flatMap(s=>s.split('+')).filter(Boolean);
  if(!c.isRack&&c.materials.length)a.push('Rack source');
  if(!c.isRack&&!c.materials.length)a.push('Duet only');
  if(!c.isRack)a.push(c.mono?'Mono play':'Poly play');
  return [...new Set(a)]
}
for(const c of all){
  c.words=terms(c);
  c.index=[c.title,c.family,c.text,...c.words,...c.tags,...c.materials,...effects(c),...sourceItems(c).map(s=>s.family),...(c.sources||[]),c.id,c.feature?'picks':''].join(' ').toLowerCase()
}
function content(){
  if(tab==='picks')return bank.filter(c=>c.feature);
  if(tab==='faves')return [...favorites].map(k=>byId.get(k));
  if(tab==='recent')return historyList.map(k=>byId.get(k));
  return tab==='rack'?rack:bank
}
function options(){
  const items=content();
  const choices=(vals,label)=>asOption('',label)+Array.from(new Set(vals)).sort((a,b)=>a.localeCompare(b)).map(k=>asOption(k,k)).join('');
  el('family').innerHTML=choices(items.map(x=>x.family),tab==='rack'?'All chains':'All families');
  el('tone').innerHTML=choices(items.flatMap(x=>x.words),tab==='rack'?'All effects':'All engines');
}
function page(value,keepQuery=false){
  tab=value;
  if(!keepQuery)field.value='';
  document.querySelectorAll('#tabs button').forEach(btn=>mark(btn,btn.dataset.tab===tab));
  el('recent').classList.toggle('on',tab==='recent');
  field.placeholder=tab==='rack'?'Search sources or effects…':'Search sounds, layers, effects…';
  options();filter()
}
function filter(){
  const query=field.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const family=el('family').value,tone=el('tone').value;
  results=content().filter(c=>(!family||c.family===family)&&(!tone||c.words.includes(tone))&&query.every(x=>c.index.includes(x)));
  if(alphabetical)results.sort((a,b)=>a.title.localeCompare(b.title));
  const list=el('list');
  el('result').textContent=results.length+' '+(tab==='rack'?'inputs':tab==='recent'?'recent':results.length===1?'sound':'sounds');
  const rows=results.map((c,i)=>'<div class="entry" data-id="'+c.id+'"><button class="go" aria-label="Play '+escapeHtml(c.title)+'"><span class="number">'+String(i+1).padStart(2,'0')+'</span><span class="name">'+escapeHtml(c.title)+'</span><span class="category">'+escapeHtml(c.family)+'</span></button><button class="icon star" aria-label="Star '+escapeHtml(c.title)+'">'+icon('star')+'</button></div>');
  const noData=tab==='faves'&&!favorites.size?'Star a sound with F to collect it here.':tab==='recent'&&!historyList.length?'Played sounds will appear here.':'No matches in this selection.';
  list.innerHTML=rows.join('')||'<div class="empty">'+noData+'<br><button id="broaden">Search all sounds</button></div>';
  if(!rows.length)el('broaden').onclick=()=>page('all',tab!=='all');
  list.scrollTop=0;updateStars();highlight(false)
}
function highlight(scroll){
  const list=el('list'),old=list.querySelector('.active');
  if(old){
    old.classList.remove('active');old.querySelector('.go').removeAttribute('aria-current');
    old.querySelector('.number').textContent=String(results.indexOf(byId.get(old.dataset.id))+1).padStart(2,'0');
  }
  const next=list.querySelector('[data-id="'+chosen.id+'"]');
  if(next){
    next.classList.add('active');next.querySelector('.go').setAttribute('aria-current','true');
    next.querySelector('.number').innerHTML=icon('wave');
    if(scroll){
      const n=next.getBoundingClientRect(),b=list.getBoundingClientRect();
      if(n.top<b.top||n.bottom>b.bottom)list.scrollTop+=n.top-b.top-b.height*.38
    }
  }
}
el('list').onclick=e=>{
  const item=e.target.closest('.entry');if(!item)return;
  const c=byId.get(item.dataset.id);
  if(e.target.closest('.star'))star(c);else choose(c)
};
el('tabs').onclick=e=>{
  const nav=e.target.closest('[data-tab]');if(!nav)return;
  page(nav.dataset.tab);
  if(results.length&&!results.includes(chosen))choose(results[0],false)
};
el('recent').onclick=()=>page('recent');
el('family').onchange=el('tone').onchange=filter;
field.oninput=filter;
el('order').onclick=()=>{alphabetical=!alphabetical;el('order').textContent=alphabetical?'Studio order':'Sort A–Z';filter()};
function saveLink(node,url,name){node.href=url;node.download=name;node.title=name}
function paintPin(){
  const pin=el('pin'),ab=el('ab'),c=pinned?parts(pinned):null;
  pin.innerHTML=icon('pin')+(sameSignal(pinned,selectedSignal())?'Unpin':'Pin A');
  ab.textContent=pinned?'A · '+c.row.title+' / '+(c.synth?modeInfo[c.kind]:routeLabel[c.kind]):'Compare';
  ab.title=pinned?'Play pinned take (A) · Current take (B)':'Pin a sound to compare it';
  ab.disabled=!pinned
}
function route(){
  const info=parts(selectedSignal());
  const studio=info.source;
  const source=el('input');
  el('lab').hidden=!studio;
  el('preset').hidden=chosen.isRack;
  const modes=variants(chosen);
  el('variations').hidden=chosen.isRack;
  el('variations').innerHTML=modes.map((k,i)=>'<button aria-pressed="'+(stage==='synth'&&mode===k)+'" data-mode="'+k+'" title="Play '+modeInfo[k]+' ('+(i+1)+')">'+modeInfo[k]+'</button>').join('');
  if(!chosen.isRack)saveLink(el('preset'),path('Presets',chosen.family,chosen.title+'.vstpreset'),chosen.title+'.vstpreset');
  el('root').hidden=!info.synth;
  if(info.synth){
    saveLink(el('root'),path('C keys',chosen.family,chosen.root),chosen.root);
    el('wav').textContent='Note WAV';
    saveLink(el('wav'),path('Notes',chosen.family,chosen.wav),chosen.wav);
  }else{
    const name=studio.name+'.wav';
    el('wav').textContent=routeLabel[stage]+' WAV';
    saveLink(el('wav'),path('Studio','Matched',routeLabel[stage],name),studio.name+' - '+routeLabel[stage]+'.wav');
  }
  if(studio){
    source.innerHTML=chosen.materials.map((key,i)=>asOption(i,'Input · '+key)).join('');
    source.value=currentSource;source.hidden=chosen.isRack;
    const flow=chosen.isRack?['raw','rack']:['raw','rack','synth'];
    el('path').innerHTML=flow.map(k=>'<button data-stage="'+k+'" aria-pressed="'+(k===stage)+'">'+routeLabel[k]+'</button>').join('');
    el('fx').textContent=studio.family+'  ·  '+studio.slots.join(' → ');
    el('fx').title=studio.chain+' · Input MIDI '+studio.pitch;
    const related=el('related');related.replaceChildren();
    if(chosen.isRack){
      for(const id of studio.uses.slice(0,3)){
        const child=byId.get(id),btn=document.createElement('button');btn.className='tag';
        btn.textContent='→ '+child.title;
        btn.onclick=()=>{page('all');choose(child,true,true);currentSource=child.materials.indexOf(studio.name);route()};
        related.append(btn)
      }
    }
  }
  paintPin()
}
function choose(c,play=true,scroll=false){
  const old=chosen;
  chosen=c;
  if(c!==old){
    currentSource=0;
    if(c.isRack){stage=old.isRack?stage:'rack';mode='focus'}
    else{stage='synth';if(!variants(c).includes(mode))mode='focus'}
  }
  el('title').textContent=c.title;
  el('section').textContent=c.isRack?'Rack / '+c.family:c.family;
  el('serial').textContent=c.isRack?'Studio':c.feature?'Pick '+String(bank.indexOf(c)+1).padStart(2,'0')+' / 36':'WC · '+c.id.toUpperCase();
  el('notes').textContent=c.text;
  const chips=c.tags.filter(Boolean).map(s=>rack.find(x=>x.tag===s)?.family||s);
  el('labels').innerHTML=chips.map(s=>'<button class="tag" data-label="'+escapeHtml(s)+'">'+escapeHtml(s)+'</button>').join('');
  el('sectionName').textContent=c.isRack?'Duet Rack FX':'Sound layers';
  el('engine').textContent=c.isRack?'MIDI '+c.pitch+'  ·  48 kHz':(c.mono?'Monophonic':'Polyphonic')+(c.materials.length?'  ·  Rack print':'  ·  Duet only');
  const layer=(s,i)=>'<div class="layer"><span class="l">'+(c.isRack?i+1:i?'B':'A')+'</span><b>'+escapeHtml(s)+'</b><small>'+escapeHtml(c.isRack?'':c.engines[i].replaceAll('+',' + '))+'</small></div>';
  el('layers').innerHTML=(c.isRack?c.slots:c.sources).map(layer).join('');
  el('layers').title=c.isRack?c.chain:c.engines.join(' · ');
  el('copy').title=c.isRack?'Copy Rack chain name':'Copy synth name';
  route();highlight(scroll);setStar(el('star'),favorites.has(c.id));
  show(selectedSignal(),play);
  if(!play)announce(c.isRack?'Duet Rack FX → Recall → '+c.chain:'Duet Synth → My presets → Wildcards → '+c.title)
}
el('input').onchange=()=>{currentSource=+el('input').value;if(stage==='synth')stage='raw';route();playCurrent()};
el('path').onclick=e=>{const key=e.target.closest('button')?.dataset.stage;if(key){stage=key;route();playCurrent()}};
function variant(key){if(!key)return;stage='synth';mode=key;route();playCurrent()}
el('variations').onclick=e=>variant(e.target.closest('button')?.dataset.mode);
el('labels').onclick=e=>{const tag=e.target.closest('button')?.dataset.label;if(tag){field.value=tag;page(chosen.isRack?'rack':'all',true)}};
el('pin').onclick=()=>{
  pinned=sameSignal(pinned,selectedSignal())?null:selectedSignal();
  paintPin();announce(pinned?'Pinned '+chosen.title+' · A plays this take, B plays the current take':'Pin cleared')
};
el('ab').onclick=()=>{if(pinned)show(pinned,true,0,true)};
el('copy').onclick=async()=>{
  const label=chosen.isRack?chosen.chain:chosen.title;
  try{await navigator.clipboard.writeText(label);announce('Copied '+label)}
  catch{const f=document.createElement('textarea');f.value=label;document.body.append(f);f.select();const ok=document.execCommand('copy');f.remove();announce(ok?'Copied '+label:label)}
};

el('export').onclick=()=>{
  const header=['Duet Lab / Wildcards','Starred sounds','ID\tName\tFamily\tTarget'];
  const rows=[...favorites].map(k=>{
    const c=byId.get(k);
    return [k,c.title,c.family,c.isRack?c.chain:'Wildcards / '+c.title].join('\t')
  });
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([[...header,...rows,''].join('\r\n')],{type:'text/plain;charset=utf-8'}));
  link.download='Wildcards - My stars.txt';link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),10000);
  announce('Exported '+rows.length+' stars')
};
el('import').onclick=()=>el('files').click();
el('files').onchange=async()=>{
  const input=el('files'),file=input.files[0];if(!file)return;
  input.value='';
  if(file.size>2e6){announce('Use a Wildcards stars file under 2 MB');return}
  try{
    const data=await file.text();
    const ids=data.trim().startsWith('[')?JSON.parse(data):data.split(/\r?\n/).map(s=>s.split('\t')[0].trim());
    const selected=ids.filter(id=>byId.has(id));
    if(!selected.length)throw Error();
    for(const id of selected)favorites.add(id);
    const ok=storage.save('stars',[...favorites]);page('faves');
    announce('Read '+selected.length+' stars'+(ok?'':' · Browser storage unavailable'))
  }catch{announce('No Wildcards stars were found in that file. Existing stars were kept.')}
};
const help=el('guide');
el('help').onclick=()=>help.showModal();
el('close').onclick=()=>help.close();
document.addEventListener('keydown',evt=>{
  const k=evt.key.toLowerCase(),target=evt.target;
  if(help.open||evt.ctrlKey||evt.altKey||evt.metaKey||evt.isComposing)return;
  if(target===field){
    if(k==='enter'&&results.length){evt.preventDefault();field.blur();choose(results[0])}
    if(k==='escape'){evt.preventDefault();field.value='';field.blur();filter()}
    return
  }
  if(['SELECT','INPUT'].includes(target.tagName)&&k!=='escape')return;
  if(evt.repeat&&!['arrowdown','arrowup'].includes(k))return;
  const actions={' ':toggle,'arrowdown':()=>step(1),'arrowup':()=>step(-1),'arrowright':()=>step(1),'arrowleft':()=>step(-1),
    'escape':()=>{target.blur();stop()},'r':shuffle,'f':()=>star(chosen),'/':()=>{field.focus();field.select()},
    'p':()=>el('pin').click(),'a':()=>el('ab').click(),'b':playCurrent,'?':()=>help.showModal()};
  const cmd=actions[k];
  if(cmd){evt.preventDefault();cmd()}
  if(/^[1-6]$/.test(k)){
    evt.preventDefault();
    if(chosen.isRack){if(+k<3){stage=k==='1'?'raw':'rack';route();playCurrent()}}
    else variant(variants(chosen)[+k-1])
  }
});
page('picks');
choose(bank[0],false);
adjust();
