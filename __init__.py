import importlib
import os
from typing import Dict, Tuple


def import_node_mappings(module_name: str) -> Tuple[Dict, Dict]:
    """Import a node module and return its class/display mappings."""
    try:
        module = importlib.import_module(f".{module_name}", package=__package__)
        class_mappings = getattr(module, "NODE_CLASS_MAPPINGS", {})
        display_mappings = getattr(module, "NODE_DISPLAY_NAME_MAPPINGS", {})
        return class_mappings, display_mappings
    except Exception as exc:  # pragma: no cover - defensive for Comfy startup
        print(f"[SSpack] Warning: could not import {module_name}: {exc}")
        return {}, {}


NODE_MODULES = [
    "ss_filter",
    "ss_checkpoint_loader",
    "ss_lora_stack",
    "ss_sdxl_auto_resize",
    "ss_image_node_annotator",
    "ss_text_weight",
    "ss_last_saved_image",
    "ss_json_output",
]

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

for module_name in NODE_MODULES:
    class_map, display_map = import_node_mappings(module_name)
    NODE_CLASS_MAPPINGS.update(class_map)
    NODE_DISPLAY_NAME_MAPPINGS.update(display_map)

WEB_DIRECTORY = os.path.join(os.path.dirname(__file__), "js")
JS_FILES = ["betterLoras.js", "betterCheckpoints.js"]

print("Loaded SSpack custom nodes:")
for node_name in NODE_CLASS_MAPPINGS.keys():
    print(f"  - {node_name}")

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY", "JS_FILES"]
