"""VoxCPM2 made small enough for a laptop without a graphics card. Runs in .venv-voice only.

`python voice_model.py <model-cache>` turns the downloaded weights (4.6 GB) into voxcpm2/small.pt once: whole-number
arithmetic (int8) in the big layers, which speaks about three times faster and loads in half the memory. The sound
decoder has a few input channels with huge values, and one layer that is almost only such values; rounding those turns
speech into noise, so they keep their full precision. voice_worker.py loads the result.
"""

import os
import sys
import time
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")

import torch
from torch import nn
from torch.ao.nn.quantized.dynamic import Linear as Int8
from torch.ao.quantization import per_channel_dynamic_qconfig

THREADS = 4          # one per real core; more is slower
BIG = 200_000        # weights in a layer worth shrinking
KEEP = 32            # input channels of a decoder layer that stay in full precision
WILD = 40.0          # a decoder layer whose next channel after those still exceeds this stays whole
LONGEST = 1500       # steps of 0.16 s, text and reference voice included: far more than one line needs


class Split(nn.Module):
    """An int8 layer whose few extreme input channels are computed in full precision."""

    def __init__(self, layer, peaks):
        super().__init__()
        self.idx = peaks.topk(KEEP).indices.sort().values
        self.w = layer.weight[:, self.idx].detach().t().contiguous().clone()
        self.rest = torch.ones(layer.in_features)
        self.rest[self.idx] = 0
        self.q = _int8(layer)

    def forward(self, x):
        return self.q(x * self.rest) + x[..., self.idx] @ self.w


def _full(layer):
    f = nn.Linear(layer.in_features, layer.out_features, bias=layer.bias is not None)
    f.weight = nn.Parameter(layer.weight.detach().float(), requires_grad=False)
    if layer.bias is not None:
        f.bias = nn.Parameter(layer.bias.detach().float(), requires_grad=False)
    return f


def _int8(layer):
    layer.qconfig = per_channel_dynamic_qconfig
    return Int8.from_float(layer)


def _big(module):
    """(parent, attribute, full name, layer) of every layer worth shrinking."""
    return [(p, k, f"{n}.{k}".strip("."), c) for n, p in module.named_modules() for k, c in p.named_children()
            if hasattr(c, "weight") and hasattr(c, "in_features") and c.weight.numel() > BIG]


def shrink(folder: Path) -> None:
    from voxcpm import VoxCPM
    torch.set_num_threads(THREADS)
    model = VoxCPM(str(folder / "model"), enable_denoiser=False, optimize=False, device="cpu").tts_model
    for part in (model.base_lm, model.residual_lm):
        for parent, name, _, layer in _big(part):
            setattr(parent, name, _int8(_full(layer)))
    model.float()
    model.config.dtype = "float32"
    for part in (model.base_lm, model.residual_lm):
        part.setup_cache(1, LONGEST, "cpu", torch.float32)
    decoder, seen = model.feat_decoder.estimator, []
    # one spoken line shows which channels run wild
    hook = decoder.register_forward_pre_hook(lambda m, a, k: seen.append((a, k)), with_kwargs=True)
    torch.manual_seed(1)
    list(model._generate_with_prompt_cache(target_text="con ơi, dậy đi học đi con.", prompt_cache=None, inference_timesteps=6, max_len=12))
    hook.remove()
    peaks, hooks = {}, []
    for _, _, name, layer in _big(decoder):
        def look(m, a, name=name):
            top = a[0].abs().reshape(-1, m.in_features).amax(0)
            peaks[name] = torch.maximum(peaks[name], top) if name in peaks else top
        hooks.append(layer.register_forward_pre_hook(look))
    with torch.inference_mode():
        for a, k in seen[::7]:
            decoder(*a, **k)
    for h in hooks:
        h.remove()
    whole = []
    for parent, name, full, layer in _big(decoder):
        if peaks[full].sort(descending=True).values[KEEP] > WILD:
            whole.append(full)
        else:
            setattr(parent, name, Split(_full(layer), peaks[full].clone()))
    print("kept whole:", whole or "none")
    model.text_tokenizer = None  # built again by load(): it cannot be saved
    part = folder / "small.part"
    torch.save(model, part)
    part.replace(folder / "small.pt")


def load(folder: Path):
    torch.set_num_threads(THREADS)
    from transformers import LlamaTokenizerFast
    from voxcpm.model.utils import mask_multichar_chinese_tokens
    # our own file, written by shrink() on this machine: unpickling it is safe
    model = torch.load(folder / "small.pt", weights_only=False, map_location="cpu", mmap=True)
    model.text_tokenizer = mask_multichar_chinese_tokens(LlamaTokenizerFast.from_pretrained(folder / "model"))
    return model


if __name__ == "__main__":
    sys.modules["voice_model"] = sys.modules["__main__"]  # the saved layers must be found again under the module's name
    Split.__module__ = "voice_model"
    t = time.time()
    shrink(Path(sys.argv[1]) / "voxcpm2")
    print(f"small.pt written in {time.time() - t:.0f}s")
