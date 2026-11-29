# Study-Workbench-Template · 通用深度学习工作台引擎

像游戏引擎一样拆解任意一本书或一门课：将 PDF / EPUB / Markdown 书籍或讲义，转化为带有「红蓝重点分层 + 一键挖空默背 + 代码块逐行精讲 + 四合一零打字洗牌闯关 + 多端双向进度同步」的本地交互式学习系统。

## 1. 核心引擎特性

- **配置驱动的品牌与主题（`project.config.json`）**：自定义工作台名称、Logo 缩写、主题强调色、独立的浏览器存储命名空间（`storage_prefix`，不同书籍进度互不干扰）以及首页指标看板。
- **纯中文单栏 vs 中英双语自适应模式**：
  - 纯中文书模式（`"pure_zh": true`）：默认以单栏排版呈现，自动隐藏顶部的四档中英切换器（内置示范：`CH01：《程序员修炼之道》核心基石`）。
  - 中英双语模式（`"pure_zh": false`）：自动开启「纯中文 / 中英左右并排 / 中英逐段对照 / 纯英文」四档切换（内置示范：`CH02：AI Agent 核心循环`）。
- **红蓝双色认知分层与一键挖空默背**：
  - `[[R:核心定义/定理/API]]` 自动渲染为红字必背高亮；`[[B:推导链条/底层原因/实战后果]]` 自动渲染为蓝字逻辑高亮。
  - 阅读器工具栏内置「显示全部 / 遮住红字默背 / 遮住红+蓝字」，遮盖后点击任意色块即可临时查看。
- **一等公民代码块组件（`"type": "code"`）**：内置语言徽章、代码行号、语法着色、一键复制代码按钮，以及支持红蓝挖空默背的「代码逐行精讲与核心考点拆解」折叠面板。
- **四合一零打字阶梯闯关舱（洗牌出题 + 通关自动掌握）**：每章末尾自动生成独立闯关节点（必背闪卡、点选归类桶、实战情境秒选、随堂四选一 Quiz）。

## 2. 目录结构

- `project.config.json`：全局品牌、主题色、默认语言模式与分类配置
- `input/`：将待拆解的 `.md` / `.txt` / `.epub` 书籍放入此处
- `prompts/AGENT_BOOK_DECONSTRUCTOR_PROMPT.md`：交给 AI Coding Agent 的标准拆书 JSON Schema 与规范
- `data/raw_units/`：Step 1 自动切分出的章节原始文本包
- `data/processed_units/`：Step 2 生成的带红蓝高亮、代码块与四合一互动题的章节 JSON
- `scripts/01_ingest_source.py`：将 `input/` 下的书籍按章节切片并提取插图
- `scripts/02_validate_units.py`：校验 `processed_units/*.json` 的 Schema、高亮与互动题完整性
- `scripts/03_build_db.py`：将章节按 H2 拆分为知识节点 + 闯关节点，编译前端数据库
- `scripts/04_build_frontend.py`：构建/更新通用前端引擎
- `scripts/server.py`：本地 Web 服务与多端进度双向同步接口
