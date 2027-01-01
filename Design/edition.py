"""Release decisions. Keep useful performance maps separate from individual timbres."""
from remix import *
from shortlist import distance
from deposit import LIB,DESK,HOME,create,no_link
import re

PASSES=BASE+('revised','ear')
PICKS={
 'e00000':'Rip Current','e00010':'Ghost Print',
 'x02687':'Tunnel Vision','x01297':'Pressure Point','x02815':'Foam Party',
 'x03347':'Cross Traffic','x04631':'Hot Water','x04420':'Birds Above',
 'x03924':'Hotwire','x00111':'Mistral','x02495':'Serrated',
 'y00072':'Hush Money','y00403':'Splash Damage','y00749':'Polar Glass',
 'y00954':'Still Life','y01196':'Abandoned Pool','y00186':'Zip Tie',
 'y01033':'Doppler','y00182':'Switchblade Kiss','y00289':'Chandelier',
 'y01280':'Fugitive','y01378':'Duty Free','y00557':'Eyelash',
 'x00007':'Velvet Booth','y00016':'Packing Tape','y00022':'Intake',
 'y00026':'Ice Pick','y00036':'Spilled Oil','z00014':'Splinters'}
FIRST=['y00072','x00000','y00013','y00186','x00002','y00031','x00012','x00005','x00016',
       'y00005','y00019','y00034','y00037','y00014','e00000','e00004','e00009','y00008',
       'x03347','x02815','y00749','y00954','y01196','y00403','x00014','x00017',
       'y00015','x01297','z00000','z00005','z00009','z00017','y00035','e00007','e00010','e00002']
SKIP={'x04238','x02300','x04420','x00033','x00032','x00028','x00039'}
# A stable source name and a specific articulation. Every entry also gets a
# searchable description of both actual tone generators and its control.
NOUNS={
 'chop':'Clip Choke Pick Chop Hitch Pinch', 'scoop':'Scoop Clav Swivel Twist Yawn',
 'pluck':'Pick Wire Finger Bridge Strum','pluck2':'Haze Silk Shade Bloom Wake',
 'mallet':'Tap Knock Mallet Thump Rap','bell':'Chime Bell Gong Ring Crystal',
 'chink':'Tick Pin Wink Speck Coin','felt':'Felt Keys Lining Room Soft',
 'tine':'Tine Coil Suitcase Bar Key','organ':'Stops Chapel Rotor Organ Pipe',
 'wash':'Wash Halo Glow Fog Cloud','swell':'Rise Float Bloom Spread Tide',
 'bed':'Shadow Underpass Basement Mist Bed','veil':'Veil Static Screen Film Dust',
 'reverse':'Rewind Pull Return Breath Swell','strings':'Bow Ensemble Section Rosin Suspense',
 'big':'Wall Choir Stack Array Swarm','stab':'Stab Stinger Punch Hit Jab',
 'brass':'Horn Brass Signal Blast Band','vowel':'Mouth Voice Chant Call Vowel',
 'breath':'Breath Flute Whistle Reed Breeze','slide':'Slide Bend Glide Curl Lead',
 'smooth':'Silk Solo Ribbon Air Line','chip':'Chip Pixel Arcade Pulse Byte',
 'bite':'Bite Cut Bit Snap Edge','scorch':'Fuzz Burn Rust Grind Overdrive',
 'clock':'Clock Step Relay Meter Pulse','turn':'Turn Sway Swing Shuffle Wave',
 'coil':'Loop Roll Ratchet Rush Triplet','splinter':'Shards Melt Scatter Skip Fracture',
 'mirror':'Ghost Echo Reflection Reply Double','bass':'Bass Motor Engine Growl Drag',
 'rub':'Bounce Rub Rubber Jab Thud','floor':'Floor Sub Foundation Low Weight',
 'lamps':'Piano Keys Cushion Glow Felt','levers':'Flick Pull Ping Pick Pop',
 'chime':'Bells Glint Halo Chime Coins','touch':'Mallet Tap Contact Roll Tip',
 'flutter':'Flutter Wings Shake Wind Tremolo','crush':'Crush Snag Crack Crunch Glitch',
 'spin':'Spin Sweep Flight Swerve Lift','aloft':'Height Luster Air Chiffon Skies',
 'choir':'Choir Hum Vowel Choral Throat','wait':'Half Light Drag Slow Tape',
 'drip':'Drip Gate Toggle Current Tide','billow':'Dusk Hollow Sleep Cloud Night',
 'relic':'Bend Glide Slide Whine Slope','stamp':'Stamp Punch Jab Strike Splash'}
TYPE={'f':'FM','h':'additive','w':'wavetable','v':'analog','r':'modeled',
      'g':'granular','m':'sampled','s':'studio','q':'sampled'}

def normname(name):
    return re.sub(r'[^a-z0-9]','',name.casefold())
def sources(c):
    if c['capsule'] in NOUNS and not c['family'] in ('Cycles','Switches'):
        return c['tags'][-2:]
    return c['title'],c['patch']['layerName']
def machine(v,pre):
    live=[]
    for f,n in [('op1Level','FM'),('addLevel','additive'),('wtCLevel','wavetable'),
       ('wtELevel','wavetable'),('levelA','analog'),('rsLevel','modeled'),('stLevel','studio'),
       ('grLevel','granular'),('msLevel','sampled')]:
        if v.get(pre+f,0)>.001 and n not in live:live.append(n)
    return '+'.join(live)
def describe(c):
    v=c['patch']['values']
    a,b=sources(c)
    info='A '+a+' ('+machine(v,'')+'). B '+b+' ('+machine(v,'b_')+').'
    if c['family'] in ('Cycles','Switches'):info=' / '.join(c['meta']['sources'])+'.'
    s=c['family']+'. '+c['text']
    if len(s)+len(info)<295:s+=' '+info
    if len(s)>298:raise ValueError(s)
    c['patch']['description']=s
    c['colors']=[machine(v,''),machine(v,'b_')]
    c['sources']=[a,b]

def assign(bank,old):
    used={normname(p['name'].split(' / ')[-1])for p in old}
    out={}
    for k,c in bank.items():
        fixed=c['capsule'] in ('Solos','Touch','Flares') or k.startswith('z')
        name=PICKS.get(k,c['title'] if fixed else '')
        if name:
            if normname(name) in used:
                if fixed:name='Wild '+name
                else:continue
            if normname(name) in used:raise ValueError(name)
            used.add(normname(name))
            out[k]=name
    for k,c in bank.items():
        if k not in out:
            a,b=sources(c)
            a=a.title();b=b.title()
            options=NOUNS[c['capsule']].split()
            def cost(title):
                h=hashlib.sha256((k+title).encode('utf8')).hexdigest()
                return int(h[:9],16)
            choices=[a+' '+n for n in sorted(options,key=cost) if n.casefold() not in a.casefold()]
            choices+=[b+' '+n for n in sorted(options,key=cost) if n.casefold() not in b.casefold()]
            choices+=[a+' + '+b,b+' + '+a]
            name=next((v for v in choices if normname(v)not in used and len(v)<32),None)
            if not name:raise ValueError((k,choices))
            out[k]=name
            used.add(normname(name))
        title=out[k]
        if not re.fullmatch('[A-Za-z0-9 +()_-]+',title):raise ValueError(title)
        describe(c)
        c['title']=title
        c['patch']['name']='Wildcards / '+title
        c['picked']=k in FIRST
    return bank

def approve(k,c,m,f):
    if k in SKIP:return 'ear'
    if c['capsule'] in ('Touch','Solos','Flares') or k.startswith('z'):return ''
    keys=('low','focus','high','wheel')
    if min(m[j]['mono'] for j in keys)<-2.68:return 'mono'
    if max(abs(m[j]['balance']) for j in keys)>2.64:return 'image'
    if m['wheelDiff']<-25:return 'quiet wheel'
    if m['focus']['loud']<-33.63 or m['focus']['peak']<-27:return 'weak'
    if m['key']['core']<.167 and c['family']not in ('Oddities','Transitions','Stretched'):return 'pitch'
    if c['family'] in LONG and m['key']['hold']>0.59 and m['key']['change']<.122:return 'static'
    if c['family'] in ('Leads','Voices','Organ','Brass','Stacks','Distorted') and m['key']['change']<.142 and m['key']['mid']>.48:return 'similar mids'
    if c['family'] in ('Bass','Subs')and m['key']['harmonic1']>.966:return 'plain'
    if max(m[z]['loud'] for z in ('focus','high','low'))-min(m[z]['loud']for z in ('focus','high','low'))>5.5:return 'uneven'
    return ''

def trim(c,q):
    v=c['patch']['values']
    levels=[q[key]['loud'] for key in ['focus','high','low']]
    db0=.63*levels[0]+.37*np.median(levels)
    bass=c['family'] in BASS or c['focus']<45
    target=-20.25 if bass else -25.47 if c['family']in LONG else -24.45
    if c['family']=='Accents':target=-22.53
    pad=-2.9 if v.get('playMode',0)==0 else -4.3
    peak=max(q[j]['peak']for j in playing(c))
    loudest=max(q[j]['loud']for j in ('wheel','focus','low','high'))
    boost=min(6.,target-db0,pad-peak,(-16.65 if bass else -19.1)-loudest)
    change=math.floor(boost*10+.00001)/10
    v['output']=cv('output',change)
    return {'gain':change,'peak':round(float(peak+change),2),'loud':round(float(levels[0]+change),2)}

def choose():
    original,t,f=bankdata(PASSES)
    bank={};trims={};rejected=Counter()
    for k,p in original.items():
        why=approve(k,p,t[k],f[k])
        if why:
            rejected[why]+=1;continue
        trims[k]=trim(p,t[k])
        bank[k]=p
    old=stock()
    assign(bank,old)
    if len({q['title'].lower()for q in bank.values()})!=len(bank):raise ValueError('duplicate')
    # Capture the exact sources the VST needs. Do not depend on scratch files in the build.
    sources={SOUND/v[8:] for c in bank.values()for k,v in c['patch'].items()if k in ('sampleMap','sampleMapB','grainFile','grainFileB')}
    for m in list(sources):
        if m.suffix=='.duetmap':sources.update(m.parent/q['file']for q in read(m)['zones'])
    present={f for f in (SOUND/'Wildcards').rglob('*')if f.is_file()}
    if present!=sources:raise ValueError(('orphans',list(present-sources)[:6],'missing',list(sources-present)[:6]))
    save(QA/'selected.json',bank)
    save(QA/'trim.json',trims)
    print('Population',len(bank),'of',len(original),'files',len(sources),'cut',dict(rejected))
    print('Picks kept',len([k for k in FIRST if k in bank]),'lost',set(FIRST)-set(bank))
    print('Categories',dict(Counter(r['family']for r in bank.values())))
    print('Peak bound',max(c['peak']for c in trims.values()))
    print('Focus loudness range',np.percentile([z['loud']for z in trims.values()],[0,5,50,95,100]).round(1))
    print('First',[(k,c['title']) for k,c in list(bank.items())[23:35]])
    return bank
def publish(bank):
    index=[]
    for k,c in bank.items():
        fam=c['family']; title=c['title']
        path=PROGRAMS/'Wildcards'/fam/(title+'.json')
        create(path,json.dumps(c['patch'],indent=2,ensure_ascii=False)+'\n')
        index.append({'id':k,'title':title,'family':fam,'tags':c['tags'],'pitch':c['focus'],
                      'sources':c['sources'],'engines':c['colors'],'feature':c['picked'],'design':c['capsule']})
    create(ROOT/'Factory/Wildcards.json',json.dumps(index,indent=2,ensure_ascii=False)+'\n')
def install(bank):
    root=HOME/'Wildcards'
    for k,c in bank.items():
        dst=root/c['family']/(c['title']+'.json')
        no_link(dst)
        p=local(c['patch'],LIB)
        create(dst,json.dumps(p,indent=2,ensure_ascii=False)+'\n')
        if read(dst)!=p:raise ValueError(dst)
    print('Preset folder verified',root,len(bank))
if __name__=='__main__':
    if 'install' in sys.argv:install(read(QA/'selected.json'))
    else:
        bank=choose()
        if 'publish' in sys.argv:publish(bank)
