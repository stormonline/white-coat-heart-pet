from __future__ import annotations

import json
import os
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

import app
import character_pack as packs


BUILTIN = Path(__file__).resolve().parents[1] / "characters" / "white-coat-heart"


def controller() -> app.DesktopPet:
    pet = app.DesktopPet.__new__(app.DesktopPet)
    pet.pack = packs.load_character_pack(BUILTIN)
    pet.settings = {"scale": 100, "ambient": True}
    pet.root = Mock()
    pet.canvas = Mock()
    pet.image_item = 0
    pet.photo = None
    pet.image_cache = OrderedDict()
    pet.failed_frames = set()
    pet.displayed_path = None
    pet.after_id = pet.ambient_after_id = None
    pet.animation_token = 0
    pet.interaction_index = 0
    pet.double_clicked = pet.dragged = False
    pet.drag_origin = None
    pet._photo_for = Mock(side_effect=lambda _: object())
    pet.say = Mock()
    return pet


class ControllerTests(unittest.TestCase):
    def test_static_default_never_schedules_repeated_paint(self):
        pet = controller()
        pet.play_animation("heart", loops=None)
        pet.canvas.itemconfigure.assert_called_once()
        pet.root.after.assert_not_called()

    def test_one_frame_one_shot_reports_completion(self):
        pet = controller()
        pet.play_animation("heart", loops=1)
        delay, callback, token = pet.root.after.call_args.args
        self.assertEqual(delay, 800)
        pet.root.after.reset_mock()
        callback(token)
        pet.root.after.assert_not_called()
        self.assertEqual(pet.current_animation, "heart")

    def test_multi_frame_still_advances(self):
        pet = controller()
        pet.play_animation("dog-chase", loops=None)
        first = pet.displayed_path
        delay, callback, token = pet.root.after.call_args.args
        self.assertEqual(delay, pet.pack.animations["dog-chase"].durations[0])
        callback(token)
        self.assertNotEqual(pet.displayed_path, first)
        self.assertEqual(pet.root.after.call_count, 2)

    def test_double_click_heart_survives_second_mouse_release(self):
        pet = controller()
        pet.play_animation("heart", loops=None)
        pet._double_click(None)
        pet._end_drag(None)
        self.assertTrue(pet.emote_active)
        self.assertEqual(pet.displayed_path, pet.pack.emotes["heart"])
        self.assertEqual(pet.interaction_index, 0)

    def test_resize_preserves_the_visible_frame_or_emote(self):
        pet = controller()
        pet.play_animation("dog-chase")
        for show_emote in (False, True):
            if show_emote:
                pet.show_emote("laugh")
            visible = pet.displayed_path
            with patch.object(app, "save_settings"), patch.object(pet, "_restore_position"):
                pet.set_scale(125)
            self.assertEqual(pet.displayed_path, visible)
            pet._photo_for.assert_called_with(visible)

    def test_ambient_does_not_interrupt_emote_using_idle_image(self):
        pet = controller()
        pet.play_animation("heart", loops=None)
        pet.show_emote("heart")
        with patch.object(pet, "play_animation") as play:
            pet._ambient_action()
        play.assert_not_called()

    def test_cached_frame_does_not_repaint(self):
        pet = controller()
        pet._photo_for.side_effect = None
        pet._photo_for.return_value = object()
        path = pet.pack.emotes["heart"]
        pet._display(path)
        pet._display(path)
        pet.canvas.itemconfigure.assert_called_once()


class StorageTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        env = patch.dict(os.environ, {"APPDATA": scratch.name})
        env.start()
        self.addCleanup(env.stop)

    def test_bad_settings_fields_do_not_crash_startup(self):
        path = self.root / "settings.json"
        path.write_text('{"scale":"oops","x":true,"ambient":false}', encoding="utf-8")
        with patch.object(app, "SETTINGS_PATH", path):
            self.assertEqual(app.load_settings()["scale"], 100)
            self.assertIsNone(app.load_settings()["x"])
            self.assertIs(app.load_settings()["ambient"], False)
            app.save_settings({"scale": 125})
            self.assertEqual(json.loads(path.read_text()), {"scale": 125})

    def test_broken_pack_does_not_hide_valid_packages(self):
        folder = packs.user_character_root() / "broken"
        folder.mkdir()
        (folder / "manifest.json").write_text('{"id":"broken","name":"坏","canvas":[]}', encoding="utf-8")
        self.assertIn("white-coat-heart", [item.id for item in packs.discover_character_packs()])
        with self.assertRaises(packs.CharacterPackError):
            packs.load_character_pack(folder)

    def test_duplicate_import_keeps_built_in_and_both_copies(self):
        first = packs.import_character_pack(BUILTIN)
        second = packs.import_character_pack(BUILTIN)
        self.assertEqual(first.id, "white-coat-heart-2")
        self.assertEqual(second.id, "white-coat-heart-3")
        self.assertEqual(
            {item.id for item in packs.discover_character_packs()},
            {"white-coat-heart", first.id, second.id},
        )

    def test_failed_creation_leaves_no_partial_pack(self):
        good, bad = self.root / "good.png", self.root / "bad.png"
        Image.new("RGBA", (64, 64)).save(good)
        bad.write_bytes(b"not an image")
        with self.assertRaises(packs.CharacterPackError):
            packs.create_pack_from_images("x", [good, bad])
        self.assertEqual(list(packs.user_character_root().iterdir()), [])
        pack = packs.create_pack_from_images("x", [good])
        self.assertEqual(pack.id, "pet-x")
        self.assertEqual(pack.emotes["表情 1"], pack.animations["idle"].frames[0])

    def test_cache_evicts_least_recent_frame(self):
        pet = controller()
        pet._photo_for = app.DesktopPet._photo_for.__get__(pet)
        paths = list(pet.pack.emotes.values())[:3]
        frame_bytes = 192 * 208 * 4
        with patch.object(app.ImageTk, "PhotoImage", side_effect=lambda _: object()):
            with patch.object(app, "CACHE_BUDGET", 2 * frame_bytes):
                for path in (*paths[:2], paths[0], paths[2]):
                    pet._photo_for(path)
        self.assertEqual(list(pet.image_cache), [paths[0], paths[2]])
