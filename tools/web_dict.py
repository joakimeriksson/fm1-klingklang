#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The song-words page's dictionary (docs/words.html): every CMUdict word as the VOCODER's English speaker spells it
(tools/tts_text.py's code, without its '~'), song.py's own words (EN_LEX: KLING, KLANG) over them. A line a word:
"word code", the words in lower case, sorted.
  uv run --with cmudict tools/web_dict.py [docs/cmu-codes.txt]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tts_text  # noqa: E402
from song import EN_LEX  # noqa: E402


def main():
    import cmudict
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/cmu-codes.txt")
    words = {}
    for w, prons in cmudict.dict().items():
        if not re.fullmatch(r"[a-z][a-z']*", w):
            continue
        p = prons[0]
        c = ""
        for ph in p:
            base = ph.rstrip("012")
            if ph == "AH0":
                base = "AX"
            c += tts_text.CODE[base] + (ph[-1] if ph[-1] in "12" else "")
        words[w] = c
    for w, c in EN_LEX.items():
        words[w.lower()] = c
    out.write_text("".join(f"{w} {words[w]}\n" for w in sorted(words)))
    print(f"{out}: {len(words)} words, {out.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
