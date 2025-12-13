# SSFilter - ComfyUI custom node (fixed for 2025+ UI)
# - Stabilizes widget order & serialization
# - Replaces `forceInput` with `defaultInput`
# - Robust text filtering pipeline for tag/prompt style inputs
#
# Node name: SSFilter (🦅SS Filter)
# Returns: filtered string
#
# MIT License (c) 2025 sS (author). You may reuse with attribution.

import re
from typing import List, Tuple, Iterable


class SSFilter:
    """
    Text filter node for ComfyUI.
    Fixes the recent UI issue where widgets could shift one position upward after reload,
    by avoiding `forceInput` on the main text param and keeping a stable key order.
    """

    # ---------- UI definition ----------
    @classmethod
    def INPUT_TYPES(cls):
        # IMPORTANT: keep dict literal order fixed to ensure stable widget order
        return {
            "required": {
                "input_text": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "defaultInput": True,
                        "placeholder": "comma- or space-separated tags / text",
                    },
                ),
            },
            "optional": {
                "clean_comma": ("BOOLEAN", {"default": True}),
                "underscore_to_space": ("BOOLEAN", {"default": False}),
                "output_range": ("STRING", {"default": "0:"}),
                "ng_words": ("STRING", {"multiline": True, "default": ""}),
                "ng_related": ("BOOLEAN", {"default": False}),
                "ng_exact": ("BOOLEAN", {"default": False}),
                "ng_erase_only": ("BOOLEAN", {"default": False}),
                "ng_word_split_by_space": ("BOOLEAN", {"default": True}),
                "case_convert": (["none", "lower", "upper", "title"], {"default": "none"}),
                "remove_dupes": ("BOOLEAN", {"default": False}),
                "min_word_len": ("INT", {"default": 0, "min": 0, "max": 9999}),
                "drop_indices": ("STRING", {"default": ""}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("output_text",)
    FUNCTION = "run"
    CATEGORY = "🦅SS/Text"

    # ---------- execution ----------
    def run(
        self,
        input_text: str,
        clean_comma: bool = True,
        underscore_to_space: bool = False,
        output_range: str = "0:",
        ng_words: str = "",
        ng_related: bool = False,
        ng_exact: bool = False,
        ng_erase_only: bool = False,
        ng_word_split_by_space: bool = True,
        case_convert: str = "none",
        remove_dupes: bool = False,
        min_word_len: int = 0,
        drop_indices: str = "",
    ) -> Tuple[str]:
        text = input_text or ""

        if underscore_to_space:
            text = text.replace("_", " ")

        tokens = self._tokenize(text)

        ng_list = self._split_ng(ng_words, by_space=ng_word_split_by_space)

        tokens = self._apply_min_len(tokens, min_word_len)
        tokens = self._apply_drop_indices(tokens, drop_indices)
        if ng_list:
            if ng_erase_only:
                tokens = self._erase_ng(tokens, ng_list, ng_exact=ng_exact, ng_related=ng_related)
                tokens = [self._normalize_spacing(t) for t in tokens if t.strip()]  # drop empty tokens after erasing
            else:
                tokens = self._drop_ng(tokens, ng_list, ng_exact=ng_exact, ng_related=ng_related)

        tokens = self._apply_case(tokens, case_convert)

        if remove_dupes:
            seen = set()
            deduped = []
            for t in tokens:
                key = t.lower().strip()
                if key and key not in seen:
                    seen.add(key)
                    deduped.append(t)
            tokens = deduped

        tokens = self._apply_slice(tokens, output_range)

        if clean_comma:
            tokens = [self._normalize_spacing(t) for t in tokens if t.strip()]
        out = ", ".join([t for t in tokens if t.strip()])

        return (out,)

    # ---------- internal utilities ----------
    import re as _re  # to ensure availability if Comfy sandboxes re
    _split_delim = _re.compile(r"[,\n]+")
    _space_re = _re.compile(r"\s+")
    _comma_space_re = _re.compile(r"\s*,\s*")

    def _tokenize(self, text: str) -> List[str]:
        """
        Split by commas if present; otherwise split on whitespace.
        Examples:
            "a, b,  c" -> ["a", "b", "c"]
            "a   b c"  -> ["a", "b", "c"]
        """
        if "," in text:
            parts = [p.strip() for p in self._comma_space_re.split(text)]
        else:
            parts = [p.strip() for p in self._space_re.split(text)]
        return [p for p in parts if p]

    def _split_ng(self, ng_words: str, by_space: bool) -> List[str]:
        """Create NG list by splitting on spaces or commas/newlines."""
        s = (ng_words or "").strip()
        if not s:
            return []
        if by_space:
            raw = re.split(r"\s+", s)
        else:
            raw = self._split_delim.split(s)
        return [w.strip() for w in raw if w.strip()]

    def _apply_min_len(self, tokens: List[str], n: int) -> List[str]:
        if n <= 0:
            return tokens
        return [t for t in tokens if len(t.strip()) >= n]

    def _apply_drop_indices(self, tokens: List[str], spec: str) -> List[str]:
        if not spec.strip():
            return tokens
        drop = self._parse_index_spec(spec)  # 0-based indices to drop
        return [t for i, t in enumerate(tokens) if i not in drop]

    def _parse_index_spec(self, spec: str) -> set:
        """
        "0,2,5-7" -> {0, 2, 5, 6, 7}
        """
        out = set()
        for part in spec.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                try:
                    a = int(a.strip()); b = int(b.strip())
                    if a <= b:
                        out.update(range(a, b + 1))
                except ValueError:
                    pass
            else:
                try:
                    out.add(int(part))
                except ValueError:
                    pass
        return out

    def _erase_ng(self, tokens: List[str], ng_list: List[str], *, ng_exact: bool, ng_related: bool) -> List[str]:
        """
        Remove NG words from inside each token (token remains).
        exact: whole-word match only
        related: substring match when not using exact
        """
        do_related = ng_related and not ng_exact
        out = []
        for t in tokens:
            s = t
            for w in ng_list:
                if ng_exact:
                    s = re.sub(rf"\b{re.escape(w)}\b", "", s, flags=re.IGNORECASE)
                elif do_related:
                    s = re.sub(re.escape(w), "", s, flags=re.IGNORECASE)
                else:
                    s = re.sub(rf"\b{re.escape(w)}\b", "", s, flags=re.IGNORECASE)
            out.append(s)
        return out

    def _drop_ng(self, tokens: List[str], ng_list: List[str], *, ng_exact: bool, ng_related: bool) -> List[str]:
        """
        Drop tokens that match NG list (exact or substring).
        """
        out = []
        for t in tokens:
            t_stripped = t.strip()
            t_low = t_stripped.lower()
            hit = False
            for w in ng_list:
                w_low = w.lower()
                if ng_exact or (not ng_exact and not ng_related):
                    if t_low == w_low:
                        hit = True; break
                elif ng_related:
                    if w_low in t_low:
                        hit = True; break
            if not hit:
                out.append(t)
        return out

    def _apply_case(self, tokens: List[str], mode: str) -> List[str]:
        if mode == "lower":
            return [t.lower() for t in tokens]
        if mode == "upper":
            return [t.upper() for t in tokens]
        if mode == "title":
            return [t.title() for t in tokens]
        return tokens

    def _normalize_spacing(self, s: str) -> str:
        # Collapse spaces, remove surrounding commas/spaces
        s2 = re.sub(r"\s+", " ", s).strip()
        s2 = s2.strip(",")
        return s2

    def _apply_slice(self, tokens: List[str], range_str: str) -> List[str]:
        """Python slice-style range string (e.g. '1:5', '0:', '-10:')."""
        s = (range_str or "").strip()
        if not s:
            return tokens
        if ":" not in s:
            try:
                idx = int(s)
                return [tokens[idx]] if -len(tokens) <= idx < len(tokens) else []
            except Exception:
                return tokens
        try:
            start_str, end_str = (s.split(":", 1) + [""])[:2]
            start = int(start_str) if start_str else None
            end = int(end_str) if end_str else None
            return tokens[start:end]
        except Exception:
            return tokens

# ----- ComfyUI registration -----
NODE_CLASS_MAPPINGS = {"SSFilter": SSFilter}
NODE_DISPLAY_NAME_MAPPINGS = {"SSFilter": "🦅SS Filter"}
