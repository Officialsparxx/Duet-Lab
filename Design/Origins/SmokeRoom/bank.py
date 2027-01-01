"""Deterministic multisample build. A zone is a take at a pitch, velocity band, and round-robin index."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter
from craft import *
from importlib import import_module

def task(args):
    folder,module,name,k,vel,rr,weight,settings=args
    x,opts=getattr(import_module(module),'zone')(k,weight,rr,**settings)
    assert peak(x)>.07 and np.isfinite(x).all(),(name,k,weight,rr)
    return record(folder,name,k,vel,rr,x,**opts)
def build(module,folder,name,keys,vels,nrr,**settings):
    start=perf_counter()
    tasks=[(folder,module,name,k,(lo,hi),i,touch,settings) for k in keys for lo,hi,touch in vels for i in range(nrr)]
    zones=[]
    with ProcessPoolExecutor(max_workers=min(len(tasks),5)) as ex:
        for i,z in enumerate(ex.map(task,tasks)):
            zones.append(z)
            if i%12==0 or len(zones)==len(tasks):
                print(name,'wrote',len(zones),'/',len(tasks),'elapsed %.1fs'%(perf_counter()-start),flush=True)
    mp=mapping(folder,name,zones)
    return mp
if __name__=='__main__':
    for mod in sys.argv[1:]:
        if mod not in {'hiss','under_bank','witness_bank','cameo_bank','gloam_bank',
                       'patina','wire_bank','latch_bank'}:
            raise SystemExit(f'Unknown Smoke Room recipe {mod}')
        getattr(import_module(mod),'publish')()
