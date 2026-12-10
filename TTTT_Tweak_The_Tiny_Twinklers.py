"""
TTTT – Tweak The Tiny Twinklers: reduce and tame stars with a catalogue protection mask,
optional star glow (Siril >= 1.4, sirilpy). (formerly StarBeautifier)

In Siril: Scripts -> Python scripts -> TTTT_Tweak_The_Tiny_Twinklers
Load a star image (e.g. from StarNet) that is plate-solved, then start the script.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from tttt.star_beautifier import main  # noqa: E402

if __name__ == "__main__":
    main()
