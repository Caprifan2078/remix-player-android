#!/usr/bin/env python3
"""Isolated CPU comparison; never installs a model into the Android app.
Use only locally staged, license-reviewed weights with explicit SHA256 pins.
"""
import argparse, hashlib, json, math, pathlib, re, resource, time, wave

CASES = {
    "qa-whisper-ru": "Музыка играет. Послушай песню сегодня. Это тест.",
    "qa-whisper-ru-holdout": "Утром за окном светит солнце. Мы идём гулять в парк.",
    "qa-whisper-ru-validation-a": "Вечером друзья встретились возле дома и долго разговаривали.",
    "qa-whisper-ru-validation-b": "На станции объявили прибытие поезда с большим опозданием.",
}
MODELS = {
    "zipformer-small-ru": ("encoder.int8.onnx", "decoder.onnx", "joiner.int8.onnx", ""),
    "gigaam-v2": ("encoder.int8.onnx", "decoder.onnx", "joiner.onnx", "nemo_transducer"),
    "gigaam-v3-rnnt": ("encoder.int8.onnx", "decoder.onnx", "joiner.onnx", "nemo_transducer"),
}

def words(s):
    return re.findall(r"[^\W\d_]+", s.lower(), re.UNICODE)

def edits(a, b):
    prev = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j]+1, cur[-1]+1, prev[j-1]+(x != y)))
        prev = cur
    return prev[-1]

def score(ref, text):
    a,b=words(ref),words(text)
    n=edits(a,b)
    return {"words":len(a),"edits":n,"wer":n/len(a) if a else None}

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def verify(root, pins, files):
    for name in files:
        p=root/name
        if not p.is_file() or p.is_symlink() or not re.fullmatch(r"[a-f0-9]{64}", pins.get(name,"")) or digest(p)!=pins[name]:
            raise ValueError("Unverified model file: "+name)

def self_test():
    assert score("Музыка играет", "МУЗЫКА, играет!")["wer"]==0
    assert score("a b c", "a c")["edits"]==1
    assert score("a", "a b c")["wer"]==2
    assert score("a b", "")["wer"]==1
    assert score("", "hallucination")["edits"]==1
    assert score("ёж","еж")["edits"]==1
    assert [len(words(s)) for s in CASES.values()]==[7,10,8,8]
    print("PASS metric, insertion, deletion, silence, case, punctuation and fixture word counts")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--feature-dim",type=int,choices=(64,80),help="Diagnostic override; GigaAM v3 expects 64 mel bins")
    p.add_argument("--model-dir",type=pathlib.Path)
    p.add_argument("--sha256-json",type=pathlib.Path)
    p.add_argument("--fixtures",type=pathlib.Path)
    p.add_argument("--output",type=pathlib.Path)
    args=p.parse_args()
    if args.self_test:
        self_test()
        return
    if not all((args.model,args.model_dir,args.sha256_json,args.fixtures,args.output)):
        p.error("model, model-dir, sha256-json, fixtures and output required")
    self_test()
    import numpy as np
    import sherpa_onnx
    enc,dec,join,kind=MODELS[args.model]
    feature_dim=args.feature_dim or (64 if args.model.startswith("gigaam") else 80)
    names=[enc,dec,join,"tokens.txt"]
    pins=json.loads(args.sha256_json.read_text())
    verify(args.model_dir,pins,names)
    start=time.perf_counter()
    rec=sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(args.model_dir/enc), decoder=str(args.model_dir/dec),
        joiner=str(args.model_dir/join), tokens=str(args.model_dir/"tokens.txt"),
        model_type=kind, num_threads=2, provider="cpu", decoding_method="greedy_search",
        sample_rate=16000, feature_dim=feature_dim)
    load_ms=round((time.perf_counter()-start)*1000)
    rows=[]
    for name,ref in list(CASES.items())+[("silence","")]:
        if name=="silence":
            samples=np.zeros(16000*4,dtype=np.float32)
            audio_sha=hashlib.sha256(samples.tobytes()).hexdigest()
        else:
            path=args.fixtures/(name+"-16k.wav")
            audio_sha=digest(path)
            with wave.open(str(path),"rb") as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000):
                    raise ValueError("Expected 16k mono PCM16")
                if not 0<w.getnframes()<=16000*25:
                    raise ValueError("Unexpected duration")
                samples=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
        start=time.perf_counter()
        stream=rec.create_stream()
        stream.accept_waveform(16000,samples)
        rec.decode_stream(stream)
        text=stream.result.text
        elapsed=time.perf_counter()-start
        if not isinstance(text,str):
            raise ValueError("Missing transcript")
        row={"fixture":name,"audioSha256":audio_sha,"text":text,**score(ref,text),
            "inferenceMs":round(elapsed*1000),"rtf":elapsed/(len(samples)/16000),
            "hostPeakRssKiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    summary={"model":args.model,"featureDim":feature_dim,"runtime":"host CPU, not Android","modelHashes":{n:pins[n] for n in names},
        "modelBytes":sum((args.model_dir/n).stat().st_size for n in names),"loadMs":load_ms,
        "developmentWer":sum(x["edits"] for x in rows[:2])/sum(x["words"] for x in rows[:2]),
        "independentWer":sum(x["edits"] for x in rows[2:4])/sum(x["words"] for x in rows[2:4]),
        "silenceHallucination":bool(words(rows[-1]["text"])),"experiments":rows,
        "productionChanged":False}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
