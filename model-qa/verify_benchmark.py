"""Validate synthetic speech accuracy and sampled process memory on Android.

Russian draft models are still exercised and measured, but are not release-quality
candidates. Their diagnostics have non-regression ceilings; only the stronger
Russian speech tier is subject to the strict smoke-accuracy gate.
"""
import json
import math
import pathlib
import re
import sys

SIZES={
    "tiny":77691713,
    "base-q5_1":59707625,
    "base":147951465,
    "small-q5_1":190085487,
    "small":487601967,
    "medium-q5_0":539212467,
    "large-v3-turbo-q5_0":574041195,
    "large-v3-q5_0":1081140203,
}
EXPECTED="the music is playing listen to the song today this is a test".split()
EXPECTED_RU="музыка играет послушай песню сегодня это тест".split()
MAX_EDITS_EN=3

# QA153 + on-device RU smoke: retain these models as useful diagnostics, not
# as Russian speech quality recommendations. Limits are the measured baseline.
RU_DRAFT_MAX_EDITS={
    "tiny":7,
    "base-q5_1":6,
    "base":3,
    "small-q5_1":3,
    "small":2,
}
# Strict tier: measured results on the current pinned Russian synthetic fixture.
RU_ACCEPTANCE_MAX_EDITS={
    "medium-q5_0":1,
    "large-v3-turbo-q5_0":0,
    "large-v3-q5_0":0,
}

def distance(expected, actual):
    prior=list(range(len(actual)+1))
    for i,a in enumerate(expected,1):
        row=[i]
        for j,b in enumerate(actual,1):
            row.append(min(prior[j]+1,row[-1]+1,prior[j-1]+(a!=b)))
        prior=row
    return prior[-1]

def verify(data, model, language="en"):
    if language not in ("en","ru") or data.get("language","en")!=language:
        raise ValueError("Wrong language")
    expected=EXPECTED if language=="en" else EXPECTED_RU
    if model not in SIZES or data.get("id") != model:
        raise ValueError("Wrong model identity")
    for name in ("modelBytes","downloadMs","inferenceMs","words","edits","availableRamAfter","peakPssKiB","pssSamples","minAvailableRam"):
        value=data.get(name)
        if type(value) is not int or value<0:
            raise ValueError("Invalid "+name)
    if data["modelBytes"]!=SIZES[model] or data["words"]!=len(expected) or data["inferenceMs"]<=0:
        raise ValueError("Invalid benchmark fixture or inference duration")
    if data["peakPssKiB"]<=0 or data["pssSamples"]<2:
        raise ValueError("Missing memory sampling")
    transcript=data.get("transcript")
    if not isinstance(transcript,str) or not transcript.strip():
        raise ValueError("Empty transcript")
    actual=re.findall(r"[^\W\d_]+",transcript.lower(),re.UNICODE)
    errors=distance(expected,actual)
    wer=data.get("wer")
    if data["edits"]!=errors or type(wer) not in (int,float) or not math.isfinite(wer) or abs(wer-errors/len(expected))>1e-8:
        raise ValueError("Incorrect WER")

    if language=="en":
        limit=MAX_EDITS_EN
        tier="EN synthetic-speech smoke gate passed"
    elif model in RU_DRAFT_MAX_EDITS:
        limit=RU_DRAFT_MAX_EDITS[model]
        tier="DIAGNOSTIC ONLY · RU draft model; not a quality recommendation"
    elif model in RU_ACCEPTANCE_MAX_EDITS:
        limit=RU_ACCEPTANCE_MAX_EDITS[model]
        tier="RU synthetic-speech smoke gate passed · singing accuracy not established"
    else:
        raise ValueError("No Russian quality policy for model")
    if errors>limit:
        raise ValueError(f"Russian diagnostic regressed or synthetic speech accuracy below gate: {errors}>{limit}")
    return f'{tier}: {model} ({language}): {data["inferenceMs"]} ms, WER {wer:.3f}, edits {errors}/{len(expected)}; sampled peak PSS {data["peakPssKiB"]} KiB ({data["pssSamples"]} samples); download {data["downloadMs"]} ms'

def _sample(model,language,errors):
    expected=EXPECTED if language=="en" else EXPECTED_RU
    actual=list(expected)
    for i in range(min(errors,len(actual))):
        actual[i]="ошибка"+str(i)
    if errors>len(actual):
        actual.extend(["вставка"]*(errors-len(actual)))
    return {
        "id":model,"language":language,"modelBytes":SIZES[model],
        "downloadMs":100,"inferenceMs":200,"words":len(expected),
        "edits":errors,"wer":errors/len(expected),"availableRamAfter":1024,
        "peakPssKiB":128000,"pssSamples":4,"minAvailableRam":512,
        "transcript":" ".join(actual),
    }

def selftest():
    for model,limit in RU_DRAFT_MAX_EDITS.items():
        message=verify(_sample(model,"ru",limit),model,"ru")
        assert "DIAGNOSTIC ONLY" in message, (model,message)
        try:
            verify(_sample(model,"ru",limit+1),model,"ru")
        except ValueError:
            pass
        else:
            raise AssertionError("Draft regression was not detected: "+model)
    for model,limit in RU_ACCEPTANCE_MAX_EDITS.items():
        message=verify(_sample(model,"ru",limit),model,"ru")
        assert "RU synthetic-speech smoke gate passed" in message, (model,message)
        try:
            verify(_sample(model,"ru",limit+1),model,"ru")
        except ValueError:
            pass
        else:
            raise AssertionError("Strict Russian gate regression was not detected: "+model)
    for model in SIZES:
        verify(_sample(model,"en",0),model,"en")
        try:
            verify(_sample(model,"en",MAX_EDITS_EN+1),model,"en")
        except ValueError:
            pass
        else:
            raise AssertionError("English gate regression was not detected: "+model)
    print("PASS: Russian draft diagnostics remain visible, strict Russian models retain acceptance gates, and all English gates remain strict")

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--selftest":
        selftest()
    else:
        print(verify(json.loads(pathlib.Path(sys.argv[1]).read_text()),sys.argv[2],sys.argv[3] if len(sys.argv)>3 else "en"))
