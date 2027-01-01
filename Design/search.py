"""Print an audition deck on one standard key for direct comparison."""
from gesture import decks,make
from showcase import featured
from listen import analyze_set
from render import *
import argparse

def collect(n):
    candidates=featured()+[make(*args) for args in decks(n)]
    return {f'x{i:05d}':c.record()for i,c in enumerate(candidates)}

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--count',type=int,default=152)
    cli.add_argument('--threads',type=int,default=4)
    cli.add_argument('--resume',action='store_true')
    args=cli.parse_args()
    db=collect(args.count)
    index=QA/'deck.json'
    reuse=args.resume and index.exists() and read(index)==json.loads(json.dumps(db))
    save(index,db)
    print('deck',len(db),'resume',reuse,flush=True)
    jobs=[(id_,local(pack['patch'],TEMP/'SourceKit'),standard())for id_,pack in db.items()]
    run(jobs,TEMP/'deck','deck',skip=reuse,threads=args.threads)
    analyze_set(TEMP/'deck',list(db),'deck',workers=args.threads)

if __name__=='__main__':main()
