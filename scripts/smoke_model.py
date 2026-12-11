import argparse
import json
from router.backend import LlamaBackend
from router.schema import validate

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",default="http://127.0.0.1:8080");args=p.parse_args()
    result=validate(LlamaBackend(args.url).predict([{"role":"user","content":"ما خطوات تجديد الجواز؟"}]))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result.get("name")!="get_service_info": raise SystemExit("Model reachable, but semantic smoke check failed.")

if __name__=="__main__": main()
