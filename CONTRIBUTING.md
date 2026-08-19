# Contributing

感谢你愿意让白袍智仔变得更好。小修复、动作创意、文档改进和新角色包都欢迎。

## 开发环境

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe app.py
```

## 提交建议

1. 一个 Pull Request 尽量只解决一个问题。
2. 修改角色包时同步更新 `manifest.json`，所有帧保持 `192×208` RGBA。
3. 不要提交真人照片、密钥、`.venv`、`build` 或 `dist`。
4. 功能变化应补充测试或在 PR 中写明手动验证方式。
5. 新素材必须是你有权按 MIT License 发布的原创或合法授权内容。

提交 PR 即表示你同意自己的贡献按本项目 MIT License 发布。
