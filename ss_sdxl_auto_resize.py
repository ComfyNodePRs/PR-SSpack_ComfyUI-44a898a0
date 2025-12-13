"""
SS SDXL Auto-Resize
Automatically fit images to SD1.5 / SDXL / FLUX-friendly sizes with crop/pad options.
"""

import math
from typing import Dict, List, Tuple

import cv2
import numpy as np
import torch


class SS_SDXL_AutoResize:
    """Resize images to model-friendly resolutions with optional ratio snapping."""

    MODEL_SIZES: Dict[str, Dict[str, List[Tuple[int, int]]]] = {
        "SD1.5": {
            "1:1": [(512, 512), (640, 640), (768, 768)],
            "4:3": [(704, 528), (768, 576)],
            "3:2": [(768, 512)],
            "16:9": [(768, 432)],
            "3:4": [(528, 704), (576, 768)],
            "2:3": [(512, 768)],
            "9:16": [(432, 768)],
        },
        "SDXL": {
            "1:1": [(1024, 1024), (1280, 1280)],
            "4:3": [(1024, 768), (1152, 864), (1280, 960)],
            "3:2": [(1152, 768), (1344, 896)],
            "16:9": [(1344, 768)],
            "3:4": [(1024, 768), (1152, 864), (1280, 960)],
            "2:3": [(768, 1152), (896, 1344)],
            "9:16": [(768, 1344)],
        },
        "FLUX": {
            "1:1": [(1536, 1536), (1920, 1920)],
            "4:3": [(1536, 1152), (1920, 1440)],
            "3:2": [(1536, 1024), (1856, 1088)],
            "16:9": [(1920, 1080)],
            "3:4": [(1152, 1536), (1440, 1920)],
            "2:3": [(1024, 1536), (1088, 1856)],
            "9:16": [(1080, 1920)],
        },
    }

    MODEL_CONSTRAINTS = {
        "SD1.5": {"max": 768, "min": 432, "base": 512},
        "SDXL": {"max": 1344, "min": 768, "base": 1024},
        "FLUX": {"max": 1920, "min": 1024, "base": 1536},
    }

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "model_type": (
                    ["SDXL", "SD1.5", "FLUX"],
                    {
                        "default": "SDXL",
                        "tooltip": "Preset size ranges: SD1.5 (512-768), SDXL (768-1344), FLUX (1024-1920)",
                    },
                ),
                "auto_ratio": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "Snap to the closest standard aspect ratio for the chosen model family",
                    },
                ),
                "size_method": (
                    ["auto", "minimum", "maximum"],
                    {
                        "default": "auto",
                        "tooltip": "auto: closest area\nminimum: smallest preset\nmaximum: largest preset",
                    },
                ),
                "resize_method": (
                    ["nearest-exact", "bilinear", "bicubic", "lanczos"],
                    {"default": "lanczos"},
                ),
                "crop_mode": (
                    ["crop", "pad", "none"],
                    {
                        "default": "crop",
                        "tooltip": "crop: center crop after resize\npad: letterbox with padding\nnone: keep aspect ratio",
                    },
                ),
                "pad_color": (["black", "white", "mirror"], {"default": "black"}),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT", "INT", "STRING", "LATENT")
    RETURN_NAMES = ("image", "width", "height", "ratio", "latent")
    FUNCTION = "process"
    CATEGORY = "🦅SS/Image"

    def get_closest_ratio(self, input_ratio: float) -> Tuple[str, List[Tuple[int, int]]]:
        """Pick the closest preset ratio for the current model family."""
        min_diff = float("inf")
        closest_ratio = "1:1"
        is_portrait = input_ratio < 1.0
        compare_ratio = input_ratio if not is_portrait else 1.0 / input_ratio

        for ratio_str, sizes in self.MODEL_SIZES[self.model_type].items():
            w, h = map(int, ratio_str.split(":"))
            standard_ratio = w / h
            diff = abs(standard_ratio - compare_ratio) / compare_ratio
            if diff < min_diff:
                min_diff = diff
                closest_ratio = ratio_str

        chosen_sizes = self.MODEL_SIZES[self.model_type][closest_ratio]
        if is_portrait:
            flipped_sizes = [(h, w) for (w, h) in chosen_sizes]
            w, h = map(int, closest_ratio.split(":"))
            closest_ratio = f"{h}:{w}" if w >= h else closest_ratio
            return closest_ratio, flipped_sizes
        return closest_ratio, chosen_sizes

    def calculate_size_with_ratio(self, ratio: float, base: int, max_size: int, min_size: int) -> Tuple[int, int]:
        """Scale width/height to stay within constraints while preserving ratio."""
        if ratio >= 1.0:
            h = base
            w = int(h * ratio)
            if w > max_size:
                w = max_size
                h = int(w / ratio)
            if h < min_size:
                h = min_size
                w = int(h * ratio)
        else:
            w = base
            h = int(w / ratio)
            if h > max_size:
                h = max_size
                w = int(h * ratio)
            if w < min_size:
                w = min_size
                h = int(w / ratio)
        return w, h

    def get_optimal_size(self, input_w: int, input_h: int) -> Tuple[int, int]:
        input_ratio = input_w / input_h
        input_area = input_w * input_h
        constraints = self.MODEL_CONSTRAINTS[self.model_type]
        max_size = constraints["max"]
        min_size = constraints["min"]
        base_size = constraints["base"]

        if self.auto_ratio:
            ratio_str, possible_sizes = self.get_closest_ratio(input_ratio)
            if self.size_method == "minimum":
                return min(possible_sizes, key=lambda x: x[0] * x[1])
            if self.size_method == "maximum":
                return max(possible_sizes, key=lambda x: x[0] * x[1])
            return min(possible_sizes, key=lambda x: abs(x[0] * x[1] - input_area))

        if self.size_method == "minimum":
            return self.calculate_size_with_ratio(input_ratio, min_size, max_size, min_size)
        if self.size_method == "maximum":
            return self.calculate_size_with_ratio(input_ratio, max_size, max_size, min_size)
        return self.calculate_size_with_ratio(input_ratio, base_size, max_size, min_size)

    def process_image(
        self,
        image: torch.Tensor,
        target_size: Tuple[int, int],
        resize_method: str,
        crop_mode: str,
        pad_color: str,
    ) -> torch.Tensor:
        """Apply resize + crop/pad."""
        img = image.cpu().numpy().squeeze(0)

        resize_methods = {
            "nearest-exact": cv2.INTER_NEAREST,
            "bilinear": cv2.INTER_LINEAR,
            "bicubic": cv2.INTER_CUBIC,
            "lanczos": cv2.INTER_LANCZOS4,
        }
        interpolation = resize_methods.get(resize_method, cv2.INTER_LANCZOS4)

        pad_value = [1.0, 1.0, 1.0] if pad_color == "white" else [0.0, 0.0, 0.0]

        h, w = img.shape[:2]
        target_w, target_h = target_size

        if crop_mode == "none":
            scale = min(target_w / w, target_h / h)
            new_w = int(w * scale)
            new_h = int(h * scale)
            resized = cv2.resize(img, (new_w, new_h), interpolation=interpolation)
        elif crop_mode == "crop":
            scale = max(target_w / w, target_h / h)
            new_w = int(w * scale)
            new_h = int(h * scale)
            resized = cv2.resize(img, (new_w, new_h), interpolation=interpolation)
            start_x = (new_w - target_w) // 2
            start_y = (new_h - target_h) // 2
            resized = resized[start_y : start_y + target_h, start_x : start_x + target_w]
        else:  # pad
            scale = min(target_w / w, target_h / h)
            new_w = int(w * scale)
            new_h = int(h * scale)
            resized = cv2.resize(img, (new_w, new_h), interpolation=interpolation)

            pad_w = target_w - new_w
            pad_h = target_h - new_h
            pad_left = pad_w // 2
            pad_right = pad_w - pad_left
            pad_top = pad_h // 2
            pad_bottom = pad_h - pad_top

            if pad_color == "mirror":
                resized = cv2.copyMakeBorder(
                    resized, pad_top, pad_bottom, pad_left, pad_right, cv2.BORDER_REFLECT
                )
            else:
                resized = cv2.copyMakeBorder(
                    resized, pad_top, pad_bottom, pad_left, pad_right, cv2.BORDER_CONSTANT, value=pad_value
                )

        return torch.from_numpy(resized).unsqueeze(0)

    def process(
        self,
        image: torch.Tensor,
        model_type: str = "SDXL",
        auto_ratio: bool = False,
        size_method: str = "auto",
        resize_method: str = "lanczos",
        crop_mode: str = "crop",
        pad_color: str = "black",
    ):
        self.model_type = model_type
        self.auto_ratio = auto_ratio
        self.size_method = size_method

        h, w = image.shape[1:3]
        target_w, target_h = self.get_optimal_size(w, h)

        resized_image = self.process_image(image, (target_w, target_h), resize_method, crop_mode, pad_color)

        g = math.gcd(target_w, target_h)
        ratio = f"{target_w // g}:{target_h // g}"

        samples = torch.zeros([1, 4, target_h // 8, target_w // 8])
        latent = {"samples": samples}

        return resized_image, target_w, target_h, ratio, latent


NODE_CLASS_MAPPINGS = {
    "SS_SDXL_AutoResize": SS_SDXL_AutoResize,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SS_SDXL_AutoResize": "🦅SS SDXL Auto-Resize",
}
