# Study Workbench Engine · AI 拆书与互动闯关生成规范（Agent Runbook）

> **适用场景**：当你把一本新书（PDF / EPUB / Markdown）或一套课程讲义放入 `input/` 目录并运行 `python3 scripts/01_ingest_source.py` 后，将本文件作为 System/Task Prompt 交给任意编程 Agent（如 Claude、Gemini、`deepseek-v4.1-flash`），即可全自动生成全书的双语/单栏精讲与四合一零打字点选闯关数据。

---

## 1. 核心设计理念

1. **红蓝双色认知分层（内嵌标记语法）**：
   - **`[[R:核心定义/定理/API/必背公式]]`（红字高亮）**：全书最核心的锚点概念（每个标记建议不超过 28 个字），支持读者在前端开启「🔴 遮住红字默背」后点击单个词条偷看。
   - **`[[B:底层原因/推导链条/实战后果/避坑逻辑]]`（蓝字高亮）**：解释“为什么”和“怎么用”的因果展开句，支持开启「🔥 遮住红+蓝字」进行深度复盘。
2. **纯中文单栏 vs 双语对照自适应**：
   - 若原书是**中文书籍**（如《程序员修炼之道》《大模型应用开发》）：在单元 JSON 顶层设置 `"pure_zh": true`，所有段落只写 `"zh"`（`"en"` 留空 `""`），前端会自动以**纯净单栏模式**渲染，并自动隐藏“中英切换”按钮。
   - 若原书是**英文原版书/英文讲义**：在顶层设置 `"pure_zh": false`，同时填写 `"zh"` 与 `"en"`，前端会自动启用「纯中文 / 中英左右 / 中英逐段 / 纯英文」四档切换。
3. **代码块一等公民支持（`"type": "code"`）**：
   - 针对编程、算法、AI Agent、Linux/SQL 等技术书籍，提供专门的 `"type": "code"` 内容块，支持语法高亮、语言徽章、一键复制代码按钮，以及**逐行/分段中文注释折叠面板**。
4. **四合一零打字阶梯闯关舱（每章必配）**：
   - 第 1 关 `flashcards`（三键翻转闪卡）→ 第 2 关 `bucket_game`（点选归类桶）→ 第 3 关 `scenario_matches`（实战情境秒选方案/模式）→ 第 4 关 `quizzes`（随堂四选一测验）。前端自动对所有题目和选项进行随机洗牌，四关全部通过后自动将该章标记为「已掌握」。

---

## 2. 章节 JSON 标准 Schema (`data/processed_units/unit_XX.json`)

```json
{
  "id": "unit_01",
  "category_id": "core_chapters",
  "order": 1,
  "code": "CH01",
  "syllabus_letter": "M1",
  "module": "第一部分：核心架构与设计哲学",
  "pure_zh": true,
  "title_zh": "CH01：正交性（Orthogonality）与不要重复自己（DRY 原则）",
  "title_en": "CH01: Orthogonality & DRY Principle",
  "page_range": "第 1-2 章",
  "summary_zh": "本章拆解软件工程中最核心的两大解耦基石：DRY（系统中每一处知识都必须有单一、明确、权威的表示）与正交性（改变一个组件绝不产生波及无关组件的副作用）。",
  "exam_tips_zh": [
    "判断代码是否违反 [[R:DRY 原则]] 的金标准：不是看“两段代码长得像不像”，而是看“[[B:当业务规则变化时，是否必须同时修改两处以上的地方]]”。",
    "提升 [[R:正交性（Orthogonality）]] 的三大实战手段：[[B:保持代码解耦（只依赖接口不依赖内部状态）、避免全局可变数据、通过契约式设计明确边界]]。"
  ],
  "key_terms": [
    {"en": "DRY (Don't Repeat Yourself)", "zh": "不要重复自己原则"},
    {"en": "Orthogonality", "zh": "正交性（解耦独立性）"},
    {"en": "Single Source of Truth", "zh": "单一事实数据源"}
  ],
  "mission_clear": [
    {
      "code": "CH01-01",
      "topic_zh": "DRY 原则的本质：知识与意图的唯一权威表示（而非单纯字符重复）",
      "topic_en": "Essence of DRY: Single, unambiguous, authoritative representation of knowledge",
      "priority": "★★ 核心",
      "priority_level": "memorize",
      "exam_output_zh": "能区分真正的[[R:知识重复]]与巧合的[[B:代码外观相似]]，并用单一数据源（SSOT）消除同步修改隐患"
    },
    {
      "code": "CH01-02",
      "topic_zh": "正交性（Orthogonality）：消除组件间的隐式耦合与涟漪效应",
      "topic_en": "Orthogonality: Eliminating side effects between unrelated components",
      "priority": "★★ 核心",
      "priority_level": "memorize",
      "exam_output_zh": "改动数据库或 UI 层时，[[B:业务逻辑层零修改且单元测试可独立运行]]"
    }
  ],
  "content_blocks": [
    {
      "block_id": 1,
      "type": "heading",
      "level": 2,
      "zh": "1. DRY 原则：消灭知识重复，而非盲目合并代码",
      "en": "1. The DRY Principle: Duplication of Knowledge vs. Code"
    },
    {
      "block_id": 2,
      "type": "paragraph",
      "zh": "很多开发者把 [[R:DRY（Don't Repeat Yourself）]] 误解为“不能出现两行一模一样的代码”。实际上，《程序员修炼之道》给出的定义是：**系统中的每一项知识都必须具有[[R:单一、无歧义、权威的表示（Single, Unambiguous, Authoritative Representation）]]**。[[B:如果两个函数碰巧都用到了相同的正则校验，但一个校验的是用户年龄、另一个校验的是商品库存，强行把它们合并成一个函数反而制造了错误的耦合。]]",
      "en": ""
    },
    {
      "block_id": 3,
      "type": "code",
      "language": "python",
      "filename": "refactor_orthogonality.py",
      "title_zh": "反例 vs 正交重构：将状态通知与订单持久化彻底解耦",
      "code": "from typing import Protocol\n\nclass Notifier(Protocol):\n    def send(self, user_id: str, msg: str) -> None: ...\n\nclass OrderService:\n    def __init__(self, notifier: Notifier) -> None:\n        # 通过依赖注入（DI）持有抽象协议，而非在内部硬编码 SMTP 或短信 SDK\n        self._notifier = notifier\n\n    def complete_order(self, order_id: str, user_id: str) -> dict:\n        # 核心业务状态变更与通知渠道完全正交\n        self._notifier.send(user_id, f'Order {order_id} completed!')\n        return {'order_id': order_id, 'status': 'COMPLETED'}",
      "explain_zh": "1. 使用 `typing.Protocol` 定义结构化子类型接口 [[R:Notifier]]，使订单服务不再关心底层发的是邮件、飞书还是短信。\n2. `OrderService.__init__` 通过[[R:依赖注入（Dependency Injection）]]接收外部传入的 `notifier`，[[B:单元测试时只需传入一个 3 行代码的 MockNotifier 即可毫秒级完成测试，无需启动真实邮件服务器]]。"
    },
    {
      "block_id": 4,
      "type": "callout",
      "style": "mike-addon",
      "title_zh": "⚡ 架构师自检清单：如何用 1 个问题测试系统的正交性？",
      "title_en": "",
      "zh": "问自己：**如果我大幅修改某个特定功能背后的需求（例如把本地 SQLite 换成 PostgreSQL，或把命令行界面换成 Web API），[[R:有多少个模块会受到牵连？]]**\n- 在一个[[R:正交系统]]中，答案应当是：**[[R:只有 1 个模块]]**（即负责存储适配器或视图适配器的那一层）。[[B:如果需要同时改 5 个文件，说明抽象边界已经泄漏。]]",
      "en": ""
    }
  ],
  "interactive": {
    "flashcards": [
      {
        "id": "fc_u01_1",
        "tag": "★★ 核心 | DRY 原则定义",
        "front_zh": "《程序员修炼之道》中对【DRY 原则】的精确定义是什么？",
        "front_en": "",
        "back_zh": "系统中的每一项[[R:知识（Knowledge）]]都必须具有[[R:单一、无歧义、权威的表示]]。\n[[B:核心在于避免同一条业务规则或Schema在文档、代码、数据库多处重复维护，而非单纯机械地合并外观相似的代码。]]",
        "back_en": ""
      },
      {
        "id": "fc_u01_2",
        "tag": "★★ 核心 | 正交性收益",
        "front_zh": "保持软件组件【正交性（Orthogonality）】能带来哪两大工程收益？",
        "front_en": "",
        "back_zh": "1. [[R:提高生产力（Gain Productivity）]]：[[B:改动局部化，开发与测试时间成倍缩短，且组件极易复用。]]\n2. [[R:降低风险（Reduce Risk）]]：[[B:有问题的代码被隔离在局部，不会引发牵一发而动全身的雪崩效应，且更容易编写细粒度单元测试。]]",
        "back_en": ""
      }
    ],
    "bucket_game": {
      "title_zh": "🧩 点选归类：判断下列工程实践属于【真正的 DRY / 正交设计】还是【伪 DRY / 紧耦合反模式】",
      "instruction_zh": "先点击下方任意一个案例词条，再点击上方对应的分类桶完成归类。",
      "buckets": [
        {"id": "good_design", "label_zh": "✅ 真正的 DRY 与正交设计", "label_en": "True DRY & Orthogonal"},
        {"id": "anti_pattern", "label_zh": "❌ 伪 DRY 或紧耦合反模式", "label_en": "False DRY / Coupled Anti-pattern"}
      ],
      "items": [
        {"id": "it_1", "text_zh": "使用 OpenAPI / JSON Schema 作为单一数据源，通过脚本自动生成前端 TS 类型与后端校验器", "text_en": "", "bucket_id": "good_design", "explain_zh": "典型的[[R:单一权威数据源（SSOT）]]，修改一处 Schema 自动同步前后端，彻底消除手工同步错误。"},
        {"id": "it_2", "text_zh": "订单表与退货表的校验函数恰巧都写了 `len(code) == 8`，于是强行抽成一个 `check_len_8()` 公共函数", "text_en": "", "bucket_id": "anti_pattern", "explain_zh": "这是[[R:巧合重复而非知识重复]]！[[B:将来订单号改成 10 位而退货单仍是 8 位时，强行共用的函数就会导致线上事故。]]"},
        {"id": "it_3", "text_zh": "UI 组件只通过回调函数接收纯数据，不直接读取全局 Window 状态或直接拼写 SQL", "text_en": "", "bucket_id": "good_design", "explain_zh": "UI 层与数据持久层保持[[R:正交（Orthogonal）]]，更换 UI 框架或数据库互不影响。"}
      ]
    },
    "scenario_matches": [
      {
        "id": "sm_u01_1",
        "signal_zh": "【实战场景】团队维护的一个 AI Agent 项目中，每次在数据库新增一个字段，都要手工同步修改 SQL 建表语句、Pydantic 模型、前端表单接口和 API 文档 4 个地方，经常因为漏改一处导致线上报错。应该采用哪项工程策略根治？",
        "options": [
          {"id": "opt_a", "label": "建立单一权威 Schema（如 Pydantic / JSON Schema），用代码生成器自动派生 SQL 迁移、文档与前端类型（遵循 DRY 原则）", "is_correct": true},
          {"id": "opt_b", "label": "要求每次提交 PR 时必须由 3 名工程师人工核对 4 个文件是否一致", "is_correct": false},
          {"id": "opt_c", "label": "将所有字段合并成一个大 JSON 字符串存入数据库，彻底放弃类型校验", "is_correct": false},
          {"id": "opt_d", "label": "把前端和后端代码合并到同一个 5000 行的文件里方便上下滚动对照", "is_correct": false}
        ],
        "pitfall_zh": "避坑指南：靠“人工记忆去改 4 个地方”必然腐化。[[R:DRY 原则]]要求选定一处作为[[R:权威源（Authoritative Source）]]，其余衍生表示一律通过构建脚本自动生成。"
      }
    ],
    "quizzes": [
      {
        "id": "q_u01_1",
        "source": "第一章核心随堂测验 #1",
        "stem_zh": "在软件几何学中，如果两个组件是「正交（Orthogonal）」的，意味着什么？",
        "stem_en": "",
        "options": [
          {"key": "A", "text_zh": "修改其中一个组件的内部实现，不会对另一个组件产生任何副作用", "text_en": ""},
          {"key": "B", "text_zh": "两个组件必须使用完全相同的编程语言和同一个全局变量池", "text_en": ""},
          {"key": "C", "text_zh": "两个组件的代码行数和执行耗时完全相等", "text_en": ""},
          {"key": "D", "text_zh": "其中一个组件可以直接读写另一个组件的私有内存属性以提升性能", "text_en": ""}
        ],
        "answer": "A",
        "explanation_zh": "[[R:正交性（Orthogonality）]]借用自几何学中的垂直坐标轴：[[B:沿着一个轴移动时，在另一个轴上的投影变化为零，即修改一个模块绝不波及正交的其他模块]]。"
      }
    ]
  }
}
```

---

## 3. 执行流水线命令

生成完所有 `data/processed_units/unit_XX.json` 后，依次运行：

```bash
# 1. 校验所有章节 JSON 的 Schema、红蓝高亮与互动题完整性
python3 scripts/02_validate_units.py

# 2. 编译生成前端数据库 web/data/db.js 与 web/data/course_db.js
python3 scripts/03_build_db.py

# 3. 启动本地工作台服务（默认端口 8766）
python3 scripts/server.py --port 8766 --open
```
