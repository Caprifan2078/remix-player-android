"""Validate paired emphasis measurements independently; no acceptance threshold is replaced."""
import json, pathlib, sys
from verify_temperature import MODELS, verify
if __name__=="__main__":
    for model in MODELS:
        data=json.loads((pathlib.Path(sys.argv[1])/f"emphasis-{model}.json").read_text())
        if data.get("fixedTemperature") is not (model=="base"):
            raise ValueError("Wrong production decoder policy")
        verify(model,data,condition="enabled",label="emphasis")
