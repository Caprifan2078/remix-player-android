#!/usr/bin/env python3
"""Pinned FLEURS human speech test, independent of synthetic fixtures.
Diagnostic only: no singing claim, no audio/transcript redistribution.
"""
import argparse, hashlib, json, pathlib, re, subprocess, tempfile, time, unicodedata, wave
import music_benchmark as music

DATASET_REV="3ff587b532847f3a7f6a2bf92def77021516f133"
DATASET_URL=f"https://huggingface.co/datasets/rasgaard/fleurs_test/resolve/{DATASET_REV}/ru_ru/train-00000-of-00001.parquet"
DATASET_SHA="2ce22653bcb2be985522ea6ab70df3cfe7d64037166d3f779dc76abd8d0574d4"
DATASET_BYTES=127305785
GIGA_REV="0424d62637b37d8b7b1eb0f75a04d78dec55fdcc"
GIGA_BASE="https://huggingface.co/csukuangfj/sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16/resolve/"+GIGA_REV+"/"
GIGA_PINS={
 "encoder.int8.onnx":"0ec54e5f130a91c0f228d21795ede10b31c992a1f73e45dcd827e843a71a9b50",
 "decoder.onnx":"5d1cfef155d8e07f213bd2f3229b5f6c5c29355c7fa5c1b9eb62cb1925725254",
 "joiner.onnx":"fd1d02f45c2ad3d6b67cc149811ad794ab4b020ed49a0a9e2790a8619d1cddd8",
 "tokens.txt":"17cc514451bcceac9c280068c71502f8448f99e9fb1456b8d0761651fd0392f2",
}
CONDITIONS=("plain","speed_pitch_135","pink_noise")
def norm(s):
    return re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold().replace("ё","е"),re.UNICODE)
def select(rows,n=12):
    # Fixed deterministic subset; no decoder output involved.
    candidates=[]
    for i,r in enumerate(rows):
        audio=r["audio"];duration=float(r["duration"])
        ref=norm(r["transcription"])
        if 4<=duration<=18 and 5<=len(ref)<=55 and isinstance(audio,dict) and audio.get("bytes"):
            ident=str(r["id"])
            rank=hashlib.sha256(("qa113-fleurs-"+ident+":"+str(i)).encode()).hexdigest()
            candidates.append((rank,i,ident,r,ref))
    out=[];seen=set()
    for _,i,ident,r,ref in sorted(candidates):
        if tuple(ref) in seen:continue
        seen.add(tuple(ref));out.append((i,ident,r,ref))
        if len(out)==n:break
    if len(out)!=n:raise ValueError("Insufficient independent samples")
    return out
def prepare(source,dest,condition):
    base=["ffmpeg","-nostdin","-y","-v","error","-i",str(source)]
    if condition=="pink_noise":
        args=["-f","lavfi","-i","anoisesrc=color=pink:amplitude=0.035:seed=74","-filter_complex","[0:a][1:a]amix=inputs=2:duration=first:normalize=0"]
    elif condition=="speed_pitch_135":
        args=["-af","aresample=16000,asetrate=21600,aresample=16000"]
    else:args=[]
    subprocess.run(base+args+["-ac","1","-ar","16000","-c:a","pcm_s16le",str(dest)],check=True,timeout=60)
    with wave.open(str(dest),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000):raise ValueError("Bad PCM")
        sec=w.getnframes()/16000
        if not 0<sec<=25:raise ValueError("Bad sample duration")
    return sec
def selftest():
    assert norm("Ёлка, МИР!") == ["елка","мир"]
    assert music.distance(norm("один два"),norm("один три"))==1
    rows=[dict(id=str(i),duration=5,audio={"bytes":b"x"},transcription=f"это обычный тест номер {i}") for i in range(20)]
    assert [r[0] for r in select(rows)]==[r[0] for r in select(rows)]
    assert len({r[1] for r in select(rows)})==12
    print("PASS deterministic held-out sample selection and WER normalization")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--model",choices=("gigaam-v3-rnnt","large-v3-turbo-q5_0"))
    p.add_argument("--cli",type=pathlib.Path)
    p.add_argument("--output",type=pathlib.Path)
    a=p.parse_args();selftest()
    if a.self_test:return
    if not a.model or not a.output or (a.model!="gigaam-v3-rnnt" and not a.cli):p.error("model/output and Whisper CLI required")
    import pyarrow.parquet as pq
    with tempfile.TemporaryDirectory() as temp:
        root=pathlib.Path(temp);data=root/"fleurs.parquet"
        music.fetch(DATASET_URL,data,DATASET_BYTES)
        if data.stat().st_size!=DATASET_BYTES or music.digest(data)!=DATASET_SHA:raise ValueError("Dataset pin mismatch")
        rows=pq.read_table(data,columns=["id","audio","duration","transcription"]).to_pylist()
        if len(rows)!=350:raise ValueError("Unexpected dataset row count")
        selected=select(rows);records=[]
        if a.model=="gigaam-v3-rnnt":
            import numpy as np
            import sherpa_onnx
            for name,sha in GIGA_PINS.items():
                dest=root/name;music.fetch(GIGA_BASE+name,dest,240000000)
                if music.digest(dest)!=sha:raise ValueError("Model pin mismatch: "+name)
            rec=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(root/"encoder.int8.onnx"),decoder=str(root/"decoder.onnx"),joiner=str(root/"joiner.onnx"),tokens=str(root/"tokens.txt"),model_type="nemo_transducer",sample_rate=16000,feature_dim=64,num_threads=2,provider="cpu",decoding_method="greedy_search")
            pins=GIGA_PINS
            def decode(clip):
                with wave.open(str(clip),"rb") as w:x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
                stream=rec.create_stream();stream.accept_waveform(16000,x);rec.decode_stream(stream)
                return stream.result.text
        else:
            rev,size,sha=music.MODELS[a.model];weights=root/"whisper.bin"
            music.fetch("https://huggingface.co/ggerganov/whisper.cpp/resolve/"+rev+"/ggml-"+a.model+".bin",weights,size)
            if weights.stat().st_size!=size or music.digest(weights)!=sha:raise ValueError("Model pin mismatch")
            pins={"whisper.bin":sha}
            def decode(clip):
                out=root/"decode";out.with_suffix(".txt").unlink(missing_ok=True)
                subprocess.run([str(a.cli.resolve()),"-m",str(weights),"-f",str(clip),"-l","ru","-t","4","-ng","-otxt","-of",str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=240)
                return out.with_suffix(".txt").read_text(encoding="utf-8")
        for idx,ident,row,ref in selected:
            source=root/"source.audio";source.write_bytes(row["audio"]["bytes"])
            for condition in CONDITIONS:
                clip=root/"clip.wav";sec=prepare(source,clip,condition)
                start=time.monotonic();text=decode(clip);elapsed=time.monotonic()-start
                edits=music.distance(ref,norm(text))
                result=dict(row=idx,id=ident,condition=condition,audioSha256=music.digest(clip),words=len(ref),edits=edits,wer=edits/len(ref),seconds=sec,rtf=elapsed/sec)
                records.append(result);print(json.dumps(result),flush=True)
        assert len(records)==36
        wer={c:sum(r["edits"] for r in records if r["condition"]==c)/sum(r["words"] for r in records if r["condition"]==c) for c in CONDITIONS}
        report=dict(model=a.model,modelPins=pins,source=DATASET_URL,sourceSha256=DATASET_SHA,license="CC BY 4.0, Google FLEURS via rasgaard/fleurs_test",scope="12 deterministic natural human Russian speech clips, not singing",results=records,wer=wer)
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2))
        print("AGGREGATE HUMAN SPEECH WER "+json.dumps(wer),flush=True)
if __name__=="__main__":main()
