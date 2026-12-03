#!/usr/bin/env python3
"""Literary ASR diagnostic, deliberately separate from Android acceptance."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import unicodedata
import wave

REFERENCE = pathlib.Path(__file__).with_name("war-peace-excerpts.txt")

def words(text):
    return re.findall(r"[^\W\d_]+", unicodedata.normalize("NFKC", text).casefold().replace("ё","е"), re.UNICODE)

def scores(reference, decoded):
    ref, hyp = words(reference), words(decoded)
    if not ref:
        raise ValueError("Empty reference")
    # Tuple: edit cost, substitutions, deletions, insertions.
    # Deterministic tie-break prefers fewer substitutions then deletions.
    prior = [(j,0,0,j) for j in range(len(hyp)+1)]
    for i, a in enumerate(ref, 1):
        row = [(i,0,i,0)]
        for j, b in enumerate(hyp, 1):
            c,s,d,n = prior[j-1]
            substitution = (c+(a!=b),s+(a!=b),d,n)
            c,s,d,n = prior[j]
            deletion = (c+1,s,d+1,n)
            c,s,d,n = row[-1]
            insertion = (c+1,s,d,n+1)
            row.append(min(substitution,deletion,insertion))
        prior = row
    e,s,d,n = prior[-1]
    return {"reference_words":len(ref),"decoded_words":len(hyp),"edits":e,
            "substitutions":s,"deletions":d,"insertions":n,"wer":e/len(ref)}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare(work, output, tts="espeak-ng"):
    work.mkdir(parents=True,exist_ok=True)
    output.mkdir(parents=True,exist_ok=True)
    raw = REFERENCE.read_text(encoding="utf-8")
    if len(words(raw))<80:
        raise ValueError("Literary reference unexpectedly short")
    original, audio = work/"war-peace-original.wav", work/"war-peace-16k.wav"
    subprocess.run([tts,"-v","ru","-s","135","-w",str(original),"-f",str(REFERENCE)],check=True,timeout=60)
    subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-i",str(original),"-ac","1","-ar","16000","-c:a","pcm_s16le",str(audio)],check=True,timeout=60)
    with wave.open(str(audio),"rb") as wav:
        if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate())!=(1,2,16000):
            raise ValueError("Unexpected PCM format")
        duration=wav.getnframes()/wav.getframerate()
    if not 30<=duration<=120:
        raise ValueError("Literary audio duration outside diagnostic range")
    report={"fixture":"Tolstoy, War and Peace, volume I, selected sentences",
            "voice":"synthetic Russian speech","tts":tts,"duration_seconds":duration,
            "reference_words":len(words(raw)),"audio_sha256":digest(audio),"reference_sha256":digest(REFERENCE)}
    (output/"fixture.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"reference.txt").write_text(raw,encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))

def decode(cli, model, model_id, work, output):
    if model_id not in ("tiny","base-q5_1","base","small-q5_1","small","medium-q5_0","large-v3-turbo-q5_0","large-v3-q5_0"):
        raise ValueError("Unexpected diagnostic model")
    fixture=json.loads((output/"fixture.json").read_text(encoding="utf-8"))
    audio=work/"war-peace-16k.wav"
    if digest(audio)!=fixture["audio_sha256"] or digest(REFERENCE)!=fixture["reference_sha256"]:
        raise ValueError("Fixture changed")
    prefix=output/model_id
    transcript=prefix.with_suffix(".txt")
    transcript.unlink(missing_ok=True)
    started=time.monotonic()
    status="ok"
    with prefix.with_suffix(".log").open("w",encoding="utf-8") as log:
        try:
            result=subprocess.run([str(cli),"-m",str(model),"-f",str(audio),"-l","ru","-t","4","-ng","-nf","-otxt","-of",str(prefix)],stdout=log,stderr=subprocess.STDOUT,timeout=300)
            if result.returncode:
                status="decoder_exit_"+str(result.returncode)
        except subprocess.TimeoutExpired:
            status="timeout"
    elapsed=time.monotonic()-started
    text=transcript.read_text(encoding="utf-8") if transcript.is_file() else ""
    if status=="ok" and not words(text):
        status="empty"
    report={"model":model_id,"status":status,"wall_seconds":elapsed,
            "audio_seconds":fixture["duration_seconds"],"real_time_factor":elapsed/fixture["duration_seconds"],
            "audio_sha256":fixture["audio_sha256"],"reference_sha256":fixture["reference_sha256"],
            "production_changed":False,**scores(REFERENCE.read_text(encoding="utf-8"),text)}
    (prefix.with_suffix(".json")).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
    if status!="ok":
        raise RuntimeError("Literary decode failed: "+status)

def selftest():
    assert scores("Мир, всё хорошо.","МИР все хорошо!")["wer"]==0
    assert scores("один два три","один два два три")["insertions"]==1
    assert scores("один два три","один три")["deletions"]==1
    assert scores("один два три","один семь три")["substitutions"]==1
    assert scores("один два три","")["wer"]==1
    for i in range(1,101):
        a="слово "*i
        assert scores(a,a)["wer"]==0
        assert scores(a,a+"лишнее")["insertions"]==1
    print("PASS: literary WER, insertions/deletions/substitutions, empty result and 200 repeat checks")

if __name__=="__main__":
    if sys.argv[1]=="selftest":
        selftest()
    elif sys.argv[1]=="prepare":
        prepare(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),sys.argv[4] if len(sys.argv)>4 else "espeak-ng")
    elif sys.argv[1]=="decode":
        decode(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),sys.argv[4],pathlib.Path(sys.argv[5]),pathlib.Path(sys.argv[6]))
    else:
        raise SystemExit("Unknown command")
