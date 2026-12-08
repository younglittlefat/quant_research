"""Check Markdown encoding, local destinations and source line references."""
import argparse
import codecs
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


def destinations(tokens):
    for token in tokens:
        if token.type == "link_open":
            yield token.attrGet("href")
        elif token.type == "image":
            yield token.attrGet("src")
        if token.children:
            yield from destinations(token.children)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    markdown = MarkdownIt().enable("table")
    if args.staged:
        # The index also decides whether a destination exists in this commit.
        names = subprocess.check_output(["git", "ls-files", "-z"]).decode("utf-8").split("\0")
        indexed = set(names)

    def exists(path):
        if not args.staged:
            return path.exists()
        if not path.is_relative_to(root):
            return False
        name = path.relative_to(root).as_posix()
        return name in indexed or name == "." or any(p.startswith(name + "/") for p in names)

    def read(path):
        if args.staged:
            return subprocess.check_output(["git", "show", ":" + path.relative_to(root).as_posix()])
        return path.read_bytes()

    @lru_cache(maxsize=None)
    def lines(path):
        return len(read(path).splitlines())

    passed = True
    for path in args.files:
        try:
            doc = path.resolve()
            data = read(doc)
            if data.startswith(codecs.BOM_UTF8):
                raise ValueError("UTF-8 BOM")
            for href in destinations(markdown.parse(data.decode("utf-8"))):
                url = urlsplit(href)
                if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                    continue
                target = (doc.parent / unquote(url.path)).resolve()
                if not exists(target):
                    raise ValueError(f"missing link target {href}")
                location = re.fullmatch(r"L(\d+)(?:-L(\d+))?", url.fragment)
                if location:
                    first, last = location.groups()
                    if not 1 <= int(first) <= int(last or first) <= lines(target):
                        raise ValueError(f"line reference out of range {href}")
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
