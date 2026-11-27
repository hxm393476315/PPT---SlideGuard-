from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from spellchecker import SpellChecker

from app.utils.ooxml import iter_text_frames_in_shape

# 高置信度中文常见错别字映射表（避免多义词误报）
ZH_TYPO_MAP: dict[str, str] = {
    "以经": "已经",
    "在次": "再次",
    "做为": "作为",
    "即然": "既然",
    "既使": "即使",
    "因该": "应该",
    "必竟": "毕竟",
    "毕需": "必须",
    "不段": "不断",
    "才取": "采取",
    "成认": "承认",
    "重覆": "重复",
    "重迭": "重叠",
    "达案": "答案",
    "到低": "到底",
    "定单": "订单",
    "防碍": "妨碍",
    "幅射": "辐射",
    "付责": "负责",
    "工俱": "工具",
    "供献": "贡献",
    "布署": "部署",
    "按装": "安装",
    "报歉": "抱歉",
    "决对": "绝对",
    "决择": "抉择",
    "克苦": "刻苦",
    "刻服": "克服",
    "历害": "厉害",
    "连系": "联系",
    "逻缉": "逻辑",
    "编缉": "编辑",
    "名信片": "明信片",
    "莫名奇妙": "莫名其妙",
    "偶而": "偶尔",
    "配和": "配合",
    "偏辟": "偏僻",
    "倾刻": "顷刻",
    "缺泛": "缺乏",
    "松驰": "松弛",
    "题纲": "提纲",
    "通辑": "通缉",
    "无微不致": "无微不至",
    "消毁": "销毁",
    "协做": "协作",
    "一如即往": "一如既往",
    "一愁莫展": "一筹莫展",
    "隐敝": "隐蔽",
    "应接不遐": "应接不暇",
    "再接再励": "再接再厉",
    "震憾": "震撼",
    "直接了当": "直截了当",
    "装钉": "装订",
    "走头无路": "走投无路",
    "做风": "作风",
    "脉博": "脉搏",
    "迫不急待": "迫不及待",
    "默守成规": "墨守成规",
    "水笼头": "水龙头",
    "挺而走险": "铤而走险",
    "报高": "报告",
    "汇抱": "汇报",
    "分折": "分析",
    "统记": "统计",
    "总节": "总结",
    "流成": "流程",
    "数椐": "数据",
    "业雾": "业务",
    "管里": "管理",
    "策落": "策略",
    "目漂": "目标",
    "效律": "效率",
    "质里": "质量",
    "反溃": "反馈",
    "座标": "坐标",
    "发辉": "发挥",
    "显暑": "显著",
    "突波": "突破",
    "提生": "提升",
    "优华": "优化",
    "完散": "完善",
    "体显": "体现",
    "充份": "充分",
    "幅合": "符合",
    "准却": "准确",
    "正却": "正确",
    "一至": "一致",
    "大至": "大致",
    "严各": "严格",
    "严历": "严厉",
}

# 常见英文专业/商务/技术词白名单（小写匹配）
EN_WHITELIST: set[str] = {
    "pptx",
    "ooxml",
    "fastapi",
    "uvicorn",
    "pydantic",
    "typescript",
    "javascript",
    "react",
    "vite",
    "tailwind",
    "tailwindcss",
    "frontend",
    "backend",
    "wireframe",
    "slideguard",
    "slide",
    "slides",
    "textbox",
    "placeholder",
    "localstorage",
    "github",
    "macos",
    "libreoffice",
    "pytest",
    "json",
    "xml",
    "svg",
    "html",
    "css",
    "url",
    "api",
    "apis",
    "kpi",
    "kpis",
    "arr",
    "oom",
    "roi",
    "okr",
    "okrs",
    "saas",
    "b2b",
    "b2c",
    "crm",
    "erp",
    "ai",
    "llm",
    "ui",
    "ux",
    "p99",
    "ms",
    "pt",
    "px",
    "zh",
    "en",
    "cn",
    "vs",
    "etc",
    "eg",
    "ie",
}

_EN_WORD_RE = re.compile(r"\b[A-Za-z]{3,}\b")
_ZH_PATTERN = re.compile("|".join(re.escape(k) for k in sorted(ZH_TYPO_MAP, key=len, reverse=True)))
_URL_OR_EMAIL_RE = re.compile(r"https?://\S+|[\w.+-]+@[\w-]+\.[\w.-]+")

_SPELL_CHECKER: Optional[SpellChecker] = None


def _get_spell_checker() -> SpellChecker:
    global _SPELL_CHECKER
    if _SPELL_CHECKER is None:
        _SPELL_CHECKER = SpellChecker(language="en")
        _SPELL_CHECKER.word_frequency.load_words(list(EN_WHITELIST))
    return _SPELL_CHECKER


@dataclass
class SpellingFinding:
    lang: str  # "zh" | "en"
    wrong: str
    suggestion: Optional[str]
    count: int


def _is_camel_case(word: str) -> bool:
    """识别驼峰命名或专有混合大小写词（如 TraceID、SlideGuard、iPhone）。"""
    if len(word) < 2:
        return False
    has_inner_upper = any(ch.isupper() for ch in word[1:])
    has_lower = any(ch.islower() for ch in word)
    return has_inner_upper and has_lower


def _match_case(src: str, target: str) -> str:
    if src.isupper():
        return target.upper()
    if src[0].isupper():
        return target[0].upper() + target[1:]
    return target


def check_text_spelling(text: str) -> list[SpellingFinding]:
    """检查一段文本中的中文错别字与英文拼写错误，返回去重后的发现列表。"""
    if not text or not text.strip():
        return []

    findings_map: dict[tuple[str, str], SpellingFinding] = {}

    # 1. 中文错别字检测
    for match in _ZH_PATTERN.finditer(text):
        wrong = match.group(0)
        suggestion = ZH_TYPO_MAP[wrong]
        key = ("zh", wrong)
        if key in findings_map:
            findings_map[key].count += 1
        else:
            findings_map[key] = SpellingFinding(lang="zh", wrong=wrong, suggestion=suggestion, count=1)

    # 2. 英文拼写检测（先屏蔽 URL/Email）
    cleaned = _URL_OR_EMAIL_RE.sub(" ", text)
    checker = _get_spell_checker()
    candidate_words: list[str] = []
    for m in _EN_WORD_RE.finditer(cleaned):
        w = m.group(0)
        # 跳过全大写缩写词、驼峰命名、白名单词
        if w.isupper() or _is_camel_case(w) or w.lower() in EN_WHITELIST:
            continue
        candidate_words.append(w)

    if candidate_words:
        unknown_lower = checker.unknown([w.lower() for w in candidate_words])
        for w in candidate_words:
            wl = w.lower()
            if wl not in unknown_lower:
                continue
            corr = checker.correction(wl)
            if corr == wl:
                continue
            suggestion = _match_case(w, corr) if corr else None
            key = ("en", w)
            if key in findings_map:
                findings_map[key].count += 1
            else:
                findings_map[key] = SpellingFinding(
                    lang="en", wrong=w, suggestion=suggestion, count=1
                )

    return list(findings_map.values())


def collect_shape_spelling_findings(shape) -> list[SpellingFinding]:
    """收集 shape 内所有文本框（含表格、组合图形）的中英文错别字/拼写问题。"""
    merged: dict[tuple[str, str], SpellingFinding] = {}
    for tf in iter_text_frames_in_shape(shape):
        for para in tf.paragraphs:
            text = para.text or ""
            for f in check_text_spelling(text):
                key = (f.lang, f.wrong)
                if key in merged:
                    merged[key].count += f.count
                else:
                    merged[key] = f
    return list(merged.values())


def _replace_in_paragraph_runs(para, wrong: str, right: str, is_english: bool) -> int:
    """在保留各 run 原有字体/颜色/字号的前提下，替换段落中的错误词（支持跨 run）。"""
    replaced = 0
    runs = list(para.runs)
    if not runs:
        return 0

    # 先快速处理单 run 内命中的情况
    pattern = re.compile(rf"\b{re.escape(wrong)}\b") if is_english else re.compile(re.escape(wrong))
    for run in runs:
        txt = run.text or ""
        if not txt:
            continue
        new_txt, cnt = pattern.subn(right, txt)
        if cnt > 0:
            run.text = new_txt
            replaced += cnt

    # 若跨 run 拼接才命中的，按偏移定位并安全替换
    full_text = "".join(r.text or "" for r in runs)
    matches = list(pattern.finditer(full_text))
    if not matches:
        return replaced

    # 从后向前替换，避免索引偏移
    for m in reversed(matches):
        start, end = m.start(), m.end()
        pos = 0
        first_hit = True
        for run in runs:
            txt = run.text or ""
            r_len = len(txt)
            r_end = pos + r_len
            if r_end <= start or pos >= end:
                pos = r_end
                continue
            overlap_start = max(0, start - pos)
            overlap_end = min(r_len, end - pos)
            if first_hit:
                run.text = txt[:overlap_start] + right + txt[overlap_end:]
                first_hit = False
            else:
                run.text = txt[:overlap_start] + txt[overlap_end:]
            pos = r_end
        replaced += 1

    return replaced


def apply_shape_spelling_fixes(shape, replacements: list[dict[str, str]]) -> int:
    """应用错别字/拼写替换列表（保留所有 run 样式）。"""
    total = 0
    for tf in iter_text_frames_in_shape(shape):
        for para in tf.paragraphs:
            for item in replacements:
                wrong = item.get("wrong", "")
                right = item.get("right", "")
                lang = item.get("lang", "zh")
                if not wrong or not right:
                    continue
                total += _replace_in_paragraph_runs(para, wrong, right, is_english=(lang == "en"))
    return total
