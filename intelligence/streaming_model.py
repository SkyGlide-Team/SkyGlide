"""Opt-in SSE transport for an approved loopback chat server, not video ingestion."""
import json
from time import monotonic
from urllib.request import Request
from .local_model import LocalChatModel

class StreamingChatModel(LocalChatModel):
    def __init__(self,*args,cancelled=lambda:False,**kwargs):
        super().__init__(*args,**kwargs)
        self.cancelled=cancelled

    def __call__(self,system_prompt,user_json,response_schema):
        payload={"model":self._model,"messages":[
            {"role":"system","content":system_prompt+"\nJSON schema:\n"+json.dumps(response_schema)},
            {"role":"user","content":user_json}],"temperature":0,"max_tokens":self._max_tokens,"stream":True}
        if self._json_mode: payload["response_format"]={"type":"json_object"}
        req=Request(self._url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Accept":"text/event-stream"},method="POST")
        start=monotonic()
        if self.cancelled(): raise InterruptedError("model cancelled")
        with self._opener.open(req,timeout=self._timeout) as response:
            return read_sse(response, cancelled=self.cancelled,deadline=start+self._timeout)

def read_sse(response,*,cancelled=lambda:False,deadline=float("inf")):
    """Return only fully completed text. Partial tokens never become actions."""
    parts=[]; total=0; finished=False
    while True:
        if cancelled() or monotonic()>deadline: raise InterruptedError("model cancelled or expired")
        line=response.readline(65537)
        if not line: raise ValueError("incomplete stream")
        total+=len(line)
        if len(line)>65536 or total>1000000: raise ValueError("stream budget exceeded")
        if not line.strip() or line.startswith(b":"): continue
        if not line.startswith(b"data:"): raise ValueError("unsupported SSE event")
        data=line[5:].strip()
        if data==b"[DONE]":
            if not finished or cancelled() or monotonic()>deadline: raise ValueError("incomplete or expired answer")
            return "".join(parts)
        obj=json.loads(data)
        choices=obj["choices"]
        if not choices: continue
        if len(choices)!=1 or finished: raise ValueError("unexpected choices")
        c=choices[0]; delta=c.get("delta",{})
        if delta.get("tool_calls") or delta.get("function_call"): raise ValueError("tool output forbidden")
        content=delta.get("content")
        if content is not None:
            if type(content)!=str: raise ValueError("invalid content")
            parts.append(content)
        reason=c.get("finish_reason")
        if reason is not None:
            if reason!="stop": raise ValueError("incomplete model answer")
            finished=True
