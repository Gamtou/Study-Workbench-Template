# Study Workbench Engine · AI 拆书与互动闯关生成规范（Agent Runbook）

> **适用场景**：当你把一份新文档或一套课程讲义放入 `input/` 目录并运行 `python3 scripts/01_ingest_source.py` 后，将本文件作为 System/Task Prompt 交给任意编程 Agent（如 Claude、Gemini、`deepseek-v4.1-flash`），可按下方格式生成单栏或双语精讲，以及章节自测。

---

先读取项目的 `project.config.json`。默认章节正文用普通 Markdown，练习提供归类、情境秒选和随堂测验。仅在启用对应选项时添加红蓝标记、考场提示、星级表或闪卡。下方示例包含可选字段，用于展示完整组件结构。

## 1. 核心设计理念

1. **可选红蓝重点标记**：
   - **`[[R:核心定义/定理/API/必背公式]]`（红字高亮）**：最核心的锚点概念（每个标记建议不超过 28 个字），支持读者在前端开启「🔴 遮住红字默背」后点击单个词条查看。
   - **`[[B:底层原因/推导链条/实战后果/避坑逻辑]]`（蓝字高亮）**：解释“为什么”和“怎么用”的因果展开句，支持开启「🔥 遮住红+蓝字」进行深度复盘。
2. **纯中文单栏 vs 双语对照自适应**：
   - 若学习材料是**纯中文内容**：在单元 JSON 顶层设置 `"pure_zh": true`，所有段落只写 `"zh"`（`"en"` 留空 `""`），前端会自动以**纯净单栏模式**渲染，并自动隐藏“中英切换”按钮。
   - 若学习材料是**英文原版内容**：在顶层设置 `"pure_zh": false`，同时填写 `"zh"` 与 `"en"`，前端会自动启用「纯中文 / 中英左右 / 中英逐段 / 纯英文」四档切换。
3. **代码块一等公民支持（`"type": "code"`）**：
   - 针对编程、算法、配置或命令行的技术学习材料，提供专门的 `"type": "code"` 内容块，支持语法高亮、语言徽章、一键复制代码按钮，以及**逐行/分段中文注释折叠面板**。
4. **章节自测**：
   - 默认顺序为 `bucket_game`（点选归类）→ `scenario_matches`（情境秒选）→ `quizzes`（随堂测验）。启用闪卡时，将 `flashcards` 放在第一关。各关通过后自动标记为「已掌握」。

---

## 2. 章节 JSON 标准 Schema (`data/processed_units/unit_XX.json`)

```json
{
  "id": "unit_01",
  "category_id": "core_chapters",
  "order": 1,
  "code": "CH01",
  "syllabus_letter": "M1",
  "module": "第一部分：核心概念模块",
  "pure_zh": true,
  "title_zh": "CH01：章节中文标题",
  "title_en": "CH01: Chapter English Title (纯中文模式可留空)",
  "page_range": "第 1 章",
  "summary_zh": "本章核心摘要（30 秒速览卡内容）。",
  "exam_tips_zh": [
    "核心要点 1：包含 [[R:红字核心概念]] 与 [[B:蓝字因果逻辑说明]]。",
    "核心要点 2：包含 [[R:关键判断标准]] 与 [[B:常见避坑要点]]。"
  ],
  "key_terms": [
    {"en": "Term A", "zh": "核心术语 A"},
    {"en": "Term B", "zh": "核心术语 B"}
  ],
  "mission_clear": [
    {
      "code": "CH01-01",
      "topic_zh": "核心知识点 1 名称",
      "topic_en": "Core Topic 1",
      "priority": "★★ 核心",
      "priority_level": "memorize",
      "exam_output_zh": "掌握 [[R:核心定义]] 并能解释 [[B:应用场景与推导过程]]"
    }
  ],
  "content_blocks": [
    {
      "block_id": 1,
      "type": "heading",
      "level": 2,
      "zh": "1. 第一节标题（编译器会按 H2 自动拆分为独立知识节点）",
      "en": ""
    },
    {
      "block_id": 2,
      "type": "paragraph",
      "zh": "正文段落，使用 [[R:红字标记]] 突出必背概念，使用 [[B:蓝字标记]] 突出逻辑推导链条。",
      "en": ""
    },
    {
      "block_id": 3,
      "type": "code",
      "language": "python",
      "filename": "example.py",
      "title_zh": "代码示例标题",
      "code": "def example(x: int) -> int:\n    return x * 2",
      "explain_zh": "1. 第一行定义函数签名与类型注解 [[R:x: int]]。\n2. 第二行返回计算结果，[[B:保持纯函数无副作用以便于独立测试]]。"
    },
    {
      "block_id": 4,
      "type": "callout",
      "style": "mike-addon",
      "title_zh": "⚡ 重点总结卡片标题",
      "title_en": "",
      "zh": "1. **[[R:要点一]]**：[[B:展开说明一]]\n2. **[[R:要点二]]**：[[B:展开说明二]]",
      "en": ""
    }
  ],
  "interactive": {
    "flashcards": [
      {
        "id": "fc_u01_1",
        "tag": "★★ 核心 | 概念闪卡",
        "front_zh": "正面提问文本？",
        "front_en": "",
        "back_zh": "背面答案：包含 [[R:红字必背点]] 与 [[B:蓝字展开说明]]。",
        "back_en": ""
      },
      {
        "id": "fc_u01_2",
        "tag": "★★ 核心 | 概念闪卡 2",
        "front_zh": "正面提问文本 2？",
        "front_en": "",
        "back_zh": "背面答案 2：[[R:核心结论]] + [[B:原因阐释]]。",
        "back_en": ""
      }
    ],
    "bucket_game": {
      "title_zh": "🧩 点选归类：将下列词条归入对应分类桶",
      "instruction_zh": "先点击下方任意一个词条，再点击上方对应的分类桶即可完成归类。",
      "buckets": [
        {"id": "bucket_a", "label_zh": "分类桶 A", "label_en": "Category A"},
        {"id": "bucket_b", "label_zh": "分类桶 B", "label_en": "Category B"}
      ],
      "items": [
        {"id": "it_1", "text_zh": "待归类词条 1", "text_en": "", "bucket_id": "bucket_a", "explain_zh": "归类解析：属于 [[R:分类桶 A]]。"},
        {"id": "it_2", "text_zh": "待归类词条 2", "text_en": "", "bucket_id": "bucket_b", "explain_zh": "归类解析：属于 [[R:分类桶 B]]。"}
      ]
    },
    "scenario_matches": [
      {
        "id": "sm_u01_1",
        "signal_zh": "【场景信号】描述一个具体问题或应用情境，要求选择最合适的模型或方案：",
        "options": [
          {"id": "opt_a", "label": "正确方案描述", "is_correct": true},
          {"id": "opt_b", "label": "干扰项 B", "is_correct": false},
          {"id": "opt_c", "label": "干扰项 C", "is_correct": false},
          {"id": "opt_d", "label": "干扰项 D", "is_correct": false}
        ],
        "pitfall_zh": "避坑指南：解释为什么选该方案以及常见误区 [[R:关键点]]。"
      }
    ],
    "quizzes": [
      {
        "id": "q_u01_1",
        "source": "随堂测验 #1",
        "stem_zh": "四选一题干描述？",
        "stem_en": "",
        "options": [
          {"key": "A", "text_zh": "选项 A", "text_en": ""},
          {"key": "B", "text_zh": "选项 B", "text_en": ""},
          {"key": "C", "text_zh": "选项 C", "text_en": ""},
          {"key": "D", "text_zh": "选项 D", "text_en": ""}
        ],
        "answer": "A",
        "explanation_zh": "答案解析：[[R:核心依据]] 与 [[B:干扰项排除逻辑]]。"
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
