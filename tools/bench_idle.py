"""Compare controller timer/repaint counts, not CPU time or Windows performance."""
from __future__ import annotations

import argparse
import heapq
import sys
from collections import OrderedDict
from pathlib import Path


class Clock:
    now = 0
    scheduled = 0
    fired = 0

    def __init__(self):
        self.pending = []

    def after(self, delay, callback, *args):
        self.scheduled += 1
        heapq.heappush(self.pending, (self.now + delay, self.scheduled, callback, args))
        return self.scheduled

    def advance(self, milliseconds):
        while self.pending and self.pending[0][0] <= milliseconds:
            self.now, _, callback, args = heapq.heappop(self.pending)
            self.fired += 1
            callback(*args)


class Canvas:
    paints = 0

    def itemconfigure(self, _item, **_options):
        self.paints += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from app import DesktopPet
    from character_pack import load_character_pack

    pet = DesktopPet.__new__(DesktopPet)
    pet.pack = load_character_pack(args.source / "characters" / "white-coat-heart")
    pet.root, pet.canvas, pet.image_item = Clock(), Canvas(), 0
    pet.settings = {"scale": 100, "ambient": False}
    pet.after_id = None
    pet.animation_token = 0
    pet.failed_frames = set()
    pet.displayed_path = pet.photo = None
    pet.image_cache = OrderedDict()
    image = object()
    pet._photo_for = lambda _path: image
    pet.play_animation(pet.pack.default_animation, loops=None)
    pet.root.advance(args.seconds * 1000)
    print(
        f"{args.seconds}s: timers scheduled={pet.root.scheduled}, fired={pet.root.fired}, "
        f"canvas submissions={pet.canvas.paints} (includes initial frame)"
    )


if __name__ == "__main__":
    main()
