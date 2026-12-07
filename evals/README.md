# Evaluations

Reserved for validation and test cases.

## 本地建站验收

从仓库根目录运行 `python -m unittest discover -s evals`。验收使用模拟资料和临时目录。

完整浏览器验收另需 Playwright 的测试环境。在测试用虚拟环境安装 `jsonschema` 和 `playwright`，执行 `python -m playwright install chromium`，然后运行 `python evals/accept_local_browser.py`。已有 Chromium 时可用 `CHROMIUM_PATH` 指定可执行文件。用例检查六个一级导航入口、空栏目跳转、所有前台页面、基础 SEO、从产品页发送询盘、商家后台回执、规格修改重建及已读状态保留。
