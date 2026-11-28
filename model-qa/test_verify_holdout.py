import contextlib
import io
import unittest
from verify_holdout import verify, EXPECTED, MODELS, PROMPT_ENABLED
from verify_benchmark import distance

class HoldoutTests(unittest.TestCase):
    def report(self,model,before,after):
        rows=[]
        for prompt,words in [(False,before),(True,after)]:
            n=distance(EXPECTED,words)
            rows.append(dict(prompt=prompt,beam=1 if model=="tiny" else 3,
                             inferenceMs=100,transcript=" ".join(words),edits=n,wer=n/len(EXPECTED)))
        return dict(id=model,language="ru",productionPrompt=PROMPT_ENABLED[model],experiments=rows)
    def check(self,model,report):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify(model,report)
    def test_improvement_and_no_change(self):
        for model in MODELS:
            self.assertTrue(self.check(model,self.report(model,EXPECTED[:-2],EXPECTED)))
            self.assertTrue(self.check(model,self.report(model,EXPECTED,EXPECTED)))
    def test_regression(self):
        self.assertFalse(self.check("tiny",self.report("tiny",EXPECTED,EXPECTED[:-1])))
    def test_disabled_experiment_not_production(self):
        self.assertTrue(self.check("base-q5_1",self.report("base-q5_1",EXPECTED,EXPECTED[:-1])))
    def test_wrong_production_policy(self):
        r=self.report("base-q5_1",EXPECTED,EXPECTED)
        r["productionPrompt"]=True
        with self.assertRaises(ValueError):self.check("base-q5_1",r)
    def test_duplicate_condition(self):
        r=self.report("base",EXPECTED,EXPECTED)
        r["experiments"][1]["prompt"]=False
        with self.assertRaises(ValueError):self.check("base",r)
    def test_false_edits(self):
        r=self.report("base",EXPECTED,EXPECTED[:-1])
        r["experiments"][1]["edits"]=0
        with self.assertRaises(ValueError):self.check("base",r)
    def test_wrong_beam(self):
        r=self.report("base",EXPECTED,EXPECTED)
        r["experiments"][1]["beam"]=5
        with self.assertRaises(ValueError):self.check("base",r)
    def test_identity(self):
        with self.assertRaises(ValueError):self.check("base",self.report("tiny",EXPECTED,EXPECTED))

if __name__=="__main__":unittest.main()
