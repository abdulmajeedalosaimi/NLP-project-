"""Small inference-only Qwen3-1.7B GGUF reader. No external service or fallback."""
from pathlib import Path
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from gguf import GGUFReader
from gguf.quants import dequantize
from router.schema import SYSTEM

def chat(messages):
    parts = []
    for msg in messages:
        if msg["role"] not in {"system","user","assistant"}:
            raise ValueError("Unexpected role")
        parts.append("<|im_start|>"+msg["role"]+"\n"+msg["content"]+"<|im_end|>\n")
    return "".join(parts)

def norm(x,w):
    return F.rms_norm(x.float(),(x.shape[-1],),w.float(),1e-6).to(x.dtype)

class Qwen:
    def __init__(self, model, device="cuda", threads=6):
        torch.set_num_threads(threads)
        self.tokenizer=Tokenizer.from_file(str(Path(model).with_name("tokenizer.json")))
        self.device=device
        if device != "cuda" or not torch.cuda.is_available():
            raise RuntimeError("This inference path requires PyTorch with CUDA. For CPU use llama.cpp.")
        self.gpu=device=="cuda"
        self.dev="cuda" if self.gpu else "cpu"
        self.dtype=torch.float16 if self.gpu else torch.float32
        reader=GGUFReader(str(model))
        ts={t.name:t for t in reader.tensors}
        assert len(ts) in (310,311) and list(ts["blk.0.attn_q.weight"].shape)==[2048,2048]
        def weights(key):
            t=ts[key+".weight"]
            if t.name=="token_embd.weight" or t.name=="output.weight":
                # Avoid building the entire temporary Q6_K array in one step.
                w=torch.empty((t.data.shape[0],2048),dtype=self.dtype,device=self.dev)
                for i in range(0,len(w),2048):
                    w[i:i+2048].copy_(torch.from_numpy(dequantize(t.data[i:i+2048],t.tensor_type)))
                return w
            return torch.tensor(dequantize(t.data,t.tensor_type),device=self.dev,dtype=self.dtype)
        def linear(w):
            return lambda x: F.linear(x,w)
        self.emb=weights("token_embd")
        self.out=linear(weights("output") if "output.weight" in ts else self.emb)
        self.final=weights("output_norm")
        self.layers=[]
        for i in range(28):
            def w(k): return weights(f"blk.{i}."+k)
            self.layers.append((w("attn_norm"),linear(torch.cat([w("attn_"+k) for k in "qkv"])),
                w("attn_q_norm"),w("attn_k_norm"),linear(w("attn_output")),w("ffn_norm"),
                linear(torch.cat([w("ffn_gate"),w("ffn_up")])),linear(w("ffn_down"))))
        freq=1e6**(-torch.arange(0,128,2,device=self.dev).float()/128)
        angles=torch.arange(4096,device=self.dev).float()[:,None]*freq[None,:]
        self.cos=angles.cos().to(self.dtype)
        self.sin=angles.sin().to(self.dtype)
        self.system=chat([{"role":"system","content":SYSTEM}])
        self.prefix=self.tokenizer.encode(self.system,add_special_tokens=False).ids
        self.context=[]

    def encode(self,messages):
        s=self.system+chat(messages)+"<|im_start|>assistant\n<think>\n\n</think>\n\n"
        tok=self.tokenizer.encode(s,add_special_tokens=False).ids
        assert tok[:len(self.prefix)]==self.prefix
        return tok[len(self.prefix):]

    def _step(self,ids,positions,mask,cache,system=False):
        x=self.emb[ids]
        b,n,_=x.shape
        c,s=self.cos[positions][:,None],self.sin[positions][:,None]
        def rotate(t):
            l,r=t.chunk(2,dim=-1)
            return torch.cat((l*c-r*s,l*s+r*c),dim=-1)
        for i,(an,qkv,qn,kn,wo,fn,gu,down) in enumerate(self.layers):
            q,k,v=[t.reshape(b,n,-1,128).transpose(1,2) for t in qkv(norm(x,an)).split([2048,1024,1024],dim=-1)]
            q,k=rotate(norm(q,qn)),rotate(norm(k,kn))
            if system:
                cache.append((k.contiguous(),v.contiguous()))
            else:
                prev_k,prev_v=cache[i]
                k=torch.cat([prev_k.expand(b,-1,-1,-1),k],dim=2)
                v=torch.cat([prev_v.expand(b,-1,-1,-1),v],dim=2)
                cache[i]=(k,v)
            z=F.scaled_dot_product_attention(q,k,v,attn_mask=mask,is_causal=system,enable_gqa=True)
            x=x+wo(z.transpose(1,2).reshape(b,n,2048))
            gate,up=gu(norm(x,fn)).chunk(2,dim=-1)
            x=x+down(F.silu(gate)*up)
        if not system:
            return self.out(norm(x[:,-1],self.final)).argmax(dim=-1)

    @torch.inference_mode()
    def generate(self,group,limit=128):
        p=len(self.prefix)
        if not self.context:
            self._step(torch.tensor([self.prefix],device=self.dev),torch.arange(p,device=self.dev)[None],None,self.context,True)
        batch=[self.encode(m) for m in group]
        b,n=len(group),max(map(len,batch))
        if p+n+limit>4096: raise ValueError("Exceeds local context")
        cache=self.context.copy()
        ids=torch.tensor([[151643]*(n-len(a))+a for a in batch],device=self.dev)
        lens=torch.tensor(list(map(len,batch)),device=self.dev)[:,None]
        pos=torch.arange(n,device=self.dev)[None]+lens-n+p
        true_pos=pos>=p
        valid=torch.cat((torch.ones(b,p,dtype=torch.bool,device=self.dev),true_pos),1)
        mask=valid[:,None,None,:] & torch.ones(n,p+n,device=self.dev,dtype=torch.bool).tril(p)
        next_ids=self._step(ids,pos.clamp_min(0),mask,cache)
        done=set()
        out=[[] for _ in range(b)]
        for j in range(limit):
            for i,v in enumerate(next_ids.tolist()):
                if v in {151645,151643}: done.add(i)
                elif i not in done: out[i].append(v)
            if len(done)==b or j==limit-1: break
            valid=F.pad(valid,(0,1),value=True)
            next_ids=self._step(next_ids[:,None],lens+p+j,valid[:,None,None,:],cache)
        return [self.tokenizer.decode(x,skip_special_tokens=False) for x in out]

    def predict(self,messages):
        return self.generate([messages])[0]
