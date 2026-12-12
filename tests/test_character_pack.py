from __future__ import annotations

import sys
import unittest
from pathlib import Path

from PIL import Image

from app import DesktopPet, prepare_color_key_image
from character_pack import load_character_pack


ROOT = Path(__file__).resolve().parents[1]
PACK_ROOT = ROOT / "characters" / "white-coat-heart"


class CharacterPackTests(unittest.TestCase):
    def test_builtin_pack_is_complete(self) -> None:
        pack = load_character_pack(PACK_ROOT)
        self.assertEqual(pack.id, "white-coat-heart")
        self.assertEqual(pack.size, (192, 208))
        self.assertEqual(pack.default_animation, "heart")
        self.assertGreaterEqual(len(pack.animations), 15)
        self.assertGreaterEqual(len(pack.emotes), 16)
        self.assertEqual(pack.animations["heart"].frames, (pack.emotes["heart"],))
        self.assertEqual(len(pack.animations["dog-chase"].frames), 4)
        self.assertEqual(pack.interaction_sequence[:2], ("cat-companion", "dog-chase"))
        self.assertIn("peace-dove", pack.interaction_sequence)
        self.assertIn("dove-release", pack.interaction_sequence)

    def test_default_frame_contains_transparency_and_visible_pet(self) -> None:
        pack = load_character_pack(PACK_ROOT)
        frame = pack.animations[pack.default_animation].frames[0]
        with Image.open(frame).convert("RGBA") as image:
            alpha = image.getchannel("A")
            histogram = alpha.histogram()
            self.assertGreater(histogram[0], 1_000)
            self.assertGreater(sum(histogram[1:]), 5_000)
            self.assertEqual(image.size, (192, 208))

    def test_generated_emotes_are_transparent_192_by_208(self) -> None:
        pack = load_character_pack(PACK_ROOT)
        for name in (
            "laugh",
            "surprised",
            "sleepy",
            "heart",
            "peace-dove",
            "dove-release",
            "cat-companion",
            "dog-chase",
        ):
            with Image.open(pack.emotes[name]).convert("RGBA") as image:
                self.assertEqual(image.size, (192, 208))
                corners = (
                    image.getpixel((0, 0))[3],
                    image.getpixel((191, 0))[3],
                    image.getpixel((0, 207))[3],
                    image.getpixel((191, 207))[3],
                )
                self.assertEqual(corners, (0, 0, 0, 0))

    def test_runtime_frames_have_no_semitransparent_color_key_fringe(self) -> None:
        pack = load_character_pack(PACK_ROOT)
        frame = pack.animations[pack.default_animation].frames[0]
        with Image.open(frame) as image:
            prepared = prepare_color_key_image(image, pack.size)
        alpha_values = set(prepared.getchannel("A").getdata())
        self.assertLessEqual(alpha_values, {0, 255})

    @unittest.skipUnless(sys.platform == "win32", "requires Windows Tk window attributes")
    def test_desktop_runtime_starts_with_heart_and_switches_interaction(self) -> None:
        pet = DesktopPet()
        pet.root.withdraw()
        self.assertIsNone(pet.after_id)
        try:
            self.assertEqual(pet.pack.id, "white-coat-heart")
            self.assertEqual(pet.current_animation, "heart")
            self.assertEqual(pet._scaled_size(), (192, 208))
            self.assertTrue(pet.canvas.bind("<Button-3>"))
            pet.play_next_interaction()
            self.assertEqual(pet.current_animation, "cat-companion")
            pet.play_next_interaction()
            self.assertEqual(pet.current_animation, "dog-chase")
            pet.show_emote("laugh")
            self.assertIsNotNone(pet.photo)
        finally:
            pet._cancel_animation()
            if pet.ambient_after_id:
                pet.root.after_cancel(pet.ambient_after_id)
            pet.root.destroy()


if __name__ == "__main__":
    unittest.main()
