import os
import torch
import numpy as np
import random
import re
import glob
from PIL import Image
import folder_paths
from server import PromptServer
from aiohttp import web
import json
from .utils import load_and_save_tags, get_metadata, sort_tags_by_frequency, parse_selector, append_lora_name_if_empty
import comfy.ops
from nodes import LoraLoader
from functools import lru_cache

@PromptServer.instance.routes.get("/pysssss/view/{name}")
async def view(request):
    name = request.match_info["name"]
    pos = name.index("/")
    type = name[0:pos]
    name = name[pos+1:]

    image_path = folder_paths.get_full_path(
        type, name)
    if not image_path:
        return web.Response(status=404)

    filename = os.path.basename(image_path)
    return web.FileResponse(image_path, headers={"Content-Disposition": f"filename=\"{filename}\""})

@PromptServer.instance.routes.get("/pysssss/images/{type}")
async def get_images(request):
    type = request.match_info["type"]
    names = folder_paths.get_filename_list(type)

    images = {}
    for item_name in names:
        file_name = os.path.splitext(item_name)[0]
        file_path = folder_paths.get_full_path(type, item_name)

        if file_path is None:
            continue

        file_path_no_ext = os.path.splitext(file_path)[0]

        for ext in ["png", "jpg", "jpeg", "preview.png", "preview.jpeg"]:
            if os.path.isfile(file_path_no_ext + "." + ext):
                images[item_name] = f"{type}/{file_name}.{ext}"
                break

    return web.json_response(images)

@lru_cache(maxsize=None)
def get_preview_image_path(folder_name, item_name):
    file_path = folder_paths.get_full_path(folder_name, item_name)
    if file_path is None:
        return None

    file_name = os.path.splitext(item_name)[0]
    base_dir = os.path.dirname(file_path)
    
    # プレビュー画像の検索パターン
    preview_patterns = [
        f"{file_name}.preview.png",
        f"{file_name}.preview.jpg",
        f"{file_name}.preview.jpeg",
        f"{file_name}.png",
        f"{file_name}.jpg",
        f"{file_name}.jpeg"
    ]
    
    # 検索するディレクトリパスのリスト（階層構造に対応）
    search_dirs = []
    current_dir = base_dir
    
    # 最大3階層上のディレクトリまで検索
    for _ in range(3):
        search_dirs.append(current_dir)
        search_dirs.append(os.path.join(current_dir, "previews"))
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:  # ルートディレクトリに達したら終了
            break
        current_dir = parent_dir
    
    # 各ディレクトリで各パターンを検索
    for search_dir in search_dirs:
        if os.path.exists(search_dir):
            for pattern in preview_patterns:
                preview_path = os.path.join(search_dir, pattern)
                if os.path.exists(preview_path):
                    return preview_path
                
                # サブディレクトリ内のファイル名と同名のディレクトリも検索
                subdir_path = os.path.join(search_dir, file_name)
                if os.path.exists(subdir_path) and os.path.isdir(subdir_path):
                    preview_in_subdir = os.path.join(subdir_path, pattern)
                    if os.path.exists(preview_in_subdir):
                        return preview_in_subdir
    
    return None

def populate_items(names, folder_name):
    items = []
    for name in names:
        if name == "None":
            items.append({"content": name, "image": None})
            continue

        file_name = os.path.splitext(name)[0]
        file_path = folder_paths.get_full_path(folder_name, name)
        
        if file_path is None:
            print(f"Unable to get path for {folder_name} {name}")
            items.append({"content": name, "image": None})
            continue

        file_path_no_ext = os.path.splitext(file_path)[0]
        has_image = False
        item_image = None

        # プレビュー画像の検索
        for ext in ["preview.png", "preview.jpg", "preview.jpeg", "png", "jpg", "jpeg"]:
            preview_path = file_path_no_ext + "." + ext
            if os.path.isfile(preview_path):
                has_image = True
                item_image = f"{file_name}.{ext}"
                break

            # previewsサブディレクトリを確認
            preview_subdir_path = os.path.join(os.path.dirname(file_path), "previews", f"{file_name}.{ext}")
            if os.path.isfile(preview_subdir_path):
                has_image = True
                item_image = f"previews/{file_name}.{ext}"
                break

        items.append({
            "content": name,
            "image": f"{folder_name}/{item_image}" if has_image else None
        })

    return items

class SSLoraSelector:
    populated_loras = None

    def __init__(self):
        self.tag_cache = {}
        self.preview_cache = {}

    @classmethod
    def INPUT_TYPES(cls):
        if cls.populated_loras is None:
            lora_list = sorted(folder_paths.get_filename_list("loras"), key=str.lower)
            cls.populated_loras = ["None"] + lora_list
        return {"required": {
                    "enable_1": (["OFF_\u274c_", "ON_\u2705_"],),
                    "lora_name_1": (cls.populated_loras,),
                    "min_str_1": ("FLOAT", {"default": 0.35, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "max_str_1": ("FLOAT", {"default": 0.6, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "trigger_mode_1": (["Manual", "Auto", "Combined", "Subtract"],),
                    "manual_triggers_1": ("STRING", {"multiline": True, "default": ""}),
                    "enable_2": (["OFF_\u274c_", "ON_\u2705_"],),
                    "lora_name_2": (cls.populated_loras,),
                    "min_str_2": ("FLOAT", {"default": 0.35, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "max_str_2": ("FLOAT", {"default": 0.6, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "trigger_mode_2": (["Manual", "Auto", "Combined", "Subtract"],),
                    "manual_triggers_2": ("STRING", {"multiline": True, "default": ""}),
                    "enable_3": (["OFF_\u274c_", "ON_\u2705_"],),
                    "lora_name_3": (cls.populated_loras,),
                    "min_str_3": ("FLOAT", {"default": 0.35, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "max_str_3": ("FLOAT", {"default": 0.6, "min": -10.0, "max": 10.0, "step": 0.01}),
                    "trigger_mode_3": (["Manual", "Auto", "Combined", "Subtract"],),
                    "manual_triggers_3": ("STRING", {"multiline": True, "default": ""}),
                    "force_fetch": ("BOOLEAN", {"default": False}),
                    "tag_selector": ("STRING", {"default": "0:1"}),
                    "append_lora_name": ("BOOLEAN", {"default": False}),
                },
                "optional": {"prev_lora_stack": ("LORA_STACK",)}
        }

    RETURN_TYPES = ("LORA_STACK", "IMAGE", "IMAGE", "IMAGE", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("lora_stack", "preview_1", "preview_2", "preview_3", "trigger_words_1", "trigger_words_2", "trigger_words_3")
    FUNCTION = "lora_stacker"
    CATEGORY = "🦅SS/LoRA"

    def lora_stacker(self, enable_1, lora_name_1, min_str_1, max_str_1, trigger_mode_1, manual_triggers_1,
                     enable_2, lora_name_2, min_str_2, max_str_2, trigger_mode_2, manual_triggers_2,
                     enable_3, lora_name_3, min_str_3, max_str_3, trigger_mode_3, manual_triggers_3,
                     force_fetch, tag_selector, append_lora_name, prev_lora_stack=None):

        lora_stack = json.loads(prev_lora_stack) if prev_lora_stack else []
        current_set = {"loras": []}
        previews = []
        trigger_words = []

        for enable, lora_name, min_str, max_str, trigger_mode, manual_triggers in [
            (enable_1, lora_name_1, min_str_1, max_str_1, trigger_mode_1, manual_triggers_1),
            (enable_2, lora_name_2, min_str_2, max_str_2, trigger_mode_2, manual_triggers_2),
            (enable_3, lora_name_3, min_str_3, max_str_3, trigger_mode_3, manual_triggers_3),
        ]:
            # Extract the actual lora name from either string or dict format
            actual_lora_name = lora_name
            if isinstance(lora_name, dict) and "content" in lora_name:
                actual_lora_name = lora_name["content"]
            
            if actual_lora_name != "None":
                filtered_tags = self.process_tags(actual_lora_name, trigger_mode, manual_triggers, force_fetch, tag_selector, append_lora_name)
                if enable == "ON_\u2705_":
                    current_set["loras"].append({
                        "name": actual_lora_name,
                        "min_str": min_str,
                        "max_str": max_str,
                        "trigger_words": filtered_tags
                    })
                trigger_words.append(filtered_tags)
                previews.append(self.get_preview_image(actual_lora_name))
            else:
                trigger_words.append("")
                previews.append(torch.zeros((1, 3, 256, 256)))

        if current_set["loras"]:
            lora_stack.append(current_set)

        while len(previews) < 3:
            previews.append(torch.zeros((1, 3, 256, 256)))
        while len(trigger_words) < 3:
            trigger_words.append("")

        return (json.dumps(lora_stack), *previews, *trigger_words)

    def process_tags(self, lora_name, trigger_mode, manual_triggers, force_fetch, tag_selector, append_lora_name):
        if not force_fetch and lora_name in self.tag_cache:
            combined_tags = self.tag_cache[lora_name]
        else:
            try:
                civitai_tags = load_and_save_tags(lora_name, force_fetch)
                meta_tags = sort_tags_by_frequency(get_metadata(lora_name, "loras"))
                combined_tags = list(dict.fromkeys(civitai_tags + meta_tags))
                combined_tags = append_lora_name_if_empty(combined_tags, lora_name, append_lora_name)
                self.tag_cache[lora_name] = combined_tags
            except Exception as e:
                print(f"Error processing tags for {lora_name}: {str(e)}")
                return ""

        auto_tags = parse_selector(tag_selector, combined_tags)

        if trigger_mode == "Manual":
            filtered_tags = manual_triggers
        elif trigger_mode == "Auto":
            filtered_tags = auto_tags
        elif trigger_mode == "Combined":
            filtered_tags = f"{manual_triggers}, {auto_tags}" if manual_triggers else auto_tags
        else:  # Subtract
            filtered_tags = self.subtract_tags(auto_tags, manual_triggers)

        return self.clean_trigger_words(filtered_tags)

    def subtract_tags(self, auto_tags, manual_triggers):
        auto_tag_set = set(tag.strip().lower() for tag in auto_tags.split(',') if tag.strip())
        manual_trigger_set = set(tag.strip().lower() for tag in manual_triggers.split(',') if tag.strip())
        return ', '.join(auto_tag_set - manual_trigger_set)

    def clean_trigger_words(self, trigger_words):
        return ', '.join(filter(None, (word.strip() for word in trigger_words.split(',')))) + ','

    def get_preview_image(self, lora_name):
        if lora_name in self.preview_cache:
            return self.preview_cache[lora_name]

        try:
            preview_path = get_preview_image_path("loras", lora_name)
            if preview_path:
                image = Image.open(preview_path).convert("RGB")
                image.thumbnail((256, 256), Image.LANCZOS)
                image_tensor = torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)
                self.preview_cache[lora_name] = image_tensor
                return image_tensor
            else:
                return torch.zeros((1, 3, 256, 256))
        except Exception as e:
            print(f"Error loading preview image for {lora_name}: {str(e)}")
            return torch.zeros((1, 3, 256, 256))

class SSRandomLoraApplier:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
                "min_sets": ("INT", {"default": 1, "min": 0, "max": 30}),
                "max_sets": ("INT", {"default": 1, "min": 0, "max": 30}),
                "random_mode": (["global", "per_set"],),
                "strength_mode": (["random", "fixed"],),
                "fixed_strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.01}),
            },
            "optional": {
                "lora_stack": ("LORA_STACK",),
                "prev_applied_stack": ("APPLIED_LORA_STACK",),
            }
        }

    RETURN_TYPES = ("APPLIED_LORA_STACK", "STRING", "STRING")
    RETURN_NAMES = ("applied_lora_stack", "lora_summary", "trigger_words")
    FUNCTION = "apply_random_loras"
    CATEGORY = "🦅SS/LoRA"

    def apply_random_loras(self, seed, min_sets, max_sets, random_mode, strength_mode, fixed_strength, lora_stack=None, prev_applied_stack=None):
        if seed is not None:
            random.seed(seed)

        new_lora_configs = json.loads(lora_stack) if lora_stack else []
        chosen_loras = []

        if random_mode == "global":
            all_loras = [lora for set_config in new_lora_configs for lora in set_config.get("loras", [])]
            num_loras_to_use = min(random.randint(min_sets, max_sets), len(all_loras))
            chosen_loras = random.sample(all_loras, num_loras_to_use)
        else:  # per_set mode
            num_sets_to_use = min(random.randint(min_sets, max_sets), len(new_lora_configs))
            chosen_sets = random.sample(new_lora_configs, num_sets_to_use)
            for set_config in chosen_sets:
                chosen_loras.extend(set_config.get("loras", []))

        new_applied_loras = []
        lora_summary = []
        trigger_words = []

        for lora in chosen_loras:
            if strength_mode == "random":
                strength = random.uniform(lora['min_str'], lora['max_str'])
            else:  # fixed mode
                strength = fixed_strength if fixed_strength != 0 else lora['max_str']
            
            lora_name = lora['name']
            lora_summary.append(f"<lora:{lora_name}:{strength:.2f}>")
            applied_lora = {
                "name": lora_name,
                "chosen_strength": strength,
                "trigger_words": lora['trigger_words']
            }
            new_applied_loras.append(applied_lora)
            if lora['trigger_words'].strip():
                trigger_words.extend([word.strip() for word in lora['trigger_words'].split(',') if word.strip()])

        prev_applied_loras = json.loads(prev_applied_stack) if prev_applied_stack else []
        combined_applied_loras = prev_applied_loras + new_applied_loras

        lora_summary_str = ", ".join(lora_summary)
        trigger_words_str = ", ".join(dict.fromkeys(filter(None, trigger_words))) + ","

        return (json.dumps(combined_applied_loras), lora_summary_str, trigger_words_str)


class SSLoRAStackApplier:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "applied_lora_stack": ("APPLIED_LORA_STACK",),
            }
        }

    RETURN_TYPES = ("MODEL", "CLIP", "STRING", "STRING")
    RETURN_NAMES = ("model", "clip", "lora_names", "trigger_words")
    FUNCTION = "apply_lora_stack"
    CATEGORY = "🦅SS/LoRA"

    def apply_lora_stack(self, model, clip, applied_lora_stack):
        lora_configs = json.loads(applied_lora_stack)
        applied_loras = []
        all_trigger_words = []
        
        for lora in lora_configs:
            strength = lora.get('chosen_strength', 1.0)
            
            model, clip = LoraLoader().load_lora(model, clip, lora['name'], strength, strength)
            
            applied_loras.append(lora['name'])
            if 'trigger_words' in lora and lora['trigger_words'].strip():
                all_trigger_words.extend([word.strip() for word in lora['trigger_words'].split(',') if word.strip()])

        lora_names = ", ".join(applied_loras)
        trigger_words = ", ".join(dict.fromkeys(filter(None, all_trigger_words))) + ","

        return (model, clip, lora_names, trigger_words)

NODE_CLASS_MAPPINGS = {
    "SSLoraSelector": SSLoraSelector,
    "SSRandomLoraApplier": SSRandomLoraApplier,
    "SSLoRAStackApplier": SSLoRAStackApplier,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SSLoraSelector": "🦅SS LoRA Selector",
    "SSRandomLoraApplier": "🦅SS Random LoRA Applier",
    "SSLoRAStackApplier": "🦅SS LoRA Stack Applier",
}
