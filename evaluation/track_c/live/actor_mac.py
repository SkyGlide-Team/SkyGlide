"""Run the same pinned GUI-Actor head on Apple Silicon without changing its source."""
from time import perf_counter
from actor_eval import REV, SOURCE


class Actor:
    def __init__(self, path):
        import torch
        from transformers import AutoProcessor
        from gui_actor.modeling_qwen25vl import Qwen2_5_VLForConditionalGenerationWithPointer
        from gui_actor.inference import inference
        from gui_actor.constants import grounding_system_message
        self.processor = AutoProcessor.from_pretrained(path,local_files_only=True)
        self.model = Qwen2_5_VLForConditionalGenerationWithPointer.from_pretrained(
            path,torch_dtype=torch.float16,local_files_only=True,use_safetensors=True,
            attn_implementation="sdpa",low_cpu_mem_usage=True).eval().to("mps")
        self.torch,self.system,self.inference = torch,grounding_system_message,inference

    def point(self, image, instruction):
        conversation = [dict(role="system",content=[dict(type="text",text=self.system)]),
            dict(role="user",content=[dict(type="image",image=image),
                dict(type="text",text=instruction)])]
        self.torch.mps.synchronize()
        start = perf_counter()
        with self.torch.inference_mode():
            out = self.inference(conversation,self.model,self.processor.tokenizer,
                                 self.processor,use_placeholder=True,topk=3)
        self.torch.mps.synchronize()
        return dict(points=out["topk_points"], scores=out["topk_values"],
                    ms=round((perf_counter()-start)*1000,2),
                    mps_driver_mib=round(self.torch.mps.driver_allocated_memory()/2**20))


if __name__=="__main__":
    import sys
    from PIL import Image
    model = Actor(sys.argv[1])
    print(model.point(Image.open(sys.argv[2]).convert("RGB"),"Locate Download CSV"))
