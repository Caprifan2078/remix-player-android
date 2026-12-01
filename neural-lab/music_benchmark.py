#!/usr/bin/env python3
"""Bounded diagnostic on licensed music, no reference passed to decoder, no lyrics in reports."""
import argparse,csv,hashlib,json,math,pathlib,re,subprocess,tempfile,time,unicodedata,wave
from urllib.parse import quote
REV="de188c963fd4539bc769b3feb83582e5a9595e36"
BASE="https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/"+REV+"/"
TRACKS=(
 ("en","Lower_Loveday_-_Is_It_Right_","BY-SA"),
 ("fr","CHRISTMAS_AVEC_TOI_-_imfreshyourepretty","CC BY"),
 ("de","Freifliegen_-_durch.dick.und.duenn","CC BY-SA"),
 ("es","Esencia_-_NandoMalo_","CC BY-SA"),
)
AUDIO_REV="f093b7a74e034deac21eb5ea3fc40769b29c35b0"
AUDIO_PINS={
 "Lower_Loveday_-_Is_It_Right_":(4521984,"100c0881da8838968df29cf9193fcb8b39e5d4ba"),
 "CHRISTMAS_AVEC_TOI_-_imfreshyourepretty":(6289920,"6fd2df47e540d3d477a846542db6b96f3215eab0"),
 "Freifliegen_-_durch.dick.und.duenn":(6141339,"ceb79ac06624ebc114380a21d52e1dcdc97278f0"),
 "Esencia_-_NandoMalo_":(6230528,"775a1c89e54ad2dbba9884b7bd44ec8a2f314802"),
}
MODELS={
 "small-q5_1":("c521a4b02f422512d734391fdf08bb08c0862f68",190085487,"ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"),
 "medium-q5_0":("0b364b566045a405be7225ee1e415a073e04da77",539212467,"19fea4b380c3a618ec4723c3eef2eb785ffba0d0538cf43f8f235e7b3b34220f"),
 "large-v3-turbo-q5_0":("0b364b566045a405be7225ee1e415a073e04da77",574041195,"394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"),
}
CONDITIONS={"original":("anull",1.0),"sped_up":("asetrate=19200,aresample=16000",1.2),"slowed":("asetrate=13600,aresample=16000",.85)}
def fetch(url,p,limit):
    subprocess.run(["curl","-fLsS","--retry","2","--max-time","300","--proto","=https","--proto-redir","=https","--max-filesize",str(limit),"-o",str(p),url],check=True)
    if not 0<p.stat().st_size<=limit:raise ValueError("Bad download size")
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def norm(s):
    return re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold(),re.UNICODE)
def distance(a,b):
    p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1):q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]
def clip_window(rows,words):
    if len(rows)!=len(words):raise ValueError("Annotation and token count mismatch")
    spans=[(float(r["word_start"]),float(r["word_end"]),float(r["line_end"])) for r in rows]
    if any(not math.isfinite(a) or not math.isfinite(b) or a<0 or b<a for a,b,_ in spans):raise ValueError("Bad annotation")
    if any(b[0]<a[0] for a,b in zip(spans,spans[1:])):raise ValueError("Nonmonotone reference")
    start=spans[0][0]
    # First complete lines, 12 to 27 seconds, chosen without using inference.
    candidates=[i for i,(a,b,c) in enumerate(spans) if math.isfinite(c) and 12<=b-start<=27 and i+1>=12]
    if not candidates:raise ValueError("No bounded complete-line clip")
    i=candidates[-1];end=spans[i][1]
    if i+1<len(spans) and spans[i+1][0]<end:raise ValueError("Overlapping next word")
    left=max(0,start-.12);right=min(end+.12,spans[i+1][0] if i+1<len(spans) else end+.12)
    ref=norm(" ".join(words[:i+1]))
    if len(ref)<12:raise ValueError("Too few reference words")
    return left,right,ref
def selftest():
    assert distance(["a","b"],["a","x","b"])==1
    assert distance(["a","b"],[])==2
    rows=[dict(word_start=str(i),word_end=str(i+.5),line_end=str(i+.5) if i%6==5 else "nan") for i in range(32)]
    a,b,ref=clip_window(rows,["word"]*32)
    assert a==0 and 23<b<25 and len(ref)==24
    try:clip_window(rows,["word"])
    except ValueError:pass
    else:raise AssertionError("Mismatched labels accepted")
    print("PASS: word edit scoring, complete-line bounded window and label count validation")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--cli",type=pathlib.Path)
    p.add_argument("--output",type=pathlib.Path)
    a=p.parse_args()
    selftest()
    if a.self_test:return
    if not all((a.model,a.cli,a.output)):p.error("model, cli, output required")
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp);rev,size,sha=MODELS[a.model];weights=root/"model.bin"
        fetch("https://huggingface.co/ggerganov/whisper.cpp/resolve/"+rev+"/ggml-"+a.model+".bin",weights,size)
        if weights.stat().st_size!=size or digest(weights)!=sha:raise ValueError("Weight pin mismatch")
        csvfile=root/"index.csv";fetch(BASE+"JamendoLyrics.csv",csvfile,200000)
        index={r["Filepath"]:r for r in csv.DictReader(csvfile.open(encoding="utf-8"))}
        records=[]
        for lang,name,license in TRACKS:
            meta=index[name+".mp3"]
            if meta["LicenseType"]!=license:raise ValueError("Unexpected license")
            audio=root/"source.mp3";anno=root/"words.csv";lyrics=root/"words.txt"
            # HF repository can expose text links instead of audio. Obtain the
            # exact historical source MP3 directly, with Git blob verification.
            audio_size,blob=AUDIO_PINS[name]
            fetch("https://raw.githubusercontent.com/f90/jamendolyrics/"+AUDIO_REV+"/mp3/"+quote(name+".mp3"),audio,audio_size)
            data=audio.read_bytes()
            if len(data)!=audio_size or hashlib.sha1(("blob %d\0"%len(data)).encode()+data).hexdigest()!=blob:
                raise ValueError("Original source MP3 Git blob mismatch")
            del data
            for path,dest,limit in (("annotations/words/"+name+".csv",anno,100000),("lyrics/"+name+".words.txt",lyrics,100000)):
                fetch(BASE+quote(path,safe="/"),dest,limit)
            rows=list(csv.DictReader(anno.open(encoding="utf-8")))
            words=lyrics.read_text(encoding="utf-8").split()
            left,right,ref=clip_window(rows,words)
            original=root/"original.wav"
            subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-ss",str(left),"-i",str(audio),"-t",str(right-left),"-ac","1","-ar","16000","-c:a","pcm_s16le",str(original)],check=True,timeout=60)
            for condition,(af,ratio) in CONDITIONS.items():
                clip=root/"clip.wav";out=root/"decode"
                out.with_suffix(".txt").unlink(missing_ok=True)
                subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-i",str(original),"-af",af,"-ac","1","-ar","16000","-c:a","pcm_s16le",str(clip)],check=True,timeout=60)
                with wave.open(str(clip),"rb") as w:seconds=w.getnframes()/w.getframerate()
                if abs(seconds-(right-left)/ratio)>.12:raise ValueError("Incorrect remix duration")
                start=time.monotonic()
                # Do not publish raw lyrics, audio, or decoder logs. No reference/prompt passed to decoder.
                result=subprocess.run([str(a.cli.resolve()),"-m",str(weights),"-f",str(clip),"-l",lang,"-t","4","-ng","-otxt","-of",str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=240)
                if result.returncode or not out.with_suffix(".txt").exists():raise RuntimeError("Decoder failed")
                predicted=norm(out.with_suffix(".txt").read_text(encoding="utf-8"))
                elapsed=time.monotonic()-start;e=distance(ref,predicted)
                row=dict(track=name,artist=meta["Artist"],title=meta["Title"],source=meta["URL"],license=license,language=lang,condition=condition,clipStart=left,clipEnd=right,seconds=seconds,words=len(ref),edits=e,wer=e/len(ref),rtf=elapsed/seconds,sourceAudioBlob=blob,audioSha256=digest(clip))
                records.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        assert len(records)==12
        summary={mode:sum(r["edits"] for r in records if r["condition"]==mode)/sum(r["words"] for r in records if r["condition"]==mode) for mode in CONDITIONS}
        report=dict(model=a.model,weightsSha256=sha,datasetRevision=REV,audioRevision=AUDIO_REV,scope="4 clips, 4 languages, diagnostic only; Russian not included; not standard full-song Jam-ALT WER",results=records,wer=summary,productionChanged=False)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(summary))
if __name__=="__main__":main()
