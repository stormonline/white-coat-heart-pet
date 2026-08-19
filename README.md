<div align="center">

<img src="docs/demo.gif" width="192" alt="White Coat Heart Pet holding a pink heart">

# White Coat Heart Pet · 白袍智仔

一只会捧心、跳舞、思考，也会带着小猫小狗来陪你的透明 Windows 桌宠。

[![Release](https://img.shields.io/github/v/release/stormonline/white-coat-heart-pet?display_name=tag&sort=semver)](https://github.com/stormonline/white-coat-heart-pet/releases/latest)
[![CI](https://github.com/stormonline/white-coat-heart-pet/actions/workflows/ci.yml/badge.svg)](https://github.com/stormonline/white-coat-heart-pet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-7c3aed.svg)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D4?logo=windows)](https://github.com/stormonline/white-coat-heart-pet/releases/latest)

**[下载最新版 EXE](https://github.com/stormonline/white-coat-heart-pet/releases/latest) · [English](#english)**

</div>

## 它有什么特别的？

- 透明无边框，安静待在桌面右下角
- 单击轮换互动，双击立即送出爱心
- 捧心、挥手、跳舞、思考、困倦等 15+ 种动作与表情
- 小猫蹭腿、小狗追逐、和平鸽陪伴等小惊喜
- 拖动定位，滚轮缩放，支持始终置顶和开机启动
- 支持导入自己的 PNG/WebP，几步做成新角色包
- 纯本地运行，不联网、不收集数据

![动作与表情展示](docs/showcase.png)

## 30 秒上手

1. 打开 [Releases](https://github.com/stormonline/white-coat-heart-pet/releases/latest)。
2. 下载 `WhiteCoatHeartPet.exe`，双击运行。
3. 右键桌宠打开完整菜单；拖动可以移动，滚轮可以缩放。

> 当前 EXE 没有商业代码签名。Windows SmartScreen 首次运行时可能提示未知发布者；你可以检查本仓库源码，或按下方步骤自行构建。

## 操作

| 操作 | 效果 |
| --- | --- |
| 单击 | 播放下一个互动动作 |
| 双击 | 立即捧心 |
| 拖动 | 移动桌宠 |
| 鼠标滚轮 | 调整显示大小 |
| 右键 | 动作、角色、置顶、开机启动等设置 |
| `Space` | 爱心舞蹈 |
| `D` | 开心跳舞 |
| `Esc` | 回到默认捧心状态 |

## 从源码运行

需要 Windows 10/11 和 Python 3.10+：

```powershell
git clone https://github.com/stormonline/white-coat-heart-pet.git
cd white-coat-heart-pet
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

构建单文件 EXE：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\build.ps1 -Python .\.venv\Scripts\python.exe
```

产物位于 `dist/WhiteCoatHeartPet.exe`。

## 自定义角色

右键选择“用多张图片创建角色…”，选取透明 PNG/WebP 并输入名称，程序会自动生成角色包。高级用户也可以复制 `characters/white-coat-heart/`，修改其中的 `manifest.json`、动作帧和表情图。

用户设置与导入角色保存在：

```text
%APPDATA%\WhiteCoatHeartPet\
```

## 隐私与素材说明

程序完全离线，不包含遥测、广告或自动更新。仓库没有收录创作时使用的真人参考照片，只包含最终的卡通角色素材。仓库内代码和角色素材按 [MIT License](LICENSE) 发布；角色图像在 AI 辅助流程中制作并经过人工筛选与透明边缘处理。

交互灵感来自优秀开源桌宠 [ayangweb/BongoCat](https://github.com/ayangweb/BongoCat)，本项目未复制或分发其代码与角色素材。

## English

White Coat Heart Pet is a tiny, transparent Windows desktop companion built with Python, Tkinter and Pillow. It stays in the corner, reacts to clicks, dances, thinks, waves, and occasionally brings a cat, a dog or a peace dove along.

- Download the portable EXE from [Releases](https://github.com/stormonline/white-coat-heart-pet/releases/latest).
- Right-click the pet for actions and settings.
- Drag to move; use the mouse wheel to resize.
- Everything runs locally. No network requests, telemetry or ads.
- Custom character packs can be created from transparent PNG/WebP images.

Contributions are welcome—see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © 2026 stormonline and contributors.
