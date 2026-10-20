"""Small filesystem-path predicate for an ordinary resolved NAS UNC share."""
from pathlib import Path


def resolved_nas_unc(value):
    """Return its resolved UNC Path, or None; never accept device namespaces."""
    if not isinstance(value, (str, Path)):
        return None
    try:
        literal = Path(value)
        original = str(literal)
        if not literal.is_absolute() or original.startswith(("\\\\?\\", "\\\\.\\")):
            return None
        resolved = literal.resolve()
        text = str(resolved)
    except (OSError, RuntimeError, TypeError, ValueError):
        return None
    if not text.startswith("\\\\") or text.startswith(("\\\\?\\", "\\\\.\\")):
        return None
    parts = text[2:].split("\\")
    if (len(parts) < 2 or not parts[0] or not parts[1] or
            parts[0] in (".", "?", "??") or
            ":" in parts[0] or ":" in parts[1]):
        return None
    return resolved
