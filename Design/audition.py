"""Single key listening tests for patches under development."""
from listen import *
from craft import write,fades,sec
from patch import Candidate
from scipy.io import wavfile
def join(cuts,title,target=-16.,gap=.141):
    rows=[]
    for cut in cuts:
        x=np.array(cut,dtype='d')
        x=fades(x,0,min(.098,x.shape[-1]/SR*.16))
        g=min(amp(target-check(x)['loud']),.84/max(peak(x),1.e-10))
        rows.append(np.pad(x*g,((0,0),(0,sec(gap)))))
    write(QA/(title+'.wav'),np.hstack(rows))
def preview(items,title='try',wheel=0,soft=False,focus=True,hold=1.36,tail=.65):
    tasks=[]
    for j,c in enumerate(items):
        p=local(c.patch(),TEMP/'SourceKit')
        tasks.append((f'a{j:04d}',p,note(c.focus if focus else 60,58 if soft else 108,hold,tail,wheel)))
    out=run(tasks,TEMP/title,title,threads=2,chunk=12)
    cuts=[]
    for c,(name,_,ev)in zip(items,tasks):
        x=audio(out/name);q=check(x)
        print(c.title,'peak %.1f loud %.1f mono %.2f L-R %.2f'%(q['peak'],q['loud'],q['mono'],q['balance']))
        cuts.append(x)
    join(cuts,title)
if __name__=='__main__':
    from showcase import pinned
    preview(pinned(),'picks-demo',hold=1.14,tail=.46)
