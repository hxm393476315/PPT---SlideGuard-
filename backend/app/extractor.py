from __future__ import annotations

from collections import Counter
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER

from app.schemas import ExtractTemplateResponse, RuleConfig
from app.utils.ooxml import (
    collect_shape_font_sizes,
    collect_shape_fonts,
    emu_to_pt,
    extract_theme_fonts,
)


def extract_rules_from_template(pptx_path: Path, filename: str) -> ExtractTemplateResponse:
    """从样板 .pptx 中自动提取字体、标题/正文字号层级与安全边距。"""
    prs = Presentation(str(pptx_path))
    slide_w = emu_to_pt(prs.slide_width)
    slide_h = emu_to_pt(prs.slide_height)

    theme_zh, theme_en = extract_theme_fonts(prs)
    zh_counter: Counter[str] = Counter()
    en_counter: Counter[str] = Counter()
    title_sizes: Counter[float] = Counter()
    body_sizes: Counter[float] = Counter()

    left_margins: list[float] = []
    top_margins: list[float] = []
    right_margins: list[float] = []
    bottom_margins: list[float] = []

    for idx, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            zh_set, en_set = collect_shape_fonts(shape, theme_zh, theme_en)
            for f in zh_set:
                if f and not f.startswith("+"):
                    zh_counter[f] += 1
            for f in en_set:
                if f and not f.startswith("+"):
                    en_counter[f] += 1

            # 统计边距（跳过封面第1页，过滤背景大图）
            left = emu_to_pt(shape.left)
            top = emu_to_pt(shape.top)
            width = emu_to_pt(shape.width)
            height = emu_to_pt(shape.height)
            area_ratio = (width * height) / max(slide_w * slide_h, 1.0)
            is_bg = area_ratio >= 0.55

            if idx > 1 and not is_bg and width > 20 and height > 12:
                if 10.0 <= left <= 120.0:
                    left_margins.append(left)
                if 10.0 <= top <= 120.0:
                    top_margins.append(top)
                right_gap = slide_w - (left + width)
                bottom_gap = slide_h - (top + height)
                if 10.0 <= right_gap <= 120.0:
                    right_margins.append(right_gap)
                if 10.0 <= bottom_gap <= 120.0:
                    bottom_margins.append(bottom_gap)

            # 统计标题与正文字号（跳过封面页超大标题）
            if idx == 1 and len(prs.slides) > 1:
                continue
            sizes = collect_shape_font_sizes(shape)
            if not sizes:
                continue

            is_title = False
            if shape.is_placeholder:
                try:
                    ph_type = shape.placeholder_format.type
                    if ph_type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                        is_title = True
                except Exception:
                    pass
            if not is_title and top <= slide_h * 0.22 and max(sizes) >= 20.0:
                is_title = True

            for s in sizes:
                if is_title:
                    title_sizes[round(s)] += 1
                else:
                    body_sizes[round(s)] += 1

    zh_font = (zh_counter.most_common(1)[0][0] if zh_counter else None) or theme_zh or "微软雅黑"
    en_font = (en_counter.most_common(1)[0][0] if en_counter else None) or theme_en or "Arial"

    title_size = float(title_sizes.most_common(1)[0][0]) if title_sizes else 24.0
    body_size = float(body_sizes.most_common(1)[0][0]) if body_sizes else 14.0
    if title_size <= body_size:
        title_size = max(body_size + 6.0, 22.0)
    subtitle_size = round((title_size + body_size) / 2.0)

    def _safe_margin(vals: list[float], default: float) -> float:
        if not vals:
            return default
        vals_sorted = sorted(vals)
        # 取 15% 分位作为样板安全边距，避免个别异常元素干扰
        pos = max(0, int(len(vals_sorted) * 0.15))
        return round(vals_sorted[pos], 1)

    m_left = _safe_margin(left_margins, 36.0)
    m_top = _safe_margin(top_margins, 32.0)
    m_right = _safe_margin(right_margins, 36.0)
    m_bottom = _safe_margin(bottom_margins, 28.0)

    rules = RuleConfig(
        preset_id="template",
        preset_name=f"样板提取 ({filename})",
        zh_font=zh_font,
        en_font=en_font,
        title_size_pt=min(max(title_size, 14.0), 60.0),
        subtitle_size_pt=min(max(float(subtitle_size), 12.0), 42.0),
        body_size_pt=min(max(body_size, 10.0), 30.0),
        min_body_size_pt=max(8.0, round(body_size - 3.0, 1)),
        margin_left_pt=m_left,
        margin_top_pt=m_top,
        margin_right_pt=m_right,
        margin_bottom_pt=m_bottom,
    )

    notes = [
        f"中文字体：{zh_font}（{'来自文档高频字体' if zh_counter else '来自主题/默认'}）",
        f"英文字体：{en_font}（{'来自文档高频字体' if en_counter else '来自主题/默认'}）",
        f"字号层级：标题 {rules.title_size_pt:g}pt / 副标题 {rules.subtitle_size_pt:g}pt / 正文 {rules.body_size_pt:g}pt",
        f"安全边距：左 {m_left:g}pt · 右 {m_right:g}pt · 上 {m_top:g}pt · 下 {m_bottom:g}pt",
    ]
    return ExtractTemplateResponse(rules=rules, notes=notes)
