import torch
from PIL import Image, ImageDraw, ImageFont
import os
import numpy as np
from typing import Optional, Dict, Any, Union
import folder_paths

class SSImageNodeAnnotator:
    """
    A node that annotates images with text, supporting layer composition and node name display.
    """
    
    def __init__(self):
        self.font_path = self.get_default_font()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.input_node_name = None
        self.setup_fonts()
    
    def setup_fonts(self):
        """Initialize font settings and create font cache."""
        self.fonts = {}
        if not self.font_path:
            print("Warning: No suitable font found. Using default font.")
            return
        
        try:
            # Pre-cache some common font sizes
            for size in [12, 16, 20, 24, 32]:
                self.fonts[size] = ImageFont.truetype(self.font_path, size)
        except Exception as e:
            print(f"Warning: Error loading fonts: {str(e)}")
    
    def get_default_font(self):
        """Find a suitable font file with Japanese text support."""
        possible_fonts = [
            "C:/Windows/Fonts/meiryo.ttc",
            "C:/Windows/Fonts/msgothic.ttc",
            "C:/Windows/Fonts/YuGothM.ttc",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf"
        ]
        for font_path in possible_fonts:
            if os.path.exists(font_path):
                return font_path
        return None

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "font_size": ("INT", {"default": 20, "min": 1, "max": 100}),
                "text_color": (["white", "black", "red", "green", "blue", "yellow"],),
                "position": (["top", "bottom"],),
                "opacity": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1}),
                "background_opacity": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.1}),
            },
            "optional": {
                "layer_image": ("IMAGE",),
                "custom_text": ("STRING", {"default": "", "multiline": False}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "annotate_image"
    CATEGORY = "🦅SS/Image"
    
    def get_font(self, size: int) -> Optional[ImageFont.FreeTypeFont]:
        """Get a font of the specified size from cache or create new."""
        if size not in self.fonts:
            try:
                if self.font_path:
                    self.fonts[size] = ImageFont.truetype(self.font_path, size)
                else:
                    return ImageFont.load_default()
            except Exception:
                return ImageFont.load_default()
        return self.fonts.get(size)

    def get_text_color(self, color_name: str) -> tuple:
        """Convert color name to RGB tuple."""
        color_map = {
            "white": (255, 255, 255),
            "black": (0, 0, 0),
            "red": (255, 0, 0),
            "green": (0, 255, 0),
            "blue": (0, 0, 255),
            "yellow": (255, 255, 0)
        }
        return color_map.get(color_name, (255, 255, 255))

    def create_text_layer(self, size: tuple, text: str, font_size: int, 
                         color: str, position: str, opacity: float,
                         bg_opacity: float) -> Image.Image:
        """Create a transparent layer with text."""
        text_layer = Image.new('RGBA', size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer)

        try:
            font = self.get_font(font_size)
            
            # Calculate text size and position
            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            
            # Position text
            x = 10
            if position == "top":
                y = 10
            else:
                y = size[1] - text_height - 10

            # Draw text background
            padding = 5
            background_bbox = (x - padding, y - padding, 
                             x + text_width + padding, y + text_height + padding)
            draw.rectangle(background_bbox, fill=(0, 0, 0, int(255 * bg_opacity)))
            
            # Draw text
            rgb_color = self.get_text_color(color)
            draw.text((x, y), text, fill=(*rgb_color, int(255 * opacity)), font=font)

            return text_layer

        except Exception as e:
            print(f"Error creating text layer: {str(e)}")
            return text_layer

    def annotate_image(self, image: torch.Tensor, font_size: int = 20, 
                      text_color: str = "white", position: str = "bottom", 
                      opacity: float = 1.0, background_opacity: float = 0.5,
                      layer_image: Optional[torch.Tensor] = None,
                      custom_text: str = "") -> tuple:
        """
        Annotate the input image with text and optional layer composition.
        """
        try:
            batch_size = image.shape[0]
            annotated_images = []

            for i in range(batch_size):
                # Convert torch tensor to PIL Image
                img = image[i].cpu().numpy()
                img = (img * 255).astype(np.uint8)
                img = np.transpose(img, (1, 2, 0))
                pil_image = Image.fromarray(img).convert('RGBA')

                # Create text
                text = custom_text if custom_text else "Input Node"
                
                # Create text layer
                text_layer = self.create_text_layer(
                    pil_image.size, text, font_size, text_color, 
                    position, opacity, background_opacity
                )

                # Composite images
                if layer_image is not None:
                    layer = layer_image[i].cpu().numpy()
                    layer = (layer * 255).astype(np.uint8)
                    layer = np.transpose(layer, (1, 2, 0))
                    layer_pil = Image.fromarray(layer).convert('RGBA')
                    
                    composite = Image.alpha_composite(pil_image, layer_pil)
                    composite = Image.alpha_composite(composite, text_layer)
                else:
                    composite = Image.alpha_composite(pil_image, text_layer)

                composite = composite.convert('RGB')
                
                # Convert back to torch tensor
                img_np = np.array(composite).astype(np.float32) / 255.0
                img_np = np.transpose(img_np, (2, 0, 1))
                annotated_images.append(torch.from_numpy(img_np).to(self.device))

            return (torch.stack(annotated_images),)

        except Exception as e:
            print(f"Error in image annotation: {str(e)}")
            return (image,)

# Node registration
NODE_CLASS_MAPPINGS = {
    "SSImageNodeAnnotator": SSImageNodeAnnotator
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SSImageNodeAnnotator": "🦅SS Image Annotator"
}
