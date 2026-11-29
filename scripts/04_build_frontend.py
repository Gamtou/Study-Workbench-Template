#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Study Workbench Engine - Step 4: 通用前端引擎构建器 (scripts/04_build_frontend.py)
以经过实战检验的 v3.0 四栏学习工作台为基础内核，剥离特定学科耦合，注入：
  1. window.WORKBENCH_CONFIG (project.config.json) 动态品牌、配色、存储命名空间 (storage_prefix) 与首页自定义指标卡
  2. 纯中文书籍单栏自适应模式 (it.pure_zh === true 时默认单栏阅读并自动隐藏中英切换按钮；双语章节自动显示切换器)
  3. 一等公民代码块组件 ("type": "code")：带语言徽章、行号、轻量语法着色、一键复制按钮与逐行红蓝高亮中文注释面板
  4. 通用化的四合一洗牌闯关舱与多端双向进度同步

运行方式:
  python3 scripts/04_build_frontend.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

TEMPLATE_ROOT = Path("/Users/mac/Documents/Second Brain/Project-软件工程/Study-Workbench-Template")
SBL_WEB_DIR = Path("/Users/mac/Documents/Second Brain/20261208_ACCA-SBL/学习工作台/web")
TARGET_WEB_DIR = TEMPLATE_ROOT / "web"

CODE_BLOCK_CSS = """
/* === STUDY WORKBENCH ENGINE: CODE BLOCK & UNIVERSAL THEME ADDITIONS === */
.code-card {
  margin: 18px 0;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: #0f172a;
  color: #e2e8f0;
  overflow: hidden;
  box-shadow: var(--shadow-2);
}
.code-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 14px;
  background: #1e293b;
  border-bottom: 1px solid rgba(255,255,255,0.08);
  font-size: 12.5px;
}
.code-card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #f8fafc;
  min-width: 0;
}
.code-lang-badge {
  background: rgba(59, 130, 246, 0.25);
  color: #93c5fd;
  border: 1px solid rgba(96, 165, 250, 0.35);
  padding: 1px 7px;
  border-radius: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
}
.code-file-tag {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  color: #94a3b8;
  font-size: 12px;
}
.code-copy-btn {
  border: 1px solid rgba(255,255,255,0.16);
  background: rgba(255,255,255,0.06);
  color: #e2e8f0;
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s ease;
}
.code-copy-btn:hover {
  background: rgba(255,255,255,0.14);
  border-color: #60a5fa;
  color: #fff;
}
.code-pre {
  margin: 0;
  padding: 14px 16px;
  overflow-x: auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 13px;
  line-height: 1.65;
  tab-size: 4;
}
.code-line {
  display: table-row;
}
.code-ln {
  display: table-cell;
  user-select: none;
  padding-right: 14px;
  text-align: right;
  color: #64748b;
  font-size: 11.5px;
  min-width: 28px;
}
.code-lc {
  display: table-cell;
  white-space: pre;
}
.tok-kw { color: #c084fc; font-weight: 600; }
.tok-str { color: #86efac; }
.tok-com { color: #64748b; font-style: italic; }
.tok-num { color: #fdba74; }
.tok-fn { color: #60a5fa; }
.code-explain {
  background: var(--panel);
  color: var(--text);
  border-top: 1px solid var(--border);
  padding: 12px 16px;
  font-size: 13.5px;
  line-height: 1.75;
}
.code-explain summary {
  cursor: pointer;
  font-weight: 700;
  color: var(--blue);
  font-size: 13px;
  user-select: none;
}
.code-explain-body {
  margin-top: 8px;
  white-space: pre-line;
}
.metric-cards-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}
.metric-mini-card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
}
.metric-mini-card b {
  display: block;
  font-size: 12px;
  color: var(--accent);
  margin-bottom: 2px;
}
.metric-mini-card span {
  font-size: 12px;
  color: var(--text);
  font-weight: 600;
}
"""

CODE_BLOCK_JS = r"""
  window.highlightCodeLine = function(rawLine) {
    var escLine = String(rawLine == null ? '' : rawLine)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    // 若整行是注释
    if (/^\s*(#|\/\/|--)/.test(escLine)) {
      return '<span class="tok-com">' + escLine + '</span>';
    }
    // 简单安全的单遍 token 着色（避免正则互相污染生成的 HTML 属性）
    var tokenRe = /('[^'\\]*(?:\\.[^'\\]*)*'|"[^"\\]*(?:\\.[^"\\]*)*")|\b(def|class|return|import|from|if|elif|else|for|while|try|except|finally|with|as|async|await|function|const|let|var|interface|type|export|default|True|False|None|true|false|null|self|Protocol)\b|\b(\d+(?:\.\d+)?)\b/g;
    return escLine.replace(tokenRe, function(m, strLit, kw, num) {
      if (strLit) return '<span class="tok-str">' + strLit + '</span>';
      if (kw) return '<span class="tok-kw">' + kw + '</span>';
      if (num) return '<span class="tok-num">' + num + '</span>';
      return m;
    });
  };

  window.copyWorkbenchCode = function(btn) {
    var card = btn && btn.closest('.code-card');
    if (!card) return;
    var raw = card.getAttribute('data-raw-code') || '';
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(raw).then(function() {
        var old = btn.textContent;
        btn.textContent = '✅ 已复制';
        setTimeout(function() { btn.textContent = old; }, 1500);
      });
    }
  };

  window.renderCodeBlockHtml = function(b, mdInlineFn) {
    var rawCode = String(b.code || '');
    var safeAttrCode = rawCode.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    var lang = (b.language || 'code').toUpperCase();
    var fileTag = b.filename ? '<span class="code-file-tag">' + b.filename + '</span>' : '';
    var titleTxt = b.title_zh || b.title_en || '';
    var lines = rawCode.split('\n');
    var rowsHtml = lines.map(function(line, idx) {
      return '<div class="code-line"><span class="code-ln">' + (idx + 1) + '</span><span class="code-lc">' + window.highlightCodeLine(line) + '</span></div>';
    }).join('');
    var explainRaw = b.explain_zh || b.zh || '';
    var explainHtml = '';
    if (explainRaw) {
      var renderedExp = explainRaw.split('\n').map(function(l) { return mdInlineFn(l); }).join('<br>');
      explainHtml = '<details class="code-explain" open><summary>💡 代码逐行精讲与核心考点拆解（支持红蓝挖空默背）</summary><div class="code-explain-body">' + renderedExp + '</div></details>';
    }
    return '<div class="code-card" data-raw-code="' + safeAttrCode + '">' +
      '<div class="code-card-head">' +
        '<div class="code-card-title"><span class="code-lang-badge">' + lang + '</span>' + fileTag + (titleTxt ? '<span>' + mdInlineFn(titleTxt) + '</span>' : '') + '</div>' +
        '<button class="code-copy-btn" onclick="window.copyWorkbenchCode(this)">📋 复制代码</button>' +
      '</div>' +
      '<pre class="code-pre"><code>' + rowsHtml + '</code></pre>' +
      explainHtml +
    '</div>';
  };
"""


def build_frontend():
    TARGET_WEB_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Copy sw.js
    if (SBL_WEB_DIR / "sw.js").exists():
        sw_text = (SBL_WEB_DIR / "sw.js").read_text(encoding="utf-8")
        sw_text = sw_text.replace("sbl-pwa-", "swb-pwa-")
        (TARGET_WEB_DIR / "sw.js").write_text(sw_text, encoding="utf-8")

    # 2. Transform index.html into Universal Study Workbench Engine
    html = (SBL_WEB_DIR / "index.html").read_text(encoding="utf-8")

    # Inject CODE_BLOCK_CSS before </style>
    if "STUDY WORKBENCH ENGINE: CODE BLOCK" not in html:
        html = html.replace("</style>", CODE_BLOCK_CSS + "\n</style>", 1)

    # Inject CODE_BLOCK_JS inside V2 engine IIFE
    anchor_js = "window.renderCalloutBlockHtml = function(b, langMode, mdInlineFn) {"
    if "window.renderCodeBlockHtml" not in html and anchor_js in html:
        html = html.replace(anchor_js, CODE_BLOCK_JS + "\n  " + anchor_js, 1)

    # Support dynamic core category ID instead of hardcoded 'core_course' in V2 merger
    html = html.replace(
        "var hasCat = (db.categories || []).some(function(c) { return c.id === 'core_course'; });",
        "var targetCatId = (window.SBL_COURSE_DB.category && window.SBL_COURSE_DB.category.id) || 'core_chapters';\n    var hasCat = (db.categories || []).some(function(c) { return c.id === targetCatId; });",
        1
    )

    # Dynamic storage_prefix in localStorage (instead of hardcoded 'sbl.' and 'sbl_course_progress_v2')
    html = html.replace(
        "localStorage.getItem('sbl_course_progress_v2')",
        "localStorage.getItem(((window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.storage_prefix) || 'swb.') + 'course_progress_v2')"
    )
    html = html.replace(
        "localStorage.setItem('sbl_course_progress_v2'",
        "localStorage.setItem(((window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.storage_prefix) || 'swb.') + 'course_progress_v2'"
    )
    html = html.replace(
        'localStorage.getItem("sbl." + k)',
        'localStorage.getItem(((window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.storage_prefix) || "swb.") + k)'
    )
    html = html.replace(
        'localStorage.setItem("sbl." + k',
        'localStorage.setItem(((window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.storage_prefix) || "swb.") + k'
    )

    # Support "type": "code" in blockHtml
    old_callout_line = 'if (t === "callout" && window.renderCalloutBlockHtml) return window.renderCalloutBlockHtml(b, S.lang, mdInline);'
    new_callout_line = (
        'if (t === "code" && window.renderCodeBlockHtml) return window.renderCodeBlockHtml(b, mdInline);\n    '
        + old_callout_line
    )
    html = html.replace(old_callout_line, new_callout_line, 1)

    # Support pure_zh single-column mode (hide language switcher when it.pure_zh is true)
    old_lang_ctrl = """var langCtrl = hasBlocks ? '<div class="tb-group"><span class="pill"></span><button data-act="lang" data-lang="zh" class="' + (S.lang === "zh" ? "on" : "") + '">纯中文</button><button data-act="lang" data-lang="side" class="' + (S.lang === "side" ? "on" : "") + '">中英左右</button><button data-act="lang" data-lang="interleave" class="' + (S.lang === "interleave" ? "on" : "") + '">中英逐段</button><button data-act="lang" data-lang="en" class="' + (S.lang === "en" ? "on" : "") + '">English</button></div>' : "";"""
    new_lang_ctrl = """var showBilingual = hasBlocks && !it.pure_zh && !(window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.reading_defaults && window.WORKBENCH_CONFIG.reading_defaults.enable_bilingual_toggle === false);
      if (it.pure_zh && S.lang !== "zh") { S.lang = "zh"; }
      var langCtrl = showBilingual ? '<div class="tb-group"><span class="pill"></span><button data-act="lang" data-lang="zh" class="' + (S.lang === "zh" ? "on" : "") + '">纯中文</button><button data-act="lang" data-lang="side" class="' + (S.lang === "side" ? "on" : "") + '">中英左右</button><button data-act="lang" data-lang="interleave" class="' + (S.lang === "interleave" ? "on" : "") + '">中英逐段</button><button data-act="lang" data-lang="en" class="' + (S.lang === "en" ? "on" : "") + '">English</button></div>' : '<span class="badge b-article" style="padding:4px 10px;font-size:12px;">📖 纯中文单栏精读模式</span>';"""
    html = html.replace(old_lang_ctrl, new_lang_ctrl, 1)

    # Generalize core_course category checks to also match core_chapters or primary course category
    html = html.replace(
        'c.id === "core_course"',
        '(c.id === "core_course" || c.id === "core_chapters")'
    )
    html = html.replace(
        'i.category_id === "core_course"',
        '(i.category_id === "core_course" || i.category_id === "core_chapters")'
    )
    html = html.replace(
        'S.cat === "core_course"',
        '(S.cat === "core_course" || S.cat === "core_chapters")'
    )
    html = html.replace(
        'it.category_id === "core_course"',
        '(it.category_id === "core_course" || it.category_id === "core_chapters")'
    )
    html = html.replace(
        'go("#/cat/core_course/"',
        'go("#/cat/" + ((CATS[0] && CATS[0].id) || "core_chapters") + "/"'
    )
    html = html.replace(
        'href="#/cat/core_course" data-act="nav-cat" data-cat="core_course"',
        'href="#/cat/\' + ((CATS[0] && CATS[0].id) || "core_chapters") + \'" data-act="nav-cat" data-cat="\' + ((CATS[0] && CATS[0].id) || "core_chapters") + \'"'
    )

    # Apply dynamic brand title, logo, theme colors, and hero section from window.WORKBENCH_CONFIG
    boot_brand_patch = """
  (function applyWorkbenchBrandConfig() {
    var cfg = window.WORKBENCH_CONFIG;
    if (!cfg) return;
    var br = cfg.brand || {};
    var rootStyle = document.documentElement.style;
    if (br.accent_color) rootStyle.setProperty('--accent', br.accent_color);
    if (br.accent_hover) rootStyle.setProperty('--accent-2', br.accent_hover);
    if (br.accent_soft) rootStyle.setProperty('--accent-soft', br.accent_soft);
    document.querySelectorAll('.brand .logo, .boot-in .logo').forEach(function(el) {
      if (br.logo_text) el.textContent = br.logo_text;
    });
    var topB = document.querySelector('#topbar .brand b');
    if (topB && br.title) topB.textContent = br.title;
    var topSpan = document.querySelector('#topbar .brand span');
    if (topSpan && br.subtitle) topSpan.textContent = br.subtitle;
    var bootB = document.querySelector('#boot .boot-in b');
    if (bootB && br.title) bootB.textContent = br.title;
  })();
"""
    html = html.replace("  applyTheme();", boot_brand_patch + "\n  applyTheme();", 1)

    # Replace hardcoded SBL title and pass-rate chart in renderHome() with dynamic WORKBENCH_CONFIG hero
    old_hero_line = """var hero = '<div class="hero"><div><h1>ACCA SBL 学习工作台</h1><p>Strategic Business Leader · 中英对照 · 2026 正课拆解为 0 + A–J 知识节点与独立闯关舱，融合 Mike 红蓝高亮与 ACCA 官网全套拓展资料。</p><div class="stats"><div class="stat"><b>' + P.cNodeTotal + '</b><span>正课知识节点</span></div><div class="stat"><b>' + P.cQuizTotal + '</b><span>独立闯关舱</span></div><div class="stat"><b>' + (st.articles || 0) + '</b><span>官网技术与指南</span></div><div class="stat"><b>' + (st.pdfs || 0) + '</b><span>官方 PDF 解析</span></div></div><div class="cta" style="margin-top:18px"><a href="#/item/' + startId + '" data-act="nav-item" data-id="' + startId + '">🚀 ' + (P.cDone ? "继续正课学习" : "开始正课学习") + '</a><a class="secondary" href="#/cat/\' + ((CATS[0] && CATS[0].id) || "core_chapters") + \'" data-act="nav-cat" data-cat="\' + ((CATS[0] && CATS[0].id) || "core_chapters") + \'">浏览全部正课节点</a><a class="secondary" href="#/cat/tech_articles" data-act="nav-cat" data-cat="tech_articles">技术文章库</a></div></div><div><div class="passrates"><h3>SBL 近五个考季通过率（ACCA 官网）</h3><div class="pr-bars">' + pr.map(function (p) { return '<div class="pr"><b>' + p.rate + '%</b><i style="height:' + (p.rate * 1.2) + 'px"></i><span>' + esc(p.session) + "</span></div>"; }).join("") + '</div></div><div class="callout">💡 ' + esc(DB.meta.epsm_fact_zh || "考前完成 EPSM 的学员，Strategic Professional 阶段通过率高 25%。") + '</div><div class="progress-card" style="margin-top:12px"><div class="row"><span>📘 核心正课进度</span><b>' + P.cDone + " / " + P.cTotal + " · " + P.cPct + '%</b></div><div class="bar"><i style="width:' + P.cPct + '%"></i></div><div class="prog-sub"><span>知识节点 ' + P.cNodeDone + "/" + P.cNodeTotal + " · 闯关 " + P.cQuizDone + "/" + P.cQuizTotal + '</span></div><div class="row" style="margin-bottom:4px"><span>📚 拓展资料进度</span><b>' + P.eDone + " / " + P.eTotal + " · " + P.ePct + '%</b></div><div class="bar bar-ext"><i style="width:' + P.ePct + '%"></i></div></div></div></div>';"""
    new_hero_line = """var wcfg = window.WORKBENCH_CONFIG || {};
    var whero = wcfg.hero || {};
    var wmetrics = (whero.custom_metrics || []).map(function(m) {
      return '<div class="metric-mini-card"><b>' + esc(m.label) + '</b><span>' + esc(m.value) + '</span></div>';
    }).join("");
    var rightPanelHtml = wmetrics
      ? '<div class="passrates"><h3>⚙️ 引擎核心学习能力矩阵</h3><div class="metric-cards-grid">' + wmetrics + '</div></div>'
      : '<div class="passrates"><h3>核心指标</h3><div class="pr-bars">' + pr.map(function (p) { return '<div class="pr"><b>' + p.rate + '%</b><i style="height:' + (p.rate * 1.2) + 'px"></i><span>' + esc(p.session) + "</span></div>"; }).join("") + '</div></div>';
    var primaryCatId = (CATS[0] && CATS[0].id) || "core_chapters";
    var hero = '<div class="hero"><div><h1>' + esc(whero.headline || DB.meta.title || "通用深度学习工作台引擎") + '</h1><p>' + esc(whero.description || "将任意专业书籍或讲义拆解为红蓝高亮挖空、代码块逐行精讲与四合一零打字点选闯关。") + '</p><div class="stats"><div class="stat"><b>' + P.cNodeTotal + '</b><span>核心知识节点</span></div><div class="stat"><b>' + P.cQuizTotal + '</b><span>四合一闯关舱</span></div><div class="stat"><b>' + (st.blocks || 0) + '</b><span>精讲内容块</span></div><div class="stat"><b>' + (st.articles || 0) + '</b><span>拓展模型与卡片</span></div></div><div class="cta" style="margin-top:18px"><a href="#/item/' + startId + '" data-act="nav-item" data-id="' + startId + '">🚀 ' + (P.cDone ? "继续学习" : "开始第一章学习") + '</a><a class="secondary" href="#/cat/' + primaryCatId + '" data-act="nav-cat" data-cat="' + primaryCatId + '">浏览全部章节节点</a></div></div><div>' + rightPanelHtml + '<div class="callout">' + esc(whero.callout_tip || DB.meta.epsm_fact_zh || "💡 支持红蓝挖空默背、代码块一键复制与四合一洗牌点选闯关。") + '</div><div class="progress-card" style="margin-top:12px"><div class="row"><span>📘 核心章节进度</span><b>' + P.cDone + " / " + P.cTotal + " · " + P.cPct + '%</b></div><div class="bar"><i style="width:' + P.cPct + '%"></i></div><div class="prog-sub"><span>知识节点 ' + P.cNodeDone + "/" + P.cNodeTotal + " · 闯关 " + P.cQuizDone + "/" + P.cQuizTotal + '</span></div></div></div></div>';"""
    html = html.replace(old_hero_line, new_hero_line, 1)

    # Hide empty syllabus/path sections on Home when not used
    html = html.replace(
        "var secs = '<div class=\"h2\">' + ICONS.zap + '考纲 A–J 官网技术文章</div>",
        "var secs = (!ITEMS.some(function(i){return i.category_id==='tech_articles';})) ? '' : '<div class=\"h2\">' + ICONS.zap + '专题技术文章</div>"
    )
    html = html.replace(
        "var path = '<div class=\"h2\">' + ICONS.compass + \"官网推荐备考路径</div>",
        "var path = (!PATH.some(function(id){return !!BY_ID[id];})) ? '' : '<div class=\"h2\">' + ICONS.compass + \"推荐学习路径</div>"
    )

    # Update title and static text labels
    html = html.replace("<title>ACCA SBL 学习工作台</title>", "<title>Study Workbench · 通用学习工作台引擎</title>")
    html = html.replace('document.title = "ACCA SBL 学习工作台";', 'document.title = (window.WORKBENCH_CONFIG && window.WORKBENCH_CONFIG.brand && window.WORKBENCH_CONFIG.brand.title) || "Study Workbench";')
    html = html.replace("2026 高顿讲义：", "章节位置：")
    html = html.replace("数据来源：2026 高顿正课讲义 × Mike 色彩高亮 + ACCA 官网资料", "驱动引擎：Study Workbench Universal Engine")

    out_index = TARGET_WEB_DIR / "index.html"
    out_index.write_text(html, encoding="utf-8")
    print(f"[SUCCESS] Built universal frontend engine at {out_index} ({out_index.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_frontend()
