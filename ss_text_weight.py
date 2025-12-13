from typing import Tuple


class SSTextWeight:
    """Format text with an explicit weight wrapper (optionally skipping when weight is 1.0)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"multiline": False, "default": ""}),
                "weight": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 10.0, "step": 0.1}),
                "format_type": (["(text:weight)", "<text:weight>", "[text:weight]"],),
                "skip_if_default": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "prefix": ("STRING", {"default": "", "multiline": False}),
                "suffix": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING",)
    FUNCTION = "process_text"
    CATEGORY = "🦅SS/Text"

    def process_text(
        self,
        text: str,
        weight: float,
        format_type: str,
        skip_if_default: bool = True,
        prefix: str = "",
        suffix: str = "",
    ) -> Tuple[str]:
        """
        Combine text + optional prefix/suffix and wrap with a weight marker.
        """
        try:
            if not text or not text.strip():
                return ("",)

            processed_text = text.strip()
            if prefix and prefix.strip():
                processed_text = f"{prefix.strip()} {processed_text}"
            if suffix and suffix.strip():
                processed_text = f"{processed_text} {suffix.strip()}"

            if skip_if_default and abs(weight - 1.0) < 0.001:
                return (processed_text.strip(),)

            brackets = {
                "(text:weight)": ("(", ")"),
                "<text:weight>": ("<", ">"),
                "[text:weight]": ("[", "]"),
            }
            start, end = brackets[format_type]
            weighted_text = f"{start}{processed_text.strip()}:{weight:.1f}{end}"
            return (weighted_text,)
        except Exception as e:  # pragma: no cover - keep node resilient
            print(f"Error in SSTextWeight: {e}")
            return (text,)


NODE_CLASS_MAPPINGS = {"SSTextWeight": SSTextWeight}
NODE_DISPLAY_NAME_MAPPINGS = {"SSTextWeight": "🦅SS Text Weight"}
