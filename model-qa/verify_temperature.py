"""Validate paired diagnostic measurements, not a replacement for the acceptance gate."""
import json, math, pathlib, re, sys
from verify_benchmark import distance
MODELS=("tiny","base-q5_1","base")
FIXTURES={
 "qa-whisper-ru.wav":"музыка играет послушай песню сегодня это тест".split(),
 "qa-whisper-ru-holdout.wav":"утром за окном светит солнце мы идём гулять в парк".split(),
}
def verify(model, data, condition="disabled", label="fixed temperature"):
    if data.get("id")!=model or model not in MODELS:
        raise ValueError("wrong model")
    rows=data.get("experiments")
    if not isinstance(rows,list) or len(rows)!=4: raise ValueError("missing pairs")
    scores={}
    for row in rows:
        fixture=row.get("fixture"); disabled=row.get(condition)
        if fixture not in FIXTURES or type(disabled) is not bool or (fixture,disabled) in scores: raise ValueError("wrong condition")
        if row.get("beam")!=(1 if model=="tiny" else 3): raise ValueError("wrong beam")
        if type(row.get("inferenceMs")) is not int or row["inferenceMs"]<=0: raise ValueError("invalid duration")
        transcript=row.get("transcript")
        if not isinstance(transcript,str) or not transcript.strip(): raise ValueError("missing transcript")
        expected=FIXTURES[fixture]
        edits=distance(expected,re.findall(r"[^\W\d_]+",transcript.lower(),re.UNICODE))
        wer=row.get("wer")
        if type(row.get("edits")) is not int or row["edits"]!=edits or type(wer) not in (int,float) or not math.isfinite(wer) or abs(wer-edits/len(expected))>1e-8: raise ValueError("invalid score")
        scores[fixture,disabled]=edits
    for fixture,expected in FIXTURES.items():
        print(f"{model} {fixture}: default {scores[fixture,False]}/{len(expected)}, {label} {scores[fixture,True]}/{len(expected)}")
    return scores
if __name__=="__main__":
    for model in MODELS:
        scores=verify(model,json.loads((pathlib.Path(sys.argv[1])/f"temperature-{model}.json").read_text()))
        if model=="base" and any(scores[fixture,True]>scores[fixture,False] for fixture in FIXTURES):
            raise ValueError("Full Base selected temperature policy regressed")
