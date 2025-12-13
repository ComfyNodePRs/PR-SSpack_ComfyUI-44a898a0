import json
import random


class SSJsonOutput:
    """Pick one prompt from a JSON array (index, sequential, or random)."""

    CATEGORY = "🦅SS/Utility"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "json_str": ("STRING", {"multiline": True, "default": "{\n  \"cuts\": [ ... ]\n}"}),
                "select_mode": (["index", "sequential", "random"],),
                "index": ("INT", {"default": 1, "min": 1}),
                "seed": ("INT", {"default": 0}),
                "array_key": ("STRING", {"default": "cuts"}),
            }
        }

    RETURN_TYPES = ("STRING", "INT")
    RETURN_NAMES = ("prompt", "index")
    FUNCTION = "output_prompt"

    def __init__(self):
        # Keep a counter for sequential selection across invocations
        self._counter = -1

    def _normalize(self, data, array_key):
        if isinstance(data, dict) and array_key in data:
            return data[array_key]
        if isinstance(data, list):
            return data
        raise ValueError(f"Input JSON must be list or have '{array_key}' key")

    def _entry_to_prompt(self, entry):
        if isinstance(entry, dict):
            return entry.get("prompt", str(entry))
        return str(entry)

    def output_prompt(self, json_str, select_mode="index", index=1, seed=0, array_key="cuts"):
        try:
            data = json.loads(json_str)
            cuts = self._normalize(data, array_key)
            n = len(cuts)
            if n == 0:
                raise ValueError(f"{array_key} array is empty")
        except Exception as e:
            return (f"[SS json output error]: {e}", -1)

        if select_mode == "index":
            idx = max(1, min(index, n)) - 1
        elif select_mode == "sequential":
            self._counter = (self._counter + 1) % n
            idx = self._counter
        else:  # random
            rng = random.Random(seed)
            idx = rng.randrange(n)

        prompt = self._entry_to_prompt(cuts[idx])
        return (prompt, idx + 1)


NODE_CLASS_MAPPINGS = {"SSJsonOutput": SSJsonOutput}
NODE_DISPLAY_NAME_MAPPINGS = {"SSJsonOutput": "🦅SS JSON Output"}
