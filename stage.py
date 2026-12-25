"""GPT-2 partition with a per-sequence KV cache owned by one worker."""
import torch
from torch.nn import functional as F
from safetensors.torch import load_file

from decoder import Decoder, WEIGHTS, HEADS, DIM, WIDTH


class Stage(Decoder):
    def __init__(self, part):
        self.part = part
        self.layers = range(part * 6, part * 6 + 6)
        prefixes = tuple(f"h.{i}." for i in self.layers)
        shared = ("wte.", "ln_f." if part else "wpe.")
        self.w = {name: value for name, value in load_file(WEIGHTS / "model.safetensors").items()
                  if name.startswith(prefixes + shared) and not name.endswith(".attn.bias")}
        self.cache = {}

    @torch.inference_mode()
    def forward(self, key, data, offset):
        if not offset:
            self.cache[key] = (0, self.allocate_cache(192, layers=6))
        position, kv = self.cache[key]
        if self.part:
            x = torch.frombuffer(bytearray(data), dtype=torch.float32).view(-1, WIDTH)
        else:
            positions = torch.arange(offset, offset + len(data))
            x = F.embedding(torch.tensor(data), self.w["wte.weight"]) + F.embedding(positions, self.w["wpe.weight"])
        end = offset + len(x)
        if position != offset or end > kv.shape[-2] or (offset and len(x) != 1):
            raise ValueError("Invalid sequence position")
        for i, layer in enumerate(self.layers):
            prefix = f"h.{layer}."
            qkv = self._project(self._norm(x, prefix + "ln_1"), prefix + "attn.c_attn")
            q, k, v = qkv.view(-1, 3, HEADS, DIM).permute(1, 2, 0, 3)
            keys, values = kv[i]
            keys[:, offset:end].copy_(k)
            values[:, offset:end].copy_(v)
            out = F.scaled_dot_product_attention(q[None], keys[None, :, :end],
                                                 values[None, :, :end], is_causal=len(x) > 1)
            x = x + self._project(out[0].transpose(0, 1).reshape(-1, WIDTH), prefix + "attn.c_proj")
            hidden = self._project(self._norm(x, prefix + "ln_2"), prefix + "mlp.c_fc")
            x = x + self._project(F.gelu(hidden, approximate="tanh"), prefix + "mlp.c_proj")
        self.cache[key] = end, kv
        if not self.part:
            return x.numpy().tobytes()
        logits = F.linear(self._norm(x[-1:], "ln_f"), self.w["wte.weight"])
        return logits.argmax().item()
