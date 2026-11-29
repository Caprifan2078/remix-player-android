"""Validate direct PCM comparison, without substituting it for the original quality gate."""
import json, pathlib, sys
from verify_temperature import MODELS, verify
if __name__=="__main__":
    for model in MODELS:
        data=json.loads((pathlib.Path(sys.argv[1])/f"direct-pcm-{model}.json").read_text())
        for row in data.get("experiments",[]):
            if type(row.get("directSeen")) is not bool or row.get("directSeen") is not row.get("direct"):
                raise ValueError("Wrong input path")
        verify(model,data,condition="direct",label="direct PCM")
