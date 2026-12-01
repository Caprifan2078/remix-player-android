#!/usr/bin/env python3
"""Isolated QA81 CPU diagnostic: pinned ONNX candidates, no APK changes."""
import argparse, hashlib, json, math, pathlib, re, resource, subprocess, tempfile, time, wave
import numpy as np

# Publisher model revisions and independent ONNX SHA-256 pins.
MODELS = {
    "zipformer-ru-int8": {
        "repo": "csukuangfj/sherpa-onnx-zipformer-ru-int8-2025-04-20",
        "revision": "641de8d322c05b9087ad2927ccda4bda3cccc159",
        "type": "", "dim": 80, "joiner": "joiner.int8.onnx",
        "hashes": {
            "encoder.int8.onnx": "eb6c12fbad810d5bc3e427802e604604c69b5943a91feebc43424dd09d9ec407",
            "decoder.onnx": "dcbe1ffa0211e77ca6d3a80164df13fbda3ec00e47d12b9f449f89572df12136",
            "joiner.int8.onnx": "93f2e1d12b78d53e7802f1606488c14bb3d764b15fadf5ef6c022f6ba1fa40f7",
        },
    },
    "gigaam-v3-rnnt": {
        "repo": "csukuangfj/sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16",
        "revision": "0424d62637b37d8b7b1eb0f75a04d78dec55fdcc",
        "type": "nemo_transducer", "dim": 64, "joiner": "joiner.onnx",
        "hashes": {
            "encoder.int8.onnx": "0ec54e5f130a91c0f228d21795ede10b31c992a1f73e45dcd827e843a71a9b50",
            "decoder.onnx": "5d1cfef155d8e07f213bd2f3229b5f6c5c29355c7fa5c1b9eb62cb1925725254",
            "joiner.onnx": "fd1d02f45c2ad3d6b67cc149811ad794ab4b020ed49a0a9e2790a8619d1cddd8",
        },
    },
}
# Four established QA80 fixtures and four new phrases. No reference passed to recognizer.
CASES = (
    ("primary", "Музыка играет. Послушай песню сегодня. Это тест.", 135, 50),
    ("holdout", "Утром за окном светит солнце. Мы идём гулять в парк.", 150, 42),
    ("validation-a", "Вечером друзья встретились возле дома и долго разговаривали.", 120, 55),
    ("validation-b", "На станции объявили прибытие поезда с большим опозданием.", 165, 38),
    ("new-a", "В маленьком кафе звучала тихая мелодия старого рояля.", 145, 52),
    ("new-b", "После дождя на улицах остались большие лужи.", 155, 40),
    ("new-c", "Путешественники остановились возле реки и зажгли фонари.", 130, 58),
    ("new-d", "Завтра мы запишем новую композицию в домашней студии.", 175, 45),
)
CONDITIONS = ("clean", "quiet", "noise10db", "backing5db", "echo")
RATE = 16000
def words(s):
    return re.findall(r"[^\W\d_]+", s.lower(), re.UNICODE)
def edits(a, b):
    p = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]
def sha_file(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()
def git_blob(data):
    return hashlib.sha1(("blob %d\0"%len(data)).encode()+data).hexdigest()
def fetch(url, path, limit):
    subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2",
                    "--max-time","300","--proto","=https","--proto-redir","=https",
                    "--max-filesize",str(limit),"-o",str(path),url],check=True)
    if not 0<path.stat().st_size<=limit:
        raise ValueError("Invalid downloaded file size")
def stage(model, root):
    root.mkdir(parents=True,exist_ok=True)
    prefix="https://huggingface.co/"+model["repo"]
    hashes={}
    for name,pin in model["hashes"].items():
        p=root/name
        fetch(prefix+"/resolve/"+model["revision"]+"/"+name,p,300_000_000)
        if sha_file(p)!=pin:
            raise ValueError("Publisher SHA256 mismatch: "+name)
        hashes[name]=pin
    # Small Git-backed vocabulary: verify object identity against pinned revision's tree.
    meta=root/"tree.json"
    fetch("https://huggingface.co/api/models/"+model["repo"]+"/tree/"+model["revision"],meta,1_000_000)
    entries=json.loads(meta.read_text())
    token=next(x for x in entries if x["path"]=="tokens.txt" and x["type"]=="file")
    p=root/"tokens.txt"
    fetch(prefix+"/resolve/"+model["revision"]+"/tokens.txt",p,100_000)
    if p.stat().st_size!=token["size"] or git_blob(p.read_bytes())!=token["oid"]:
        raise ValueError("Vocabulary Git object mismatch")
    hashes["tokens.txt"]=sha_file(p)
    return hashes

def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x,dtype=np.float64)**2)))
def accompaniment(n):
    t=np.arange(n,dtype=np.float64)/RATE
    # Artificial backing signal, not real singing or copyrighted recordings.
    return (np.sin(2*np.pi*110*t)+.6*np.sin(2*np.pi*165*t)+.4*np.sin(2*np.pi*220*t))*(.5+.5*np.sin(2*np.pi*2*t)**2)
def mix_at_snr(x, background, db):
    return x+background*(rms(x)/(max(rms(background),1e-12)*10**(db/20)))
def transform(x, mode, seed):
    if mode=="clean": y=x.copy()
    elif mode=="quiet": y=x*0.1
    elif mode=="noise10db":
        y=mix_at_snr(x,np.random.default_rng(seed).standard_normal(len(x)),10)
    elif mode=="backing5db": y=mix_at_snr(x,accompaniment(len(x)),5)
    elif mode=="echo":
        y=x.copy()
        for delay,gain in ((640,.25),(1920,.14)):
            if delay<len(x): y[delay:]+=x[:-delay]*gain
    else: raise ValueError("Unknown condition")
    peak=float(np.max(np.abs(y)))
    if peak>.98: y=y*(.98/peak)
    return np.asarray(y,dtype=np.float32)
def load_wave(path):
    with wave.open(str(path),"rb") as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(RATE,1,2):
            raise ValueError("Expected 16 kHz mono PCM16")
        if not 0<w.getnframes()<=RATE*30: raise ValueError("Invalid duration")
        return np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
def fixture_set(root):
    root.mkdir(parents=True,exist_ok=True)
    for i,(name,ref,speed,pitch) in enumerate(CASES):
        raw=root/(name+".wav"); resampled=root/(name+"-16k.wav")
        subprocess.run(["espeak-ng","-v","ru","-s",str(speed),"-p",str(pitch),"-w",str(raw),ref],check=True)
        subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-i",str(raw),"-ac","1","-ar",str(RATE),"-c:a","pcm_s16le",str(resampled)],check=True)
        x=load_wave(resampled)
        for condition in CONDITIONS:
            yield name,ref,condition,transform(x,condition,8100+i)
    n=RATE*4
    yield "silence","","negative",np.zeros(n,np.float32)
    yield "noise-only","","negative",(.025*np.random.default_rng(8150).standard_normal(n)).astype(np.float32)
    yield "backing-only","","negative",(.1*accompaniment(n)).astype(np.float32)
def score(ref,text):
    a,b=words(ref),words(text)
    e=edits(a,b)
    return dict(words=len(a),edits=e,wer=e/len(a) if a else None)
def summarize(rows):
    by={(r["fixture"],r["condition"]):r for r in rows}
    expected={(c[0],m) for c in CASES for m in CONDITIONS}|{(n,"negative") for n in ("silence","noise-only","backing-only")}
    if len(rows)!=len(expected) or set(by)!=expected: raise ValueError("Missing or repeated fixture")
    def group(rs):
        return sum(r["edits"] for r in rs)/sum(r["words"] for r in rs)
    clean=[r for r in rows if r["condition"]=="clean"]
    new=[r for r in clean if r["fixture"].startswith("new-")]
    negatives=[r for r in rows if r["condition"]=="negative"]
    return {
        "primary_edits":by[("primary","clean")]["edits"],
        "clean_wer":group(clean),
        "new_clean_wer":group(new),
        "wer_by_condition":{m:group([r for r in rows if r["condition"]==m]) for m in CONDITIONS},
        "negative_insertions":sum(r["edits"] for r in negatives),
        # Diagnostic eligibility only. No automatic APK integration or threshold weakening.
        "eligible_for_android_trial":by[("primary","clean")]["edits"]<=3 and group(new)<=.30 and not any(r["edits"] for r in negatives),
    }
def self_test():
    assert score("Музыка играет","МУЗЫКА, играет!")["edits"]==0
    assert score("a b c","a c")["edits"]==1
    assert score("","галлюцинация")=={"words":0,"edits":1,"wer":None}
    assert [len(words(c[1])) for c in CASES[:4]]==[7,10,8,8]
    x=(.1*np.sin(np.arange(RATE*2)*.07)).astype(np.float32)
    assert np.array_equal(transform(x,"clean",9),x)
    assert abs(rms(transform(x,"quiet",9))/rms(x)-.1)<1e-6
    for m in CONDITIONS:
        y=transform(x,m,9)
        assert len(y)==len(x) and np.isfinite(y).all() and np.max(np.abs(y))<=.980001
        assert np.array_equal(y,transform(x,m,9))
    for m,db in (("noise10db",10),("backing5db",5)):
        assert abs(20*math.log10(rms(x)/rms(transform(x,m,9)-x))-db)<.001
    rows=[dict(fixture=n,condition=m,**score(ref,ref)) for n,ref,_,_ in CASES for m in CONDITIONS]
    rows.extend(dict(fixture=n,condition="negative",**score("","")) for n in ("silence","noise-only","backing-only"))
    assert summarize(rows)["eligible_for_android_trial"]
    assert not summarize(rows[:-1]+[dict(fixture="backing-only",condition="negative",**score("","ложный текст"))])["eligible_for_android_trial"]
    try: summarize(rows[:-1])
    except ValueError: pass
    else: raise AssertionError("Missing case accepted")
    print("PASS: strict WER, 43 fixture identities, deterministic transforms, actual SNR and negative control gate")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--output",type=pathlib.Path)
    args=p.parse_args()
    self_test()
    if args.self_test: return
    if not args.model or not args.output: p.error("model and output required")
    import sherpa_onnx
    model=MODELS[args.model]
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        weights=root/"weights"
        hashes=stage(model,weights)
        start=time.perf_counter()
        rec=sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(weights/"encoder.int8.onnx"),decoder=str(weights/"decoder.onnx"),
            joiner=str(weights/model["joiner"]),tokens=str(weights/"tokens.txt"),
            model_type=model["type"],feature_dim=model["dim"],sample_rate=RATE,
            decoding_method="greedy_search",num_threads=2,provider="cpu")
        load_ms=round((time.perf_counter()-start)*1000)
        rows=[]
        for name,ref,condition,x in fixture_set(root/"fixtures"):
            start=time.perf_counter()
            stream=rec.create_stream()
            stream.accept_waveform(RATE,x)
            rec.decode_stream(stream)
            elapsed=time.perf_counter()-start
            text=stream.result.text
            if not isinstance(text,str): raise ValueError("Invalid recognition result")
            row=dict(fixture=name,condition=condition,transcript=text,**score(ref,text),
                     audioSha256=hashlib.sha256(x.astype("<f4").tobytes()).hexdigest(),
                     inferenceMs=round(elapsed*1000),rtf=elapsed/(len(x)/RATE),
                     hostPeakRssKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            rows.append(row)
            print(json.dumps(row,ensure_ascii=False),flush=True)
        report=dict(model=args.model,revision=model["revision"],runtime="host CPU, not Android",
                    modelBytes=sum((weights/n).stat().st_size for n in hashes),
                    hashes=hashes,loadMs=load_ms,experiments=rows,summary=summarize(rows),productionChanged=False)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report["summary"],ensure_ascii=False))
if __name__=="__main__": main()
