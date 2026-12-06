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

### 从商家资料生成独立站

在仓库根目录用第二家模拟商家生成并打开本地站点（8766 端口可与原示例同时使用）：

```sh
sh examples/localhost/start.command 8766 --merchant examples/merchants/harbor-filtration.json
```

Windows 使用已安装依赖的本地 Python，从仓库根目录运行：

```powershell
examples\localhost\.venv\Scripts\python.exe examples\localhost\start.py 8766 --merchant examples\merchants\harbor-filtration.json
```

买家前台在 http://127.0.0.1:8766/ ，商家后台由启动器打开。把样例 JSON 复制到仓库外即可替换为自己的企业和产品资料；保留稳定的站点、企业和产品 ID。修改名称或规格后停止服务并重跑同一命令，站点采用新版本，原商家的本地询盘保留。运行不带 `--merchant` 的原命令可打开第一家商家的示例。

只生成文件可加 `--build-only`。产品图片可用相对资料文件的本地路径，或引用 assets 条目的 asset_id 和 alt。终端会打印版本目录，其中 `blueprint.json` 保留资料缺口、来源引用、页面规划和 SEO 字段；`site/` 是可检查的输出页面。可选数据留空，缺少企业名、产品名或标识时会提示补充。预览页生成独立标题、描述、H1 和产品链接，`/sitemap.xml` 列出当前前台页面。本地预览禁止索引，正式域名与 canonical 在部署时配置。
