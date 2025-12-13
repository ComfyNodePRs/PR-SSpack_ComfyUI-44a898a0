import random
import json
import os
from PIL import Image
import torch
import numpy as np
import folder_paths
from comfy.sd import load_checkpoint_guess_config
from nodes import CheckpointLoaderSimple
from server import PromptServer
from aiohttp import web
from functools import lru_cache

# --- Web API Endpoints ---

# Note: Using the API endpoints from ComfyUI-Custom-Scripts instead of defining duplicates here
# The endpoints /pysssss/view/{name} and /pysssss/images/{type} are already defined in better_combos.py

# --- Preview Image Path Logic ---
@lru_cache(maxsize=None)
def get_preview_image_path(folder_name, item_name):
    file_path = folder_paths.get_full_path(folder_name, item_name)
    if file_path is None:
        return None

    file_name = os.path.splitext(item_name)[0]
    base_dir = os.path.dirname(file_path)
    
    # 
    preview_patterns = [
        f"{file_name}.preview.png",
        f"{file_name}.preview.jpg",
        f"{file_name}.preview.jpeg",
        f"{file_name}.png",
        f"{file_name}.jpg",
        f"{file_name}.jpeg"
    ]
    
    # 
    search_dirs = []
    current_dir = base_dir
    
    # 
    for _ in range(3):
        search_dirs.append(current_dir)
        search_dirs.append(os.path.join(current_dir, "previews"))
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:  
            break
        current_dir = parent_dir
    
    # 
    for search_dir in search_dirs:
        if os.path.exists(search_dir):
            for pattern in preview_patterns:
                preview_path = os.path.join(search_dir, pattern)
                if os.path.exists(preview_path):
                    return preview_path
                
                # 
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
            items.append(name)
            continue

        file_name = os.path.splitext(name)[0]
        file_path = folder_paths.get_full_path(folder_name, name)
        
        if file_path is None:
            print(f"Unable to get path for {folder_name} {name}")
            items.append(name)
            continue

        # better_combos.pyと同じ実装にする
        item_image = None
        file_path_no_ext = os.path.splitext(file_path)[0]
        
        for ext in ["png", "jpg", "jpeg", "preview.png", "preview.jpeg"]:
            if os.path.isfile(file_path_no_ext + "." + ext):
                item_image = f"{folder_name}/{file_name}.{ext}"
                break
        
        # オブジェクト形式ではなく、単純な文字列として返す
        items.append(name)
    
    return sorted(items, key=str.lower)

class SSCheckpointSelector:
    def __init__(self):
        self.preview_cache = {}

    @classmethod
    def INPUT_TYPES(cls):
        checkpoints = folder_paths.get_filename_list("checkpoints")
        populated_checkpoints = populate_items(checkpoints, "checkpoints")
        inputs = {
            "required": {
                "checkpoint_1": (populated_checkpoints,),
                "checkpoint_2": (populated_checkpoints,),
                "checkpoint_3": (populated_checkpoints,),
            },
            "optional": {
                "prev_checkpoint_stack": ("CHECKPOINT_STACK",),
            }
        }
        return inputs

    RETURN_TYPES = ("CHECKPOINT_STACK", "IMAGE", "IMAGE", "IMAGE")
    RETURN_NAMES = ("checkpoint_stack", "preview_1", "preview_2", "preview_3")
    FUNCTION = "select_checkpoints"
    CATEGORY = "🦅SS/Checkpoints"

    def get_preview_image(self, checkpoint_name):
        if checkpoint_name in self.preview_cache:
            return self.preview_cache[checkpoint_name]

        try:
            preview_path = get_preview_image_path("checkpoints", checkpoint_name)
            if preview_path:
                image = Image.open(preview_path).convert("RGB")
                image.thumbnail((256, 256), Image.LANCZOS)
                image_tensor = torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)
                self.preview_cache[checkpoint_name] = image_tensor
                return image_tensor
            else:
                return torch.zeros((1, 3, 256, 256))
        except Exception as e:
            print(f"Error loading preview image for {checkpoint_name}: {str(e)}")
            return torch.zeros((1, 3, 256, 256))

    def select_checkpoints(self, checkpoint_1, checkpoint_2, checkpoint_3, prev_checkpoint_stack=None):
        # Initialize or load previous stack
        if prev_checkpoint_stack:
            try:
                stack_data = json.loads(prev_checkpoint_stack)
                if not isinstance(stack_data, dict):
                    stack_data = {"groups": [], "total_checkpoints": 0}
            except json.JSONDecodeError:
                stack_data = {"groups": [], "total_checkpoints": 0}
        else:
            stack_data = {"groups": [], "total_checkpoints": 0}

        # Process current group
        current_group = []
        previews = []

        for checkpoint in [checkpoint_1, checkpoint_2, checkpoint_3]:
            checkpoint_name = checkpoint["content"] if isinstance(checkpoint, dict) else checkpoint
            if checkpoint_name is not None and checkpoint_name != "None":
                current_group.append(checkpoint_name)
            previews.append(self.get_preview_image(checkpoint_name))

        # Add current group to stack if not empty
        if current_group:
            stack_data["groups"].append(current_group)
            stack_data["total_checkpoints"] += len(current_group)

        return (json.dumps(stack_data), *previews)

class SSCheckpointSelector6:
    def __init__(self):
        pass # No longer need preview cache

    @classmethod
    def INPUT_TYPES(cls):
        checkpoints = folder_paths.get_filename_list("checkpoints")
        populated_checkpoints = populate_items(checkpoints, "checkpoints")
        inputs = {
            "required": {
                "checkpoint_1": (populated_checkpoints,),
                "checkpoint_2": (populated_checkpoints,),
                "checkpoint_3": (populated_checkpoints,),
                "checkpoint_4": (populated_checkpoints,),
                "checkpoint_5": (populated_checkpoints,),
                "checkpoint_6": (populated_checkpoints,),
            },
            "optional": {
                "prev_checkpoint_stack": ("CHECKPOINT_STACK",),
            }
        }
        return inputs

    RETURN_TYPES = ("CHECKPOINT_STACK", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE")
    RETURN_NAMES = ("checkpoint_stack", "preview_1", "preview_2", "preview_3", "preview_4", "preview_5", "preview_6")
    FUNCTION = "select_checkpoints"
    CATEGORY = "🦅SS/Checkpoints"

    def select_checkpoints(self, prev_checkpoint_stack=None, **kwargs):
        # Initialize or load previous stack
        if prev_checkpoint_stack:
            try:
                stack_data = json.loads(prev_checkpoint_stack)
                if not isinstance(stack_data, dict):
                    stack_data = {"groups": [], "total_checkpoints": 0}
            except json.JSONDecodeError:
                stack_data = {"groups": [], "total_checkpoints": 0}
        else:
            stack_data = {"groups": [], "total_checkpoints": 0}

        # Process current group
        current_group = []
        previews = []

        # Process all 6 checkpoints
        for key, checkpoint in kwargs.items():
            if key.startswith("checkpoint_") and checkpoint is not None:
                cp_name = checkpoint["content"] if isinstance(checkpoint, dict) else checkpoint
                if cp_name is not None and cp_name != "None":
                    current_group.append(cp_name)
                previews.append(torch.zeros((1, 3, 128, 128)))

        # Add current group to stack if not empty
        if current_group:
            stack_data["groups"].append(current_group)
            stack_data["total_checkpoints"] = stack_data.get("total_checkpoints", 0) + len(current_group)
          
        return (json.dumps(stack_data), *previews)

class SSCheckpointSelector12:
    def __init__(self):
        pass # No longer need preview cache

    @classmethod
    def INPUT_TYPES(cls):
        checkpoints = folder_paths.get_filename_list("checkpoints")
        populated_checkpoints = populate_items(checkpoints, "checkpoints")
        inputs = {
            "required": {
                "checkpoint_1": (populated_checkpoints,),
                "checkpoint_2": (populated_checkpoints,),
                "checkpoint_3": (populated_checkpoints,),
                "checkpoint_4": (populated_checkpoints,),
                "checkpoint_5": (populated_checkpoints,),
                "checkpoint_6": (populated_checkpoints,),
                "checkpoint_7": (populated_checkpoints,),
                "checkpoint_8": (populated_checkpoints,),
                "checkpoint_9": (populated_checkpoints,),
                "checkpoint_10": (populated_checkpoints,),
                "checkpoint_11": (populated_checkpoints,),
                "checkpoint_12": (populated_checkpoints,),
            },
            "optional": {
                "prev_checkpoint_stack": ("CHECKPOINT_STACK",),
            }
        }
        return inputs

    RETURN_TYPES = ("CHECKPOINT_STACK", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE", "IMAGE")
    RETURN_NAMES = ("checkpoint_stack", "preview_1", "preview_2", "preview_3", "preview_4", "preview_5", "preview_6", 
                   "preview_7", "preview_8", "preview_9", "preview_10", "preview_11", "preview_12")
    FUNCTION = "select_checkpoints"
    CATEGORY = "🦅SS/Checkpoints"

    def select_checkpoints(self, prev_checkpoint_stack=None, **kwargs):
        # Initialize or load previous stack
        if prev_checkpoint_stack:
            try:
                stack_data = json.loads(prev_checkpoint_stack)
                if not isinstance(stack_data, dict):
                    stack_data = {"groups": [], "total_checkpoints": 0}
            except json.JSONDecodeError:
                stack_data = {"groups": [], "total_checkpoints": 0}
        else:
            stack_data = {"groups": [], "total_checkpoints": 0}

        # Process current group
        current_group = []
        previews = []

        # Process all 12 checkpoints
        for i in range(1, 13):
            checkpoint = kwargs[f"checkpoint_{i}"]
            checkpoint_name = checkpoint["content"] if isinstance(checkpoint, dict) else checkpoint
            if checkpoint_name is not None and checkpoint_name != "None":
                current_group.append(checkpoint_name)
            previews.append(torch.zeros((1, 3, 128, 128)))

        # Add current group to stack if not empty
        if current_group:
            stack_data["groups"].append(current_group)
            stack_data["total_checkpoints"] = stack_data.get("total_checkpoints", 0) + len(current_group)
          
        return (json.dumps(stack_data), *previews)

class SSCheckpointLoader(CheckpointLoaderSimple):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "checkpoint_stack": ("CHECKPOINT_STACK",),
                "index": ("INT", {"default": 0, "min": 0, "max": 99999, "step": 1}),
            }
        }

    RETURN_TYPES = ("MODEL", "CLIP", "VAE", "STRING", "STRING")
    RETURN_NAMES = ("model", "clip", "vae", "checkpoint_name", "model_type")
    FUNCTION = "load_checkpoint"
    CATEGORY = "🦅SS/Checkpoints"

    def load_checkpoint(self, checkpoint_stack, index):
        try:
            stack_data = json.loads(checkpoint_stack)
            if not isinstance(stack_data, dict) or "groups" not in stack_data:
                raise ValueError("Invalid checkpoint stack format")

            # Get groups in reverse order (last added = first to process)
            groups = list(reversed(stack_data["groups"]))
            if not groups:
                raise ValueError("No checkpoint groups available")

            if index == 0:
                # Random selection from all available checkpoints, maintaining group order
                all_checkpoints = [cp for group in groups for cp in group]
                if not all_checkpoints:
                    raise ValueError("No checkpoints available")
                selected_checkpoint = self.random_select(all_checkpoints)
            else:
                selected_checkpoint = self.index_select({"groups": groups}, index)

            model, clip, vae = super().load_checkpoint(ckpt_name=selected_checkpoint)
            model_type = model.model_type if hasattr(model, 'model_type') else model.__class__.__name__
            return (model, clip, vae, selected_checkpoint, model_type)

        except Exception as e:
            print(f"Error in SSCheckpointLoader: {str(e)}")
            raise

    def index_select(self, stack_data, index):
        if not stack_data["groups"]:
            raise ValueError("No checkpoint groups available")

        # Convert 1-based index to 0-based
        idx = index - 1
        
        # Calculate target group and position
        group_size = 3  # Each selector provides up to 3 checkpoints
        target_group_idx = idx // group_size
        position_in_group = idx % group_size

        # Groups are already in reverse order from load_checkpoint
        groups = stack_data["groups"]

        # Validate group index
        if target_group_idx >= len(groups):
            raise ValueError(f"Invalid group index. Only {len(groups)} groups available")

        target_group = groups[target_group_idx]
        
        # Validate position in group
        if position_in_group >= len(target_group):
            raise ValueError(f"Invalid position in group {target_group_idx + 1}. Group only has {len(target_group)} checkpoints")

        return target_group[position_in_group]

    def random_select(self, checkpoints):
        return random.choice(checkpoints)

NODE_CLASS_MAPPINGS = {
    "SSCheckpointSelector": SSCheckpointSelector,
    "SSCheckpointSelector6": SSCheckpointSelector6,
    "SSCheckpointSelector12": SSCheckpointSelector12,
    "SSCheckpointLoader": SSCheckpointLoader,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SSCheckpointSelector": "🦅SS Checkpoint Selector",
    "SSCheckpointSelector6": "🦅SS Checkpoint Selector 6",
    "SSCheckpointSelector12": "🦅SS Checkpoint Selector 12",
    "SSCheckpointLoader": "🦅SS Checkpoint Loader",
}
