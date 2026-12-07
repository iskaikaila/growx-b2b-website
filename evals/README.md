# Evaluations

Reserved for validation and test cases.

## 本地建站验收

从仓库根目录运行 `python -m unittest discover -s evals`。验收使用模拟资料和临时目录。

完整浏览器验收另需 Playwright 的测试环境。在测试用虚拟环境安装 `jsonschema` 和 `playwright`，执行 `python -m playwright install chromium`，然后运行 `python evals/accept_local_browser.py`。已有 Chromium 时可用 `CHROMIUM_PATH` 指定可执行文件。用例检查六个一级导航入口、空栏目跳转、所有前台页面、基础 SEO、从产品页发送询盘、商家后台回执、规格修改重建及已读状态保留。

## 本地 Skill 单册交接验收 · 2026-12-07

独立 Codex 会话未继承开发对话。交付目录起初只有 [本地 Skill ZIP](../packages/growx-local-site.zip) 和一份 [两页模拟产品册 PDF](fixtures/northbank-catalog.pdf)。会话可用本机 Python、PDF 阅读工具和 Chromium。任务要求从册子建英文站、从买家页面提交测试询盘、核对后台收件。未提供商家 JSON、预期型号、参数或开发仓库；产品资料由该会话自行整理。

| 核对项 | 实测结果 |
| --- | --- |
| 内容与页码 | 提取 Northbank Motion 的 NR-42（42 mm、0.85 kN、Acetal/POM，第 1 页）与 NR-65（65 mm、1.60 kN、304 不锈钢，第 2 页）；在浏览器逐个核对两个详情页。 |
| 买家页面 | 生成 6 个一级栏目 + 2 个型号详情页。浏览器逐个点击导航；Applications 和 Knowledge Center 有标题，正文为空。 |
| 实际提交 | 从 NR-65 详情页进入表单，已预选 NR-65。通过买家界面提交一条模拟需求，收到回执 a9b7bb00-c156-4278-967c-14c01af94ffe。 |
| 商家后台 | 独立浏览器上下文通过本机商家入口登录，核对产品、买家信息、消息和回执编号，标记已读后刷新，仍为已读。独立读库核对到 1 条同编号、同型号的记录。 |

范围为可读文字的 PDF、本地英文预览与 SQLite 询盘收件箱。扫描件 OCR、其他宿主、公网部署、真实邮件投递需单独验证。复测时使用空工作目录、全新会话和新的输出目录；不要将本节预期值提供给建站会话。
