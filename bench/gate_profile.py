"""Profile a fixed 2,000-row workload. Exclusive profile times and separate peak allocation."""
import cProfile,csv,io,json,pstats,sys,tracemalloc
from pathlib import Path
from statistics import median
from time import perf_counter
from omniagent import EvidenceVerifier,Table

def profile(n=2000):
    source=[dict(service='cart',build='v'+str(i),latency=str(i+1),unit='ms') for i in range(n)]
    claims=[dict(r,ref='R'+str(i+1)) for i,r in enumerate(source)]
    keys=['service','build']
    expected=[{k:r[k] for k in keys} for r in source]
    buf=io.StringIO(newline='')
    out=csv.DictWriter(buf,fieldnames=source[0])
    out.writeheader()
    out.writerows(source)
    t=Table(buf.getvalue().encode(),'metrics.csv')
    def build():
        return EvidenceVerifier(t,keys=keys,value='latency',unit='unit',expected=expected)
    v=build()
    def once(verifier):
        if not verifier.verify(claims)['allowed']:
            raise AssertionError('valid sample rejected')
    samples={k:[] for k in ('reuse','rebuild')}
    for trial in range(33):
        for key in (['reuse','rebuild'] if trial%2 else ['rebuild','reuse']):
            start=perf_counter()
            once(build() if key=='rebuild' else v)
            if trial>=3:
                samples[key].append(1000*(perf_counter()-start))
    prof=cProfile.Profile()
    prof.runcall(once,v)
    stats=pstats.Stats(prof)
    peak={}
    for k in samples:
        tracemalloc.start()
        once(build() if k=='rebuild' else v)
        peak[k]=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    top=sorted(((round(entry[2]*1000,3),Path(key[0]).name,key[2],entry[1]) for key,entry in stats.stats.items()),reverse=True)
    return dict(n=n,times=samples,median={k:median(x) for k,x in samples.items()},
                p95={k:sorted(x)[28] for k,x in samples.items()},peak_bytes=peak,
                exclusive_ms_file_function_calls=top[:15])
if __name__=='__main__':
    with Path(sys.argv[1]).open('x',encoding='utf8') as f:
        json.dump(profile(),f,indent=2)
