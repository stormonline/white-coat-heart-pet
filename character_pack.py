from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image


APP_FOLDER = "WhiteCoatHeartPet"
MANIFEST_NAME = "manifest.json"


def bundled_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def user_data_root() -> Path:
    import os

    base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    return base / APP_FOLDER


def user_character_root() -> Path:
    path = user_data_root() / "characters"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass(frozen=True)
class Animation:
    name: str
    frames: tuple[Path, ...]
    durations: tuple[int, ...]
    loop: bool = True


@dataclass(frozen=True)
class CharacterPack:
    id: str
    name: str
    root: Path
    canvas_width: int
    canvas_height: int
    default_animation: str
    interaction_sequence: tuple[str, ...]
    animations: dict[str, Animation]
    emotes: dict[str, Path]

    @property
    def size(self) -> tuple[int, int]:
        return self.canvas_width, self.canvas_height


class CharacterPackError(ValueError):
    pass


def _safe_relative(root: Path, value: str) -> Path:
    candidate = (root / value).resolve()
    root_resolved = root.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise CharacterPackError(f"角色资源路径越界：{value}")
    return candidate


def _image_size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as image:
            return image.size
    except Exception as exc:
        raise CharacterPackError(f"无法读取图片：{path.name}") from exc


def load_character_pack(folder: Path) -> CharacterPack:
    try:
        return _load_character_pack(folder)
    except CharacterPackError:
        raise
    except (AttributeError, OSError, RuntimeError, TypeError, ValueError, OverflowError) as exc:
        raise CharacterPackError(f"角色清单内容无效：{folder.name}") from exc


def _load_character_pack(folder: Path) -> CharacterPack:
    folder = folder.resolve()
    manifest_path = folder / MANIFEST_NAME
    if not manifest_path.is_file():
        raise CharacterPackError(f"缺少 {MANIFEST_NAME}：{folder}")

    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise CharacterPackError(f"角色清单不是有效 UTF-8 JSON：{manifest_path}") from exc

    pack_id = str(payload.get("id", "")).strip()
    name = str(payload.get("name", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,63}", pack_id):
        raise CharacterPackError("角色 id 只能包含小写字母、数字、点、横线和下划线")
    if not name:
        raise CharacterPackError("角色名称不能为空")

    canvas = payload.get("canvas", {})
    width = int(canvas.get("width", 192))
    height = int(canvas.get("height", 208))
    if not 64 <= width <= 1024 or not 64 <= height <= 1024:
        raise CharacterPackError("角色画布尺寸必须在 64–1024 像素之间")

    sizes: dict[Path, tuple[int, int]] = {}

    def image_size(path: Path) -> tuple[int, int]:
        if path not in sizes:
            sizes[path] = _image_size(path)
        return sizes[path]

    animations: dict[str, Animation] = {}
    for animation_name, spec in payload.get("animations", {}).items():
        frame_values = tuple(str(item) for item in spec.get("frames", []))
        if not frame_values:
            raise CharacterPackError(f"动作 {animation_name} 没有帧")
        frames = tuple(_safe_relative(folder, item) for item in frame_values)
        for frame in frames:
            if not frame.is_file():
                raise CharacterPackError(f"动作 {animation_name} 缺少图片：{frame.name}")
            if image_size(frame) != (width, height):
                raise CharacterPackError(
                    f"图片尺寸不一致：{frame.name}，需要 {width}×{height}"
                )

        durations = tuple(int(item) for item in spec.get("durations", []))
        if not durations:
            durations = tuple(180 for _ in frames)
        if len(durations) == 1:
            durations = durations * len(frames)
        if len(durations) != len(frames):
            raise CharacterPackError(f"动作 {animation_name} 的时长数量与帧数不同")
        if any(duration < 40 or duration > 10_000 for duration in durations):
            raise CharacterPackError(f"动作 {animation_name} 的帧时长超出范围")

        animations[animation_name] = Animation(
            name=animation_name,
            frames=frames,
            durations=durations,
            loop=bool(spec.get("loop", True)),
        )

    default_animation = str(payload.get("defaultAnimation", "")).strip()
    if default_animation not in animations:
        raise CharacterPackError("defaultAnimation 必须指向一个有效动作")

    emotes: dict[str, Path] = {}
    for emote_name, relative_path in payload.get("emotes", {}).items():
        image_path = _safe_relative(folder, str(relative_path))
        if not image_path.is_file():
            raise CharacterPackError(f"表情 {emote_name} 缺少图片：{image_path.name}")
        if image_size(image_path) != (width, height):
            raise CharacterPackError(
                f"表情尺寸不一致：{image_path.name}，需要 {width}×{height}"
            )
        emotes[str(emote_name)] = image_path

    sequence = tuple(
        name for name in payload.get("interactionSequence", []) if name in animations
    )
    if not sequence:
        sequence = tuple(name for name in animations if name != default_animation)

    return CharacterPack(
        id=pack_id,
        name=name,
        root=folder,
        canvas_width=width,
        canvas_height=height,
        default_animation=default_animation,
        interaction_sequence=sequence,
        animations=animations,
        emotes=emotes,
    )


def discover_character_packs() -> list[CharacterPack]:
    roots = [bundled_root() / "characters", user_character_root()]
    packs: dict[str, CharacterPack] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for folder in sorted(path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")):
            try:
                pack = load_character_pack(folder)
            except CharacterPackError:
                continue
            packs[pack.id] = pack
    return sorted(packs.values(), key=lambda item: item.name.casefold())


def _install_pack(requested_id: str, populate) -> CharacterPack:
    try:
        root = user_character_root()
        used = {pack.id for pack in discover_character_packs()}
        pack_id = requested_id
        suffix = 2
        while pack_id in used or (root / pack_id).exists():
            tail = f"-{suffix}"
            pack_id = requested_id[:64 - len(tail)] + tail
            suffix += 1

        with tempfile.TemporaryDirectory(prefix=".staging-", dir=root) as stage:
            draft = Path(stage) / "pack"
            populate(draft, pack_id)
            pack = load_character_pack(draft)
            frames = {path for action in pack.animations.values() for path in action.frames}
            for path in frames.union(pack.emotes.values()):
                try:
                    with Image.open(path) as image:
                        image.load()
                except (OSError, ValueError, Image.DecompressionBombError) as exc:
                    raise CharacterPackError(f"无法解码图片：{path.name}") from exc
            destination = root / pack_id
            draft.rename(destination)
        return load_character_pack(destination)
    except OSError as exc:
        raise CharacterPackError(f"无法安装角色包：{exc}") from exc


def import_character_pack(source_folder: Path) -> CharacterPack:
    source = source_folder.resolve()
    pack = load_character_pack(source)

    def populate(destination: Path, pack_id: str) -> None:
        if any(path.is_symlink() for path in source.rglob("*")):
            raise CharacterPackError("角色包须包含实际文件，请先将符号链接替换为原文件")
        shutil.copytree(source, destination)
        manifest = destination / MANIFEST_NAME
        payload = json.loads((source / MANIFEST_NAME).read_text(encoding="utf-8"))
        payload["id"] = pack_id
        manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return _install_pack(pack.id, populate)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if len(slug) == 1:
        return f"pet-{slug}"
    return slug[:64] or f"custom-pet-{int(time.time())}"


def create_pack_from_images(name: str, image_paths: Iterable[Path]) -> CharacterPack:
    images = [Path(path).resolve() for path in image_paths]
    if not images:
        raise CharacterPackError("至少需要选择一张 PNG/WebP 图片")

    return _install_pack(
        _slugify(name), lambda destination, pack_id: _write_pack(destination, pack_id, name, images)
    )


def _write_pack(destination: Path, pack_id: str, name: str, images: list[Path]) -> None:
    frames_dir = destination / "animations" / "idle"
    frames_dir.mkdir(parents=True)

    frame_values: list[str] = []
    emote_values: dict[str, str] = {}
    for index, source in enumerate(images):
        try:
            with Image.open(source) as original:
                image = original.convert("RGBA")
        except Exception as exc:
            raise CharacterPackError(f"无法读取图片：{source}") from exc
        image.thumbnail((176, 194), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (192, 208), (0, 0, 0, 0))
        x = (192 - image.width) // 2
        y = 208 - image.height - 7
        canvas.alpha_composite(image, (x, y))
        frame_name = f"{index:02d}.png"
        frame_path = frames_dir / frame_name
        canvas.save(frame_path)
        relative = f"animations/idle/{frame_name}"
        frame_values.append(relative)
        emote_name = f"表情 {index + 1}"
        emote_values[emote_name] = relative

    manifest = {
        "formatVersion": 1,
        "id": pack_id,
        "name": name.strip() or "我的新角色",
        "canvas": {"width": 192, "height": 208},
        "defaultAnimation": "idle",
        "interactionSequence": ["idle"],
        "animations": {
            "idle": {
                "frames": frame_values,
                "durations": [400 for _ in frame_values],
                "loop": True,
            }
        },
        "emotes": emote_values,
    }
    (destination / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
