import numpy as np

def transition(t,v,threshold,up,start,end):
    s=v-threshold
    ids=np.flatnonzero(((s[:-1]<0)&(s[1:]>=0) if up else (s[:-1]>0)&(s[1:]<=0)) &
                       (t[:-1]>=start)&(t[1:]<=end))
    if len(ids)!=1:
        raise ValueError(f'expected a single edge between {start} and {end} ns, got {len(ids)}')
    i=ids[0]
    return float(t[i]-s[i]*(t[i+1]-t[i])/(s[i+1]-s[i]))

def slew(t,v,up,start,end):
    crossings=[transition(t,v,th,up,start,end) for th in (0.2,0.8)]
    return abs(crossings[0]-crossings[1])

