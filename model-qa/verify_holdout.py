"""Independent paired Russian-language prompt test. Original QA30 gate remains mandatory."""
import json
import math
import pathlib
import re
import sys
from verify_benchmark import distance

EXPECTED="утром за окном светит солнце мы идём гулять в парк".split()
MODELS=("tiny","base-q5_1","base")
# QA35 disables the prompt on quantized Base after the measured regression.
PROMPT_ENABLED={"tiny":True,"base-q5_1":False,"base":True}

def verify(model,report):
    if report.get("id")!=model or report.get("language")!="ru":
        raise ValueError("wrong report identity")
    rows=report.get("experiments")
    if not isinstance(rows,list) or len(rows)!=2:
        raise ValueError("missing paired experiments")
    scores={}
    for row in rows:
        prompt=row.get("prompt")
        if type(prompt) is not bool or prompt in scores:
            raise ValueError("wrong or duplicated prompt condition")
        if row.get("beam")!=(1 if model=="tiny" else 3):
            raise ValueError("decoder width differs between conditions")
        if type(row.get("inferenceMs")) is not int or row["inferenceMs"]<=0:
            raise ValueError("invalid inference time")
        transcript=row.get("transcript")
        if not isinstance(transcript,str) or not transcript.strip():
            raise ValueError("missing transcript")
        actual=re.findall(r"[^\W\d_]+",transcript.lower(),re.UNICODE)
        errors=distance(EXPECTED,actual)
        if type(row.get("edits")) is not int or row["edits"]!=errors:
            raise ValueError("incorrect edit distance")
        wer=row.get("wer")
        if type(wer) not in (float,int) or not math.isfinite(wer) or abs(wer-errors/len(EXPECTED))>1e-8:
            raise ValueError("incorrect WER")
        scores[prompt]=errors
    print(f"{model}: without prompt {scores[False]}/{len(EXPECTED)}; with prompt {scores[True]}/{len(EXPECTED)}")
    if report.get("productionPrompt") is not PROMPT_ENABLED[model]:
        raise ValueError("production prompt policy differs from tested policy")
    # Always report both experiments; only the shipped profile must not regress.
    # The separate original Russian acceptance gate remains unchanged for all models.
    selected=scores[PROMPT_ENABLED[model]]
    print(f"  production={PROMPT_ENABLED[model]}, edits={selected}/{len(EXPECTED)}")
    return selected<=scores[False]

def main(root):
    ok=True
    for model in MODELS:
        try:
            passed=verify(model,json.loads((root/f"holdout-{model}.json").read_text()))
            ok=passed and ok
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            print(f"{model}: INVALID: {exc}")
            ok=False
    return 0 if ok else 1

if __name__=="__main__":
    sys.exit(main(pathlib.Path(sys.argv[1])))
