"""Create local, on-demand previews from the final VST3 captures.

Each .js data file is a single call with JSON-encoded lossless FLAC takes. No
fetch, network server or special browser flags are needed on a file:// page.
The separate, full-resolution WAV and .vstpreset files remain usable in FL.
"""
from render import *
from listen import peak,db,rms,check
from proof import collection, user_patch, response
from deposit import DESK, create, no_link
from concurrent.futures import ThreadPoolExecutor
import base64, io, re
import soundfile as sf

OUTPUT=TEMP/'deployed'
WALL=DESK/'Data'
def flac(x):
    # Preview files are 16-bit, same sample rate and gain as the instrument.
    # Never clip a very hot FX return. The cue data records the transport trim.
    target=.947
    trim=min(1.,target/max(peak(x),1.e-8))
    if not np.isfinite(x).all() or rms(x)<1.e-7:raise ValueError('Invalid take')
    file=io.BytesIO()
    sf.write(file,(trim*x).T,SR,format='FLAC',subtype='PCM_16')
    file.seek(0)
    z,rate=sf.read(file,dtype='float32',always_2d=True)
    if rate!=SR or peak(z.T-trim*x)>.00003:raise ValueError('FLAC preview differs')
    return {'db':round(float(db(trim)),4),'audio':base64.b64encode(file.getvalue()).decode('ascii')}

def datafile(code,data):
    if not re.fullmatch('[a-z][0-9]{5}',code):raise ValueError(code)
    payload='duetTake('+json.dumps(code)+','+json.dumps(data,separators=(',',':'))+');\n'
    create(WALL/(code+'.js'),payload)

def print_name(c):
    return c['title']+' - MIDI '+str(c['focus'])+'.wav'

def bank_entry(kc):
    k,c=kc
    data={}
    for kind in response(c):
        if kind=='load':continue
        x=audio(OUTPUT/(k+'_'+kind))
        data[kind]=flac(x)
        if kind=='focus':
            path=DESK/'Notes'/c['family']/print_name(c)
            if not path.is_file():
                out=io.BytesIO()
                sf.write(out,x.T,SR,format='WAV',subtype='PCM_24')
                create(path,out.getvalue())
            z,rate=sf.read(path,dtype='float32',always_2d=True)
            if rate!=SR or peak(z.T-x)>1.22e-7:raise ValueError(path)
            q=check(x)
    datafile(k,data)
    create(DESK/'Presets'/c['family']/(c['title']+'.vstpreset'),preset(user_patch(c)))
    return k,{'level':q['loud'],'peak':q['peak'],'modes':list(data)}

def desk_entry(ic):
    i,row=ic
    data={}
    for kind in ['Raw','Rack']:
        x,rate=sf.read(DESK/'Studio'/kind/(row['name']+'.wav'),always_2d=True,dtype='float32')
        if rate!=SR:raise ValueError(row['name'])
        data[kind.lower()]=flac(x.T)
    datafile(f'r{i:05d}',data)
    return row['name']
def publish(sound='bank',threads=2):
    no_link(DESK)
    with ThreadPoolExecutor(max_workers=threads)as pool:
        if sound=='studio':
            result=list(pool.map(desk_entry,enumerate(read(QA/'racklist.json'))))
            print('Studio data',len(result),flush=True)
        else:
            jobs=list(collection().items())
            result={}
            for k,q in pool.map(bank_entry,jobs):
                result[k]=q
                if len(result)%80==0:print('Notes and presets',len(result),'/',len(jobs),flush=True)
            save(QA/'cues.json',result)
            print('Published',len(result),'instruments and',sum(len(c['modes'])for c in result.values()),'single-note takes',flush=True)
if __name__=='__main__':publish(*sys.argv[1:])
