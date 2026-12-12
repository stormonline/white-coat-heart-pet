from __future__ import annotations

import ctypes
import json
import logging
import os
import random
import sys
import tkinter as tk
import tempfile
import webbrowser
from collections import OrderedDict
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

from PIL import Image, ImageTk

from autostart import is_enabled as autostart_is_enabled
from autostart import open_folder, set_enabled as set_autostart
from character_pack import (
    CharacterPack,
    CharacterPackError,
    create_pack_from_images,
    discover_character_packs,
    import_character_pack,
    user_character_root,
    user_data_root,
)


TRANSPARENT_COLOR = "#00ff00"
COLOR_KEY_ALPHA_CUTOFF = 96
ALPHA_TABLE = tuple(255 if value >= COLOR_KEY_ALPHA_CUTOFF else 0 for value in range(256))
CACHE_BUDGET = 32 * 1024 * 1024
SETTINGS_PATH = user_data_root() / "settings.json"
APP_TITLE = "白袍智仔桌宠"
APP_VERSION = "1.0.0"
PROJECT_URL = "https://github.com/stormonline/white-coat-heart-pet"
SPEECH = {
    "heart": "送你一颗爱心 ❤️",
    "dance": "一起开心一下！",
    "heart-dance": "今天也要心情很好呀～",
    "wave": "你好！我一直在这里。",
    "jump": "好耶！",
    "sad": "休息一下也没关系。",
    "waiting": "需要我陪你一会儿吗？",
    "busy": "专注模式启动。",
    "thinking": "让我认真想一想……",
    "look-around": "我在看看周围。",
    "look-around-back": "这里也检查完啦。",
    "laugh": "哈哈，太开心了！",
    "surprised": "哇！",
    "sleepy": "有一点困了……",
    "peace-dove": "愿你今天平安、自在。",
    "dove-release": "把和平与好心情送给你！",
    "cat-companion": "小猫也来陪你啦。",
    "dog-chase": "小狗追上来啦！",
}
EMOTE_LABELS = {
    "heart": "捧心",
    "celebrate": "庆祝",
    "heart-dance": "爱心舞蹈",
    "wave": "挥手",
    "excited": "兴奋",
    "sad": "难过",
    "please": "拜托啦",
    "focused": "专注",
    "thinking": "思考",
    "laugh": "大笑",
    "surprised": "惊讶",
    "sleepy": "困倦",
    "peace-dove": "和平鸽陪伴",
    "dove-release": "放飞和平鸽",
    "cat-companion": "小猫蹭腿",
    "dog-chase": "小狗追逐",
}


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def load_settings() -> dict:
    defaults = {
        "scale": 100, "always_on_top": True, "character_id": "white-coat-heart",
        "x": None, "y": None, "ambient": True,
    }
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(saved, dict):
        return defaults
    for key, value in defaults.items():
        candidate = saved.get(key)
        if value is None:
            if type(candidate) is int:
                defaults[key] = candidate
        elif type(candidate) is type(value):
            defaults[key] = candidate
    defaults["scale"] = min(200, max(60, defaults["scale"]))
    return defaults


def save_settings(settings: dict) -> None:
    temporary = None
    try:
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=SETTINGS_PATH.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(settings, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, SETTINGS_PATH)
    except OSError:
        logging.exception("无法保存桌宠设置")
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                logging.exception("无法清理临时设置文件")


def prepare_color_key_image(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Remove semi-transparent edge pixels that blend with Tk's green color key."""
    prepared = image.convert("RGBA")
    if prepared.size != size:
        prepared = prepared.resize(size, Image.Resampling.LANCZOS)
    alpha = prepared.getchannel("A").point(ALPHA_TABLE)
    prepared.putalpha(alpha)
    return prepared


class DesktopPet:
    def __init__(self) -> None:
        enable_dpi_awareness()
        self.settings = load_settings()
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.overrideredirect(True)
        self.root.configure(bg=TRANSPARENT_COLOR)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.root.wm_attributes("-topmost", bool(self.settings["always_on_top"]))

        self.canvas = tk.Canvas(
            self.root,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(fill="both", expand=True)
        self.image_item = self.canvas.create_image(0, 0, anchor="nw")
        self.photo: ImageTk.PhotoImage | None = None
        self.image_cache: OrderedDict[Path, ImageTk.PhotoImage] = OrderedDict()
        self.displayed_path: Path | None = None
        self.failed_frames: set[Path] = set()
        self.after_id: str | None = None
        self.ambient_after_id: str | None = None
        self.animation_token = 0
        self.current_animation = ""
        self.emote_active = False
        self.frame_index = 0
        self.remaining_loops: int | None = None
        self.interaction_index = 0
        self.drag_origin: tuple[int, int, int, int] | None = None
        self.dragged = False
        self.double_clicked = False
        self.speech_window: tk.Toplevel | None = None

        packs = discover_character_packs()
        if not packs:
            raise RuntimeError("没有找到可用角色包")
        self.packs = packs
        self.pack = next(
            (item for item in packs if item.id == self.settings["character_id"]),
            packs[0],
        )
        self.settings["character_id"] = self.pack.id

        self._bind_events()
        self._apply_scale()
        self._restore_position()
        self.play_animation(self.pack.default_animation, loops=None)
        self._schedule_ambient()

    def _bind_events(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Double-Button-1>", self._double_click)
        self.canvas.bind("<Button-3>", self._show_menu)
        self.canvas.bind("<MouseWheel>", self._mouse_wheel)
        self.root.bind("<Escape>", lambda _event: self.play_animation("heart", loops=None))
        self.root.bind("<space>", lambda _event: self.play_animation("heart-dance", loops=1))
        self.root.bind("<Key-d>", lambda _event: self.play_animation("dance", loops=1))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    @property
    def scale(self) -> int:
        return int(self.settings["scale"])

    def _scaled_size(self) -> tuple[int, int]:
        width, height = self.pack.size
        factor = self.scale / 100
        return max(1, round(width * factor)), max(1, round(height * factor))

    def _apply_scale(self) -> None:
        width, height = self._scaled_size()
        self.canvas.configure(width=width, height=height)
        self.root.geometry(f"{width}x{height}")
        self.image_cache.clear()

    def _restore_position(self) -> None:
        width, height = self._scaled_size()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = self.settings.get("x")
        y = self.settings.get("y")
        if not isinstance(x, int) or not isinstance(y, int):
            x = max(0, screen_width - width - 36)
            y = max(0, screen_height - height - 76)
        x = max(0, min(x, screen_width - width))
        y = max(0, min(y, screen_height - height))
        self.root.geometry(f"+{x}+{y}")

    def _photo_for(self, path: Path) -> ImageTk.PhotoImage:
        cached = self.image_cache.get(path)
        if cached is not None:
            self.image_cache.move_to_end(path)
            return cached
        size = self._scaled_size()
        with Image.open(path) as source:
            image = prepare_color_key_image(source, size)
        photo = ImageTk.PhotoImage(image)
        # Budget decoded pixel bytes; Tk object overhead and the displayed image are extra.
        capacity = max(1, CACHE_BUDGET // (4 * size[0] * size[1]))
        while len(self.image_cache) >= capacity:
            self.image_cache.popitem(last=False)
        self.image_cache[path] = photo
        return photo

    def _display(self, path: Path) -> None:
        if path in self.failed_frames:
            return
        try:
            photo = self._photo_for(path)
        except (OSError, ValueError, Image.DecompressionBombError):
            self.failed_frames.add(path)
            logging.exception("无法加载桌宠图片：%s", path)
            return
        if photo is not self.photo:
            self.canvas.itemconfigure(self.image_item, image=photo)
            self.photo = photo
        self.displayed_path = path

    def _cancel_animation(self) -> None:
        self.animation_token += 1
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def play_animation(self, name: str, loops: int | None = 1, speak: bool = False) -> None:
        animation = self.pack.animations.get(name)
        if animation is None:
            return
        self._cancel_animation()
        self.current_animation = name
        self.emote_active = False
        self.frame_index = 0
        self.remaining_loops = loops
        token = self.animation_token
        if speak:
            self.say(SPEECH.get(name, name))
        self._advance_animation(token)

    def _advance_animation(self, token: int) -> None:
        if token != self.animation_token:
            return
        animation = self.pack.animations[self.current_animation]
        self.after_id = None
        self._display(animation.frames[self.frame_index])
        if len(animation.frames) == 1 and self.remaining_loops is None:
            return
        delay = animation.durations[self.frame_index]
        self.frame_index += 1
        if self.frame_index >= len(animation.frames):
            self.frame_index = 0
            if self.remaining_loops is not None:
                self.remaining_loops -= 1
                if self.remaining_loops <= 0:
                    self.after_id = self.root.after(delay, self._restore_default, token)
                    return
        self.after_id = self.root.after(delay, self._advance_animation, token)

    def _restore_default(self, token: int) -> None:
        if token == self.animation_token:
            self.after_id = None
            self.play_animation(self.pack.default_animation, loops=None)

    def show_emote(self, name: str, duration: int = 1600) -> None:
        path = self.pack.emotes.get(name)
        if path is None:
            return
        self._cancel_animation()
        self.emote_active = True
        self._display(path)
        self.say(SPEECH.get(name, name))
        self.after_id = self.root.after(duration, self._restore_default, self.animation_token)

    def play_next_interaction(self) -> None:
        sequence = self.pack.interaction_sequence
        if not sequence:
            return
        name = sequence[self.interaction_index % len(sequence)]
        self.interaction_index += 1
        self.play_animation(name, loops=1, speak=True)

    def play_random(self) -> None:
        choices = list(self.pack.interaction_sequence)
        if choices:
            self.play_animation(random.choice(choices), loops=1, speak=True)
        elif self.pack.emotes:
            self.show_emote(random.choice(list(self.pack.emotes)))

    def _schedule_ambient(self) -> None:
        if self.ambient_after_id is not None:
            self.root.after_cancel(self.ambient_after_id)
            self.ambient_after_id = None
        if not self.settings.get("ambient", True):
            return
        delay = random.randint(18_000, 36_000)
        self.ambient_after_id = self.root.after(delay, self._ambient_action)

    def _ambient_action(self) -> None:
        self.ambient_after_id = None
        if self.current_animation == self.pack.default_animation and not self.emote_active:
            choices = [
                name
                for name in ("thinking", "look-around", "wave", "dance", "heart-dance")
                if name in self.pack.animations
            ]
            if choices:
                self.play_animation(random.choice(choices), loops=1)
        self._schedule_ambient()

    def say(self, text: str) -> None:
        if self.speech_window is not None:
            self.speech_window.destroy()
        bubble = tk.Toplevel(self.root)
        self.speech_window = bubble
        bubble.overrideredirect(True)
        bubble.wm_attributes("-topmost", True)
        label = tk.Label(
            bubble,
            text=text,
            bg="#fff9fc",
            fg="#43283a",
            font=("Microsoft YaHei UI", 10),
            padx=10,
            pady=6,
            relief="solid",
            bd=1,
        )
        label.pack()
        bubble.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - bubble.winfo_width()) // 2)
        y = max(0, self.root.winfo_y() - bubble.winfo_height() - 6)
        bubble.geometry(f"+{x}+{y}")

        def close() -> None:
            if self.speech_window is bubble:
                self.speech_window = None
            if bubble.winfo_exists():
                bubble.destroy()

        bubble.after(2200, close)

    def _start_drag(self, event: tk.Event) -> None:
        self.root.focus_force()
        self.drag_origin = (
            event.x_root,
            event.y_root,
            self.root.winfo_x(),
            self.root.winfo_y(),
        )
        self.dragged = False

    def _drag(self, event: tk.Event) -> None:
        if self.drag_origin is None:
            return
        start_x, start_y, window_x, window_y = self.drag_origin
        dx = event.x_root - start_x
        dy = event.y_root - start_y
        if abs(dx) + abs(dy) > 4:
            self.dragged = True
        width, height = self._scaled_size()
        x = max(0, min(window_x + dx, self.root.winfo_screenwidth() - width))
        y = max(0, min(window_y + dy, self.root.winfo_screenheight() - height))
        self.root.geometry(f"+{x}+{y}")

    def _end_drag(self, _event: tk.Event) -> None:
        if self.double_clicked:
            self.double_clicked = False
        elif self.dragged:
            self.settings["x"] = self.root.winfo_x()
            self.settings["y"] = self.root.winfo_y()
            save_settings(self.settings)
        else:
            self.play_next_interaction()
        self.drag_origin = None

    def _double_click(self, _event: tk.Event) -> None:
        if "heart" not in self.pack.emotes:
            return
        self.double_clicked = True
        self.drag_origin = None
        self.show_emote("heart", duration=1800)

    def _mouse_wheel(self, event: tk.Event) -> None:
        delta = 10 if event.delta > 0 else -10
        self.set_scale(max(60, min(200, self.scale + delta)))

    def _show_menu(self, event: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=False, font=("Microsoft YaHei UI", 9))
        action_labels = {
            "heart": "捧心（默认）",
            "dance": "开心跳舞",
            "heart-dance": "爱心舞蹈",
            "wave": "挥手问好",
            "jump": "开心跳跃",
            "sad": "难过",
            "waiting": "等待陪伴",
            "busy": "专注工作",
            "thinking": "认真思考",
            "look-around": "看看周围",
            "look-around-back": "环顾另一边",
            "peace-dove": "和平鸽陪伴",
            "dove-release": "放飞和平鸽",
            "cat-companion": "小猫蹭腿",
            "dog-chase": "小狗追逐",
        }
        for name, label in action_labels.items():
            if name in self.pack.animations:
                loops = None if name == self.pack.default_animation else 1
                menu.add_command(
                    label=label,
                    command=lambda n=name, count=loops: self.play_animation(
                        n, loops=count, speak=n != self.pack.default_animation
                    ),
                )
        menu.add_command(label="随机互动", command=self.play_random)

        emote_menu = tk.Menu(menu, tearoff=False, font=("Microsoft YaHei UI", 9))
        for name in self.pack.emotes:
            emote_menu.add_command(
                label=EMOTE_LABELS.get(name, name),
                command=lambda n=name: self.show_emote(n),
            )
        menu.add_cascade(label="表情包", menu=emote_menu)
        menu.add_separator()

        size_menu = tk.Menu(menu, tearoff=False, font=("Microsoft YaHei UI", 9))
        size_var = tk.IntVar(value=self.scale)
        for scale in (75, 100, 125, 150, 175, 200):
            size_menu.add_radiobutton(
                label=f"{scale}%",
                value=scale,
                variable=size_var,
                command=lambda value=scale: self.set_scale(value),
            )
        menu.add_cascade(label=f"显示大小（当前 {self.scale}%）", menu=size_menu)

        always_var = tk.BooleanVar(value=bool(self.settings["always_on_top"]))
        menu.add_checkbutton(
            label="始终置顶",
            variable=always_var,
            command=lambda: self.set_always_on_top(always_var.get()),
        )
        startup_var = tk.BooleanVar(value=autostart_is_enabled())
        menu.add_checkbutton(
            label="开机自动启动",
            variable=startup_var,
            command=lambda: self.toggle_autostart(startup_var.get()),
        )
        ambient_var = tk.BooleanVar(value=bool(self.settings.get("ambient", True)))
        menu.add_checkbutton(
            label="随机陪伴动作",
            variable=ambient_var,
            command=lambda: self.set_ambient(ambient_var.get()),
        )
        menu.add_separator()

        character_menu = tk.Menu(menu, tearoff=False, font=("Microsoft YaHei UI", 9))
        character_var = tk.StringVar(value=self.pack.id)
        for pack in self.packs:
            character_menu.add_radiobutton(
                label=pack.name,
                value=pack.id,
                variable=character_var,
                command=lambda item=pack: self.switch_pack(item),
            )
        menu.add_cascade(label="切换角色", menu=character_menu)
        menu.add_command(label="导入角色包文件夹…", command=self.import_pack)
        menu.add_command(label="用多张图片创建角色…", command=self.create_pack)
        menu.add_command(label="打开角色目录", command=lambda: open_folder(user_character_root()))
        menu.add_separator()
        menu.add_command(label="项目主页", command=lambda: webbrowser.open(PROJECT_URL))
        menu.add_command(
            label="关于",
            command=lambda: messagebox.showinfo(
                APP_TITLE,
                f"{APP_TITLE} v{APP_VERSION}\n\n"
                "一只会捧心、跳舞和陪伴你的透明 Windows 桌宠。\n\n"
                f"{PROJECT_URL}",
            ),
        )
        menu.add_separator()
        menu.add_command(label="重置到右下角", command=self.reset_position)
        menu.add_command(label="退出", command=self.quit)
        menu.tk_popup(event.x_root, event.y_root)

    def set_scale(self, value: int) -> None:
        self.settings["scale"] = value
        self._apply_scale()
        self._restore_position()
        save_settings(self.settings)
        if self.displayed_path is not None:
            self._display(self.displayed_path)

    def set_always_on_top(self, enabled: bool) -> None:
        self.settings["always_on_top"] = enabled
        self.root.wm_attributes("-topmost", enabled)
        save_settings(self.settings)

    def toggle_autostart(self, enabled: bool) -> None:
        try:
            set_autostart(enabled)
            self.say("已开启开机启动" if enabled else "已关闭开机启动")
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"修改开机启动失败：\n{exc}")

    def set_ambient(self, enabled: bool) -> None:
        self.settings["ambient"] = enabled
        save_settings(self.settings)
        self._schedule_ambient()

    def switch_pack(self, pack: CharacterPack) -> None:
        self.failed_frames.clear()
        self.displayed_path = None
        self.pack = pack
        self.settings["character_id"] = pack.id
        self.settings["scale"] = 100
        self.interaction_index = 0
        self._apply_scale()
        self._restore_position()
        save_settings(self.settings)
        self.play_animation(pack.default_animation, loops=None)
        self.say(f"已切换到：{pack.name}")

    def _reload_packs(self, selected: CharacterPack) -> None:
        self.packs = discover_character_packs()
        pack = next((item for item in self.packs if item.id == selected.id), selected)
        self.switch_pack(pack)

    def import_pack(self) -> None:
        selected = filedialog.askdirectory(title="选择包含 manifest.json 的角色文件夹")
        if not selected:
            return
        try:
            pack = import_character_pack(Path(selected))
        except CharacterPackError as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self._reload_packs(pack)

    def create_pack(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择角色 PNG/WebP 图片",
            filetypes=[("角色图片", "*.png *.webp"), ("所有文件", "*.*")],
        )
        if not paths:
            return
        name = simpledialog.askstring(APP_TITLE, "请输入新角色名称：")
        if not name:
            return
        try:
            pack = create_pack_from_images(name, (Path(path) for path in paths))
        except CharacterPackError as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self._reload_packs(pack)

    def reset_position(self) -> None:
        self.settings["x"] = None
        self.settings["y"] = None
        self._restore_position()
        save_settings(self.settings)

    def quit(self) -> None:
        self.settings["x"] = self.root.winfo_x()
        self.settings["y"] = self.root.winfo_y()
        save_settings(self.settings)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    try:
        DesktopPet().run()
    except Exception as exc:
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_TITLE, f"启动失败：\n{exc}")
            root.destroy()
        except Exception:
            raise


if __name__ == "__main__":
    main()
