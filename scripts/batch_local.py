"""Batch model inference. The scoring pass then replays only exact matching prompts."""
import hashlib
import json
import time
from pathlib import Path
from router.qwen_local import Qwen

def key(messages):
    return hashlib.sha256(json.dumps(messages,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

class Local:
    def __init__(self,model,device,batch,output):
        self.model=Qwen(model,device)
        self.batch=batch
        self.cache={}
        self.missing={}
        self.audit=output.with_suffix(".inference.jsonl")
        self.audit.parent.mkdir(parents=True,exist_ok=True)
        if self.audit.exists():
            raise FileExistsError("Use a fresh output path.")
        print("Loaded",model,device,"system tokens",len(self.model.prefix),flush=True)

    def predict(self,messages):
        k=key(messages)
        if k not in self.cache:
            self.missing[k]=list(messages)
            raise LookupError("Generate this prompt first")
        self.last=self.cache[k]
        return self.last["raw"]

    def prepare(self,rows,system,fixture,substitute,fixed):
        # Requests from the next turn are collected only after the previous
        # actual action and confirmation have been processed by its own store.
        while True:
            for row in rows:
                standin=fixed()
                engine=fixture(row,self if system else standin)
                reference=None
                try:
                    for step in row["steps"]:
                        step=substitute(step,reference)
                        if step.get("confirm"):
                            if engine.pending:
                                res=engine.confirm(engine.pending["token"])
                                reference=res.get("result",{}).get("reference",reference)
                            continue
                        messages=(engine.messages+[{"role":"user","content":step["user"]}])[-24:]
                        k=key(messages)
                        if k not in self.cache:
                            self.missing[k]=messages
                            if system: break
                        if not system: standin.action=step["expected"]
                        engine.turn(step["user"])
                finally: engine.store.db.close()
            if not self.missing: break
            todo=sorted(self.missing.items(),key=lambda v:len(self.model.encode(v[1])))
            self.missing.clear()
            with self.audit.open("a",encoding="utf8") as f:
                for j in range(0,len(todo),self.batch):
                    part=todo[j:j+self.batch]
                    start=time.perf_counter()
                    raw=self.model.generate([m for k,m in part])
                    seconds=time.perf_counter()-start
                    for (k,m),result in zip(part,raw,strict=True):
                        self.cache[k]=dict(key=k,raw=result,seconds=seconds/len(part),batch_size=len(part))
                        print(json.dumps(self.cache[k],ensure_ascii=False),file=f,flush=True)
                    print(len(self.cache),"unique prompts,",round(seconds,2),"s per batch",flush=True)
