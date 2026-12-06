# GrowX 独立站

B2B AI Website Skill

## Repository layout

- `skill/` — Portable Agent Skill
- `apps/admin/` — Admin application
- `services/` — Backend services
- `shared/contracts/` — Shared interfaces
- `evals/` — Validation and evaluation
- `examples/` — Synthetic examples

## 本地运行

需要 Git 和 Python 3.9 或以上。在仓库根目录执行：

```sh
sh examples/localhost/start.command
```

启动器首次安装依赖并打开商家后台。打开 http://127.0.0.1:8765/contact/ 提交模拟询盘，再回后台刷新、标记已读。数据保存在本机 SQLite 中，按 Ctrl+C 停止服务。需要指定其他端口时，在启动命令末尾加端口号。
Windows PowerShell：

```powershell
cd examples/localhost
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```
