import glob
import os
import time
from typing import List

import numpy as np
import torch
from PIL import Image, ImageOps

import folder_paths


def get_file_time(file_path: str) -> float:
    """Return the freshest timestamp (created/modified)."""
    try:
        return max(os.path.getctime(file_path), os.path.getmtime(file_path))
    except Exception as exc:
        print(f"[SS LastSavedImage] Failed to read timestamp for {file_path}: {exc}")
        return 0


def pil2tensor(image: Image.Image) -> torch.Tensor:
    image = image.convert("RGB")
    return torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)


def load_image(image_path: str) -> torch.Tensor:
    """Load an image safely and normalize to a Comfy tensor."""
    image = Image.open(image_path)
    if getattr(image, "is_animated", False):
        image.seek(0)
    image = ImageOps.exif_transpose(image)
    return pil2tensor(image)


class SavedImageLoaderNode:
    """Load the newest (or Nth newest) image from a directory."""

    def __init__(self):
        self.last_trigger = None

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": (
                    "STRING",
                    {"default": folder_paths.get_output_directory(), "multiline": False},
                ),
                "index": ("INT", {"default": 0, "min": 0, "max": 999}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
            },
            "optional": {
                "include_subfolders": ("BOOLEAN", {"default": True}),
                "filename_filter": ("STRING", {"default": "", "multiline": False}),
            },
            "hidden": {
                "file_pattern": (
                    "STRING",
                    {
                        "default": "*.png;*.jpg;*.jpeg;*.webp;*.gif;*.bmp;*.tiff;*.tif;*.mp4;*.avi;*.mov;*.wmv;*.flv;*.mkv"
                    },
                )
            },
        }

    RETURN_TYPES = ("IMAGE", "INT")
    RETURN_NAMES = ("image", "seed")
    FUNCTION = "get_image_by_index"
    CATEGORY = "🦅SS/Tools"

    @classmethod
    def VALIDATE_INPUTS(cls, *args, **kwargs):
        # Always re-run so the newest image is picked up
        return True

    def _collect_files(self, folder_path: str, patterns: List[str], include_subfolders: bool) -> List[str]:
        files: List[str] = []
        for pattern in patterns:
            pattern = pattern.strip()
            if not pattern:
                continue
            search_pattern = os.path.join(folder_path, "**", pattern) if include_subfolders else os.path.join(folder_path, pattern)
            files.extend(glob.glob(search_pattern, recursive=include_subfolders))
        return files

    def get_image_by_index(
        self,
        folder_path: str,
        index: int = 0,
        seed: int = 0,
        include_subfolders: bool = True,
        filename_filter: str = "",
        file_pattern: str = "*.png;*.jpg;*.jpeg;*.webp;*.gif;*.bmp;*.tiff;*.tif;*.mp4;*.avi;*.mov;*.wmv;*.flv;*.mkv",
    ):
        current_seed = seed if seed != 0 else int(time.time() * 1000)
        unique_path = f"{folder_path}#{current_seed}"
        if unique_path != self.last_trigger:
            self.last_trigger = unique_path

        if not os.path.isdir(folder_path):
            raise ValueError(f"Folder not found: {folder_path}")

        patterns = file_pattern.split(";")
        all_files = self._collect_files(folder_path, patterns, include_subfolders)

        if filename_filter:
            all_files = [f for f in all_files if filename_filter.lower() in os.path.basename(f).lower()]

        if not all_files:
            raise ValueError(f"No images found in {folder_path}. Patterns: {file_pattern} Filter: '{filename_filter}'")

        sorted_files = sorted(all_files, key=get_file_time, reverse=True)

        if index >= len(sorted_files):
            raise ValueError(f"Index {index} out of range. Available files: {len(sorted_files)}")

        target_file = sorted_files[index]
        file_time = get_file_time(target_file)
        print(f"[SS LastSavedImage] Loaded: {os.path.basename(target_file)} (saved at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(file_time))})")
        print(f"[SS LastSavedImage] Index: {index}/{len(sorted_files) - 1}")

        img = load_image(target_file)
        return img, current_seed


NODE_CLASS_MAPPINGS = {"SSSavedImageLoader": SavedImageLoaderNode}
NODE_DISPLAY_NAME_MAPPINGS = {"SSSavedImageLoader": "🦅SS Last Saved Image"}
WEB_DIRECTORY = "./js"
__version__ = "1.0"
