#!/usr/bin/env python3
"""Experimental CTC alignment core. Measured frame positions only.
Forced paths exist even for wrong text; scores are NOT calibrated confidence.
Never used by the app until a real-song evaluation and rejection gate pass.
"""
import numpy as np

def align(logits, token_words, blank=0):
    x=np.asarray(logits,dtype=np.float32)
    if x.ndim!=2 or not (1<=x.shape[0]<=5000 and 2<=x.shape[1]<=4096) or not np.isfinite(x).all():
        return None
    if not token_words or any(not w for w in token_words):
        return None
    # Caller supplies a separate delimiter as a token group when applicable.
    target=[int(k) for word in token_words for k in word]
    t,v=x.shape
    if not (0<=blank<v) or any(k==blank or k<0 or k>=v for k in target):
        return None
    if len(target)+sum(a==b for a,b in zip(target,target[1:]))>t or t*(2*len(target)+1)>12_000_000:
        return None
    x=x-x.max(axis=1,keepdims=True)
    lp=x-np.log(np.exp(x).sum(axis=1,keepdims=True))
    states=np.full(2*len(target)+1,blank,dtype=np.int32)
    states[1::2]=target
    n=len(states)
    skip=np.zeros(n,dtype=bool)
    skip[2:]=(states[2:]!=blank)&(states[2:]!=states[:-2])
    prev=np.full(n,-np.inf,dtype=np.float32)
    prev[0]=lp[0,blank]
    prev[1]=lp[0,states[1]]
    trace=np.zeros((t,n),dtype=np.uint8)
    for i in range(1,t):
        step=np.full(n,-np.inf,dtype=np.float32);step[1:]=prev[:-1]
        jump=np.full(n,-np.inf,dtype=np.float32);jump[2:]=prev[:-2];jump[~skip]=-np.inf
        # Tie-breaking deterministic. No skipped required characters.
        take=np.stack((prev,step,jump)).argmax(axis=0)
        trace[i]=take
        prev=np.maximum(np.maximum(prev,step),jump)+lp[i,states]
    end=n-1 if prev[-1]>=prev[-2] else n-2
    if not np.isfinite(prev[end]):return None
    path=np.empty(t,dtype=np.int32);path[-1]=end
    for i in range(t-1,0,-1):path[i-1]=path[i]-trace[i,path[i]]
    if path[0] not in (0,1):return None
    peaks=[];bounds=[]
    for j,k in enumerate(target):
        frames=np.flatnonzero(path==2*j+1)
        if not len(frames):return None
        bounds.append((int(frames[0]),int(frames[-1])+1))
        peaks.append(float(np.max(lp[frames,k])))
    groups=[];i=0
    for word in token_words:
        stop=i+len(word)
        groups.append(dict(startFrame=bounds[i][0],endFrame=bounds[stop-1][1],
                           tokenSupport=float(np.exp(np.mean(peaks[i:stop])))))
        i=stop
    return dict(groups=groups,tokenSupport=float(np.exp(np.mean(peaks))),
                pathLogProbabilityPerFrame=float(prev[end]/t))

def selftest():
    def fixture(seq,v=6):
        x=np.full((len(seq),v),-9,dtype=np.float32)
        x[np.arange(len(seq)),seq]=9
        return x
    # Same symbol twice requires an intervening blank.
    x=fixture([0,1,1,0,1,0,2,2,0,3,0])
    r=align(x,[[1,1],[2,3]])
    assert r and [g["startFrame"] for g in r["groups"]]==[1,6]
    assert [g["endFrame"] for g in r["groups"]]==[5,10]
    assert r["tokenSupport"]>.99
    wrong=align(x,[[4,4],[5,4]])
    assert wrong and wrong["tokenSupport"]<.01
    assert align(fixture([1,1]),[[1,1]]) is None
    assert align(x,[[0]]) is None and align(x,[[6]]) is None
    assert align(x,[[]]) is None and align(np.full((3,4),np.nan),[[1]]) is None
    # Negative reference is deliberately still alignable; do not treat path existence as evidence.
    rng=np.random.default_rng(116)
    for _ in range(1000):
        seq=rng.integers(1,6,size=int(rng.integers(1,30))).tolist()
        frames=[0]; expected=[]
        for k in seq:
            frames.extend([0]*int(rng.integers(1,4)))
            expected.append(len(frames))
            frames.extend([k]*int(rng.integers(1,5)))
        frames.extend([0]*3)
        got=align(fixture(frames),[[k] for k in seq])
        assert got and [g["startFrame"] for g in got["groups"]]==expected
        assert got["tokenSupport"]>.99
    print("PASS: 1000 generated acoustic-frame paths, repeated tokens, invalid bounds and wrong-text control")
if __name__=="__main__":selftest()
