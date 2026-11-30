# 学习工作台 · Study Workbench

给一本书或一门课搭一个本地学习页面。模板内置两章原创组件演示，可直接体验纯中文、双语、代码讲解和章节自测。

## 启动

需要 Python 3.10 或以上。克隆后可以直接使用已构建的演示页面。

```sh
python scripts/server.py --open
```

服务默认监听 `127.0.0.1:8766`。另一个设备通过自己的 HTTPS 反向代理访问同一台主机时，可同步掌握进度、收藏、笔记和闯关状态。曾通过 HTTPS 或本机地址在线打开的页面可离线阅读。图片会自动尝试缓存，本地 PDF 可在侧栏按需缓存。重新联网后会继续同步。

## 制作自己的课程

1. 将授权使用的 Markdown、TXT 或 EPUB 放入 `input/`，运行 `python scripts/01_ingest_source.py`。处理 PDF 可选装 `pypdf` 或 `PyMuPDF`。
2. 按 [章节 JSON 规范](prompts/AGENT_BOOK_DECONSTRUCTOR_PROMPT.md) 编写 `data/processed_units/`。用 `syllabus_letter` 表示模块代码，例如 `M1`。同一模块可以有多章，列表会按章节分组。
3. 修改 `project.config.json` 中的品牌、配色、版本和选项。新项目选一个专用的 `storage_prefix`。已有项目沿用原值即可保留浏览器进度。
4. 校验、编译后刷新页面。

```sh
python scripts/02_validate_units.py
python scripts/03_build_db.py
python scripts/04_build_frontend.py
```

`04_build_frontend.py` 沿用旧命令名，现在只检查已提交的页面、脚本和离线清单。界面直接维护在 `web/index.html`。

## 常用配置

| 配置 | 模板默认 | 用途 |
| --- | --- | --- |
| `reading_defaults.enable_cloze_bar` | `false` | 启用旧的红蓝标记着色和挖空。关闭时正文显示原文字。 |
| `reading_defaults.enable_exam_sections` | `false` | 显示已有题库中的星级要点及考场提示。 |
| `reading_defaults.enable_bilingual_toggle` | `true` | 双语章节展示四种阅读模式。章节设置 `pure_zh: true` 时自动单栏。 |
| `reading_defaults.enable_code_copy` | `true` | 在代码块提供复制按钮。 |
| `quiz.enable_flashcards` | `false` | 启用闪卡第一关。默认课后自测包含归类、情境秒选和随堂测验。 |
| `brand.dark` | 可选 | 分别指定深色模式的强调色 `accent_color`、`accent_hover` 和 `accent_soft`。 |

本地原料、提取资料和 `data/user_state.json` 已列入忽略规则。另存的章节 JSON 与编译产物仍需在发布前检查。

## 回归测试

```sh
node --test scripts/tests/browser_smoke.mjs
```

浏览器测试需要 Node.js 22+ 和 Edge、Chrome 或 Chromium。可用 `WORKBENCH_BROWSER` 指定浏览器路径，`WORKBENCH_PYTHON` 指定 Python 命令。测试使用临时学习状态和浏览器配置。
