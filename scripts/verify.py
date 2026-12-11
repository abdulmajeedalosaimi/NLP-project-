"""Save reproducible software-test evidence separately from NLP model scores."""
import io
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from scripts.review_data import audit

def main():
    log=io.StringIO()
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
    output=Path("outputs");output.mkdir(exist_ok=True)
    report={"kind":"software_tests_not_model_evaluation","timestamp":datetime.now(timezone.utc).isoformat(),
      "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),
      "success":result.wasSuccessful(),"data_audit":audit(),"model_training":"not_executed","human_review":"pending"}
    (output/"verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (output/"test-log.txt").write_text(log.getvalue(),encoding="utf-8")
    print(log.getvalue());print(json.dumps(report,indent=2))
    sys.exit(0 if result.wasSuccessful() else 1)

if __name__=="__main__":main()
