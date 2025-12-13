#!/usr/bin/env python3
"""
Utility script to clear common ComfyUI cache/output folders.
Run from inside your ComfyUI install (or any child directory).
"""

import glob
import os
import shutil
from pathlib import Path


def clear_comfyui_cache():
    print("=== Clearing ComfyUI cache ===")

    cache_dirs = [
        "temp",
        "output",
        "__pycache__",
        ".cache",
        "web/cache",
        "custom_nodes/__pycache__",
    ]

    # Walk upward a few levels to find the ComfyUI root (heuristic)
    comfyui_root = Path(__file__).resolve().parent
    for _ in range(5):
        if (comfyui_root / "main.py").exists() or (comfyui_root / "server.py").exists():
            break
        parent = comfyui_root.parent
        if parent == comfyui_root:
            break
        comfyui_root = parent

    print(f"ComfyUI root: {comfyui_root}")

    for cache_dir in cache_dirs:
        cache_path = comfyui_root / cache_dir
        if cache_path.exists():
            try:
                if cache_path.is_dir():
                    shutil.rmtree(cache_path)
                else:
                    cache_path.unlink()
                print(f"Removed: {cache_path}")
            except Exception as exc:
                print(f"Failed to remove {cache_path}: {exc}")

    for pyc_file in glob.glob(str(comfyui_root / "**" / "*.pyc"), recursive=True):
        try:
            Path(pyc_file).unlink()
            print(f"Removed: {pyc_file}")
        except Exception as exc:
            print(f"Failed to remove {pyc_file}: {exc}")

    print("Done. Restart ComfyUI if it is running.")


if __name__ == "__main__":
    clear_comfyui_cache()
