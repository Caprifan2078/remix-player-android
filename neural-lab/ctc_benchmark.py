#!/usr/bin/env python3
"""Independent CPU diagnostic: actual song onsets (EN), actual human speech (RU).
No model, audio, transcript, or subtitle redistribution; metrics only.
"""
import argparse,csv,hashlib,json,pathlib,re,subprocess,tempfile,time,urllib.request,wave
from urllib.parse import quote
import numpy as np
import ctc_alignment as ctc
import music_benchmark as music
import natural_russian as ru

MODELS={
 "en":("onnx-community/wav2vec2-base-960h-ONNX","729c1a6730fb549c20a1c73a3d3f96f11020225e"),
 "ru":("onnx-community/wav2vec2-large-xlsr-53-russian-ONNX","df5ba1d9e0f9a34c44eec437b441f4ae43c842eb"),
}
def registry_files(lang,root):
    repo,rev=MODELS[lang]
    # Immutable revision, verify every downloaded file against its registry metadata.
    endpoint=f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
    with urllib.request.urlopen(endpoint,timeout=45) as r:
        meta=json.loads(r.read(2_000_000))
    if meta["sha"]!=rev:raise ValueError("Registry revision mismatch")
    if meta.get("cardData",{}).get("license")!="apache-2.0":raise ValueError("Model license not verified")
    records={x["rfilename"]:x for x in meta["siblings"]};pins={}
    for name in ("config.json","vocab.json","onnx/model_quantized.onnx"):
        record=records[name];size=record["size"]
        if not 0<size<=450_000_000:raise ValueError("Model file size out of bounds")
        dest=root/pathlib.Path(name).name
        music.fetch(f"https://huggingface.co/{repo}/resolve/{rev}/{name}",dest,size)
        if dest.stat().st_size!=size:raise ValueError("Size mismatch")
        sha=music.digest(dest)
        if record.get("lfs"):
            if sha!=record["lfs"]["sha256"]:raise ValueError("LFS SHA mismatch")
        else:
            data=dest.read_bytes()
            if hashlib.sha1(("blob %d\0"%size).encode()+data).hexdigest()!=record["blobId"]:raise ValueError("Git blob mismatch")
        pins[name]=sha
    return pins
def normalize(word):
    # Preserve apostrophes inside words, normalize Cyrillic case/yo.
    return re.sub(r"[^\w']","",word.casefold().replace("ё","е"),flags=re.UNICODE)
def groups(words,vocab):
    delim=vocab.get("|")
    if delim is None:raise ValueError("Missing CTC word delimiter")
    out=[];indices=[]
    for w in words:
        normalized=normalize(w)
        if not normalized:raise ValueError("Empty reference token")
        if out:out.append([delim])
        indices.append(len(out));ids=[]
        for ch in normalized:
            k=next((vocab[c] for c in (ch,ch.upper()) if c in vocab),None)
            if k is None:raise ValueError("Unsupported reference character")
            ids.append(k)
        out.append(ids)
    return out,indices
def session(root):
    import onnxruntime as ort
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
    return ort.InferenceSession(str(root/"model_quantized.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
def emission(sess,clip):
    with wave.open(str(clip),"rb") as w:
        assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(16000,1,2)
        x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
    if len(x)<400 or len(x)>480000:raise ValueError("Clip outside bounded duration")
    x=(x-x.mean())/np.sqrt(x.var()+1e-7)
    values={}
    for inp in sess.get_inputs():
        if inp.name=="input_values":values[inp.name]=x[None,:]
        elif inp.name=="attention_mask":values[inp.name]=np.ones((1,len(x)),dtype=np.int64)
        else:raise ValueError("Unexpected ONNX input")
    start=time.monotonic();y=sess.run(None,values)[0][0];elapsed=time.monotonic()-start
    # Wav2Vec2 convolution receptive field 400 samples and stride 320.
    expected=1+(len(x)-400)//320
    if y.ndim!=2 or y.shape[0]!=expected:raise ValueError("Unexpected frame grid")
    return y,elapsed,len(x)/16000
def score(logits,words,vocab,blank):
    g,idx=groups(words,vocab)
    r=ctc.align(logits,g,blank)
    if r is None:return None
    r["wordGroups"]=[r["groups"][i] for i in idx];del r["groups"]
    return r
def evaluate(sess,clip,words,vocab,blank,gold=None):
    logits,elapsed,sec=emission(sess,clip)
    right=score(logits,words,vocab,blank)
    reversed_words=list(reversed(words))
    if reversed_words==words:raise ValueError("Degenerate negative control")
    wrong=score(logits,reversed_words,vocab,blank)
    result=dict(audioSha256=music.digest(clip),words=len(words),seconds=sec,rtf=elapsed/sec,
                correctSupport=right["tokenSupport"] if right else None,
                wrongSupport=wrong["tokenSupport"] if wrong else None,
                correctPath=right["pathLogProbabilityPerFrame"] if right else None,
                wrongPath=wrong["pathLogProbabilityPerFrame"] if wrong else None)
    if gold is not None and right:
        # Frame center convention is explicit; compare against human annotated word starts.
        predicted=[(g["startFrame"]*320+199.5)/16000 for g in right["wordGroups"]]
        errors=np.abs(np.array(predicted)-np.array(gold))
        result.update(maeMs=float(errors.mean()*1000),medianMs=float(np.median(errors)*1000),
                      within300ms=float((errors<=.3).mean()),within500ms=float((errors<=.5).mean()))
    return result
def english(root,sess,vocab,blank):
    lang,name,license=music.TRACKS[0];assert lang=="en"
    indexfile=root/"index.csv";music.fetch(music.BASE+"JamendoLyrics.csv",indexfile,200000)
    meta={r["Filepath"]:r for r in csv.DictReader(indexfile.open(encoding="utf-8"))}[name+".mp3"]
    if meta["LicenseType"]!=license:raise ValueError("License changed")
    size,blob=music.AUDIO_PINS[name]
    source=root/"song.mp3";music.fetch("https://raw.githubusercontent.com/f90/jamendolyrics/"+music.AUDIO_REV+"/mp3/"+quote(name+".mp3"),source,size)
    data=source.read_bytes()
    if len(data)!=size or hashlib.sha1(("blob %d\0"%size).encode()+data).hexdigest()!=blob:raise ValueError("Song pin mismatch")
    csvfile=root/"words.csv";textfile=root/"words.txt"
    music.fetch(music.BASE+quote("annotations/words/"+name+".csv",safe="/"),csvfile,100000)
    music.fetch(music.BASE+quote("lyrics/"+name+".words.txt",safe="/"),textfile,100000)
    rows=list(csv.DictReader(csvfile.open(encoding="utf-8")));words=textfile.read_text(encoding="utf-8").split()
    if len(rows)!=len(words):raise ValueError("Annotation mismatch")
    left,right,_=music.clip_window(rows,words)
    count=sum(float(r["word_end"])<=right+1e-5 for r in rows)
    # Exact annotation indices; no generated time labels.
    raw=words[:count];gold=[float(r["word_start"])-left for r in rows[:count]]
    if not 12<=count<=200 or len(gold)!=count:raise ValueError("Invalid reference clip")
    orig=root/"original.wav"
    subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-ss",str(left),"-i",str(source),"-t",str(right-left),"-ac","1","-ar","16000","-c:a","pcm_s16le",str(orig)],check=True,timeout=60)
    for condition,(af,ratio) in music.CONDITIONS.items():
        clip=root/"clip.wav"
        subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-i",str(orig),"-af",af,"-ac","1","-ar","16000","-c:a","pcm_s16le",str(clip)],check=True,timeout=60)
        yield dict(track=name,artist=meta["Artist"],source=meta["URL"],license=license,condition=condition,
                   **evaluate(sess,clip,raw,vocab,blank,[x/ratio for x in gold]))
def russian(root,sess,vocab,blank):
    import pyarrow.parquet as pq
    data=root/"fleurs.parquet";music.fetch(ru.DATASET_URL,data,ru.DATASET_BYTES)
    if data.stat().st_size!=ru.DATASET_BYTES or music.digest(data)!=ru.DATASET_SHA:raise ValueError("Dataset pin mismatch")
    selected=ru.select(pq.read_table(data,columns=["id","audio","duration","transcription"]).to_pylist())
    for i,ident,row,words in selected:
        # FLEURS has text references, not gold word boundaries.
        # Reject unsupported characters explicitly rather than silently deleting them.
        try:groups(words,vocab)
        except ValueError:
            yield dict(row=i,id=ident,unsupported=True);continue
        source=root/"source.audio";source.write_bytes(row["audio"]["bytes"])
        for condition in ru.CONDITIONS:
            clip=root/"clip.wav";ru.prepare(source,clip,condition)
            yield dict(row=i,id=ident,condition=condition,**evaluate(sess,clip,words,vocab,blank))
def main():
    p=argparse.ArgumentParser();p.add_argument("--lang",choices=MODELS,required=True);p.add_argument("--output",type=pathlib.Path,required=True);a=p.parse_args()
    ctc.selftest()
    with tempfile.TemporaryDirectory() as temp:
        root=pathlib.Path(temp);pins=registry_files(a.lang,root)
        config=json.loads((root/"config.json").read_text());vocab=json.loads((root/"vocab.json").read_text())
        if config["conv_stride"]!=[5,2,2,2,2,2,2] or config["conv_kernel"]!=[10,3,3,3,3,2,2]:raise ValueError("Unexpected acoustic geometry")
        blank=config["pad_token_id"]
        sess=session(root);results=[]
        for row in (english if a.lang=="en" else russian)(root,sess,vocab,blank):
            results.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(dict(language=a.lang,model=MODELS[a.lang],sha256=pins,
            scope="EN: one annotated song, 3 conditions; RU: 12 human speech clips, no word-boundary labels; diagnostic only",
            results=results,productionChanged=False),indent=2,ensure_ascii=False))
if __name__=="__main__":main()
