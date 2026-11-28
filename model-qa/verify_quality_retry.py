"""Verify actual retry transcript against the unchanged QA30 quality gate."""
import json
import pathlib
import re
import sys
from verify_benchmark import distance

EXPECTED="музыка играет послушай песню сегодня это тест".split()
TINY_SHA="be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21"

def verify(report):
    if report.get("installed")!="tiny" or report.get("retry")!="small-q5_1":
        raise ValueError("incorrect model identity")
    if report.get("originalSha256")!=TINY_SHA or report.get("cancelled") is not True:
        raise ValueError("original model/cancellation evidence missing")
    transcript=report.get("transcript")
    if not isinstance(transcript,str) or not transcript.strip():
        raise ValueError("no transcript")
    actual=re.findall(r"[^\W\d_]+",transcript.lower(),re.UNICODE)
    edits=distance(EXPECTED,actual)
    if type(report.get("edits")) is not int or report["edits"]!=edits or edits>3:
        raise ValueError("retry fails unchanged quality threshold")
    print(f"PASS temporary Small Q5 retry: {edits}/7 edits; active Tiny retained")

if __name__=="__main__":
    verify(json.loads(pathlib.Path(sys.argv[1]).read_text()))
