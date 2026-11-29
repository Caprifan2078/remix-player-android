"""Report upstream CLI accuracy independently. This is a diagnostic, not a release gate."""
import pathlib,re,sys
from verify_benchmark import distance
MODELS=("tiny","base-q5_1","base","small-q5_1")
FIXTURES={"primary":"музыка играет послушай песню сегодня это тест","holdout":"утром за окном светит солнце мы идём гулять в парк"}
def main(root):
    for model in MODELS:
        for fixture,ref in FIXTURES.items():
            words=ref.split()
            for mode in ("upstream","fixed"):
                file=root/f"{model}-{fixture}-{mode}.txt"
                transcript=file.read_text(encoding="utf-8")
                tokens=re.findall(r"[^\W\d_]+",transcript.lower(),re.UNICODE)
                if not tokens: raise ValueError(f"Empty upstream output: {file}")
                errors=distance(words,tokens)
                print(f"{model} {fixture} {mode}: {errors}/{len(words)} edits; WER {errors/len(words):.3f}")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
