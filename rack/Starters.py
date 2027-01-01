"""Build starter chains in isolated racks. Never sends commands to a DAW."""
import os, json, subprocess as sp, sys, tempfile, time, re, shutil, concurrent.futures
from pathlib import Path

base=Path(__file__).resolve().parent
pack=base.parents[1]/'outputs/Duet Rack'
user=Path(os.environ['LOCALAPPDATA'])/'Duet Lab/Rack'
def create(title,role,chain):
    vst=pack/'VST3'/('Duet Rack FX.vst3' if role=='effect' else 'Duet Rack Instrument.vst3')
    with tempfile.TemporaryDirectory(dir=base/'build') as temp:
        local=Path(temp)/'Duet Lab/Rack'
        (local/'imports').mkdir(parents=True)
        for fn in ['catalog.xml','imports/DX Keys.vstpreset']:
            shutil.copyfile(user/fn,local/fn)
        opts=dict(encoding='utf-8',errors='replace',env=dict(os.environ,LOCALAPPDATA=temp),creationflags=sp.CREATE_NO_WINDOW)
        with sp.Popen([base/'tests/build/RackCheck.exe',vst,'--listen',('18' if 'Snare' in title else '32')],stdout=sp.PIPE,stderr=sp.STDOUT,**opts) as host:
            for line in host.stdout:
                m=re.fullmatch(r'READY ([0-9a-f]{32}) (\d+)',line.strip())
                if m and int(m[2])==host.pid: break
            else: raise ValueError('Test host unavailable')
            def invoke(op,*args):
                r=sp.run([sys.executable,'-B',pack/'Link/rack.py',op,m[1],*map(str,args),'--json'],capture_output=True,**opts)
                if r.returncode: raise ValueError(r.stderr)
                obj=json.loads(r.stdout)
                report=obj.get('state',obj)
                assert report['id']==m[1] and report['pid']==host.pid
                if op=='set': print(title,[(p['name'],p['display']) for p in obj['readback']],flush=True)
                return report
            for i,(plugin,values,macro) in enumerate(chain,1):
                invoke('load',i,plugin,'--expected','empty')
                if plugin=='UVI Player':
                    invoke('import',i,'DX Keys','--expected',plugin)
                    time.sleep(1.4)
                invoke('set',i,*[f'{k}={v}' for k,v in values.items()],'--expected',plugin)
                invoke('map',i,macro,'--expected',plugin)
            invoke('save',title)
            for i,(plugin,_,_) in enumerate(chain,1):
                invoke('remove',i,'--expected',plugin)
            invoke('recall',title)
            time.sleep(1.3)
            current=invoke('show')
            for s,(plugin,values,macro) in zip(current['slots'],chain):
                assert s['name']==plugin
                params={p['name']:p for p in s['parameters']}
                assert params[macro]['id']==s['macro']
                for k,v in values.items():
                    assert abs(params[k]['value']-v)<0.001,(title,k,params[k],v)
            print(title,'verified',flush=True)
            assert host.wait(timeout=38)==0
        dest=pack/'Starters'/role
        dest.mkdir(parents=True,exist_ok=True)
        output=dest/(title+'.duetrack')
        shutil.copyfile(local/'presets'/role/output.name,output)
        return output
plans=[
('01 Snare - Parallel Snap','effect',[
 ('Focusrite Red 3 Compressor',{'Blend':.24,'Threshold':.6,'Ratio':.4,'Attack':.01,'AutoRelease':0,'Release':.020512821,'MakeUpGain':.12},'Blend')]),
('02 Waves - SSL Bus','effect',[
 ('SSLEQ Stereo',{'Gain':.50},'Gain'),
 ('SSLComp Stereo',{'Thresh':.35,'Makeup':.25,'Attack':.8,'Ratio':0,'Release':1},'Thresh')]),
('01 Keys - Dusk DX','instrument',[
 ('UVI Player',{'Macro_1':.41,'Macro_2':.04,'Macro_3':0,'Macro_4':0},'Macro_1'),
 ('FreeAMP',{'Drive':.38,'Mix':.14,'Output Gain':.5},'Mix')])]
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as group:
        for f in concurrent.futures.as_completed([group.submit(create,*p) for p in plans if not sys.argv[1:] or sys.argv[1] in p[0]]):
            try:print(f.result())
            except Exception as e:print('Failed:',repr(e),flush=True);raise