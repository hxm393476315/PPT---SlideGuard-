from __future__ import annotations

import math
from pathlib import Path
from typing import Optional
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER

from app.schemas import (
    AnalysisReport,
    BoxRect,
    IssueItem,
    RuleConfig,
    ShapeBox,
    ShapeKind,
    SlideSummary,
)
from app.utils.ooxml import (
    collect_shape_font_sizes,
    collect_shape_fonts,
    emu_to_pt,
    extract_theme_fonts,
    has_cjk,
)
from app.utils.spellcheck import collect_shape_spelling_findings


def _get_shape_kind(shape, slide_h: float, sizes: list[float]) -> ShapeKind:
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        return "group"
    if getattr(shape, "has_table", False):
        return "table"
    if getattr(shape, "has_chart", False):
        return "chart"
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        return "picture"
    if getattr(shape, "has_text_frame", False):
        if shape.is_placeholder:
            try:
                ph_type = shape.placeholder_format.type
                if ph_type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                    return "title"
            except Exception:
                pass
        top = emu_to_pt(shape.top)
        if top <= slide_h * 0.22 and sizes and max(sizes) >= 20.0:
            return "title"
        return "text"
    if shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
        return "shape"
    return "other"


def _is_background_shape(shape, left: float, top: float, width: float, height: float, slide_w: float, slide_h: float, text: str) -> bool:
    area_ratio = (width * height) / max(slide_w * slide_h, 1.0)
    if area_ratio >= 0.55 and not text.strip():
        return True
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE and area_ratio >= 0.60:
        return True
    # 贴边细长装饰条（无文本）
    if not text.strip() and (height <= 8.0 or width <= 8.0):
        return True
    # 顶部/底部通栏色块背景（无文本）
    if not text.strip() and width >= slide_w * 0.85 and (top <= 4.0 or top + height >= slide_h - 4.0):
        return True
    return False


def _detect_cover_or_section(slide, slide_index: int, total_slides: int, shapes_meta: list[dict], rules: RuleConfig) -> tuple[bool, Optional[str]]:
    if not rules.protect_cover_slides:
        return False, None
    layout_name = (slide.slide_layout.name or "").lower()
    if slide_index == 1 and total_slides >= 2:
        return True, "首页封面保护"
    if any(k in layout_name for k in ("title slide", "section", "封面", "章节", "过渡")):
        return True, f"版式识别为封面/过渡页 ({slide.slide_layout.name})"

    text_shapes = [m for m in shapes_meta if m["text"].strip() and not m["is_bg"]]
    total_chars = sum(len(m["text"].strip()) for m in text_shapes)
    max_font = max((max(m["sizes"]) for m in text_shapes if m["sizes"]), default=0.0)
    if 1 <= len(text_shapes) <= 2 and total_chars <= 60 and max_font >= rules.title_size_pt * 1.25:
        return True, "大字标题过渡页保护"
    return False, None


def _estimate_text_height_pt(shape, width_pt: float, default_size_pt: float) -> tuple[float, float]:
    """估算文本框内容所需的最小高度(pt)，返回 (estimated_height_pt, effective_max_size_pt)。"""
    if not getattr(shape, "has_text_frame", False):
        return 0.0, default_size_pt
    tf = shape.text_frame
    pad_l = emu_to_pt(tf.margin_left) if tf.margin_left is not None else 7.2
    pad_r = emu_to_pt(tf.margin_right) if tf.margin_right is not None else 7.2
    pad_t = emu_to_pt(tf.margin_top) if tf.margin_top is not None else 3.6
    pad_b = emu_to_pt(tf.margin_bottom) if tf.margin_bottom is not None else 3.6

    avail_w = max(width_pt - pad_l - pad_r, 12.0)
    total_h = pad_t + pad_b
    max_sz = default_size_pt

    for para in tf.paragraphs:
        text = para.text or ""
        para_sizes = [
            round(r.font.size.pt, 1)
            for r in para.runs
            if (r.text or "").strip() and r.font.size is not None
        ]
        if para_sizes:
            sz = max(para_sizes)
        elif para.font.size is not None:
            sz = round(para.font.size.pt, 1)
        else:
            sz = default_size_pt
        max_sz = max(max_sz, sz)

        if not text.strip():
            total_h += sz * 1.1
            continue

        # 逐字符估算宽度
        line_w = 0.0
        for ch in text:
            if ch == "\n":
                line_w += avail_w
            elif has_cjk(ch):
                line_w += sz * 1.02
            else:
                line_w += sz * 0.56

        lines = max(1, math.ceil(line_w / avail_w))
        line_spacing = 1.32
        total_h += lines * sz * line_spacing + 3.0

    return round(total_h, 1), max_sz


def analyze_presentation(
    pptx_path: Path,
    file_id: str,
    filename: str,
    rules: RuleConfig,
) -> AnalysisReport:
    prs = Presentation(str(pptx_path))
    slide_w = emu_to_pt(prs.slide_width)
    slide_h = emu_to_pt(prs.slide_height)
    theme_zh, theme_en = extract_theme_fonts(prs)
    total_slides = len(prs.slides)

    slides_out: list[SlideSummary] = []
    issues: list[IssueItem] = []
    issue_seq = 0

    def next_id(prefix: str, slide_idx: int, shape_id: int) -> str:
        nonlocal issue_seq
        issue_seq += 1
        return f"s{slide_idx}-{prefix}-{shape_id}-{issue_seq}"

    for slide_idx, slide in enumerate(prs.slides, start=1):
        shapes_meta: list[dict] = []
        slide_title = ""

        for shape in slide.shapes:
            left = emu_to_pt(shape.left)
            top = emu_to_pt(shape.top)
            width = emu_to_pt(shape.width)
            height = emu_to_pt(shape.height)
            text = ""
            if getattr(shape, "has_text_frame", False):
                text = (shape.text_frame.text or "").strip()
            sizes = collect_shape_font_sizes(shape)
            zh_fonts, en_fonts = collect_shape_fonts(shape, theme_zh, theme_en)
            kind = _get_shape_kind(shape, slide_h, sizes)
            is_bg = _is_background_shape(shape, left, top, width, height, slide_w, slide_h, text)

            if kind == "title" and text and not slide_title:
                slide_title = text.replace("\n", " ")[:40]

            shapes_meta.append(
                {
                    "shape": shape,
                    "shape_id": shape.shape_id,
                    "name": shape.name or f"元素 {shape.shape_id}",
                    "kind": kind,
                    "left": left,
                    "top": top,
                    "width": width,
                    "height": height,
                    "text": text,
                    "sizes": sorted(set(sizes)),
                    "zh_fonts": sorted(zh_fonts),
                    "en_fonts": sorted(en_fonts),
                    "is_bg": is_bg,
                    # 用于追踪应用建议修复后的预测框
                    "prop_left": left,
                    "prop_top": top,
                    "prop_width": width,
                    "prop_height": height,
                    "box_changed": False,
                }
            )

        is_cover, cover_reason = _detect_cover_or_section(
            slide, slide_idx, total_slides, shapes_meta, rules
        )
        slide_issue_start = len(issues)

        # 1) 字体族统一检查（覆盖普通文本框、表格、组合图形、图表）
        if rules.check_font_family:
            for m in shapes_meta:
                bad_zh = [f for f in m["zh_fonts"] if f.lower() != rules.zh_font.lower()]
                bad_en = [f for f in m["en_fonts"] if f.lower() != rules.en_font.lower()]
                if bad_zh or bad_en:
                    details = []
                    if bad_zh:
                        details.append(f"中文当前为 {', '.join(bad_zh)} → 目标 {rules.zh_font}")
                    if bad_en:
                        details.append(f"英文/数字当前为 {', '.join(bad_en)} → 目标 {rules.en_font}")
                    scope_note = ""
                    if m["kind"] in ("table", "group", "chart"):
                        scope_note = "（仅替换内部字体，不改动布局）"
                    issues.append(
                        IssueItem(
                            id=next_id("font", slide_idx, m["shape_id"]),
                            slide_index=slide_idx,
                            shape_id=m["shape_id"],
                            shape_name=m["name"],
                            category="font_family",
                            severity="warning",
                            title="中英文字体不统一",
                            description="；".join(details) + scope_note,
                            auto_fixable=True,
                            fix_payload={
                                "zh_font": rules.zh_font,
                                "en_font": rules.en_font,
                            },
                        )
                    )

        # 2) 字号层级规范检查（保守策略：跳过封面/过渡页，跳过表格/组合/图表）
        if rules.check_font_size and not is_cover:
            for m in shapes_meta:
                if m["kind"] not in ("title", "text") or not m["sizes"] or m["is_bg"]:
                    continue
                target_sz = rules.title_size_pt if m["kind"] == "title" else rules.body_size_pt
                # 如果正文明显属于小节副标题（靠近 subtitle_size_pt 且字数较短），按副标题标准判断
                if (
                    m["kind"] == "text"
                    and len(m["text"]) <= 28
                    and abs(max(m["sizes"]) - rules.subtitle_size_pt) < abs(max(m["sizes"]) - rules.body_size_pt)
                ):
                    target_sz = rules.subtitle_size_pt

                deviated = [s for s in m["sizes"] if abs(s - target_sz) > rules.size_tolerance_pt]
                if deviated:
                    role_label = "标题" if m["kind"] == "title" else (
                        "副标题" if target_sz == rules.subtitle_size_pt else "正文"
                    )
                    cur_str = " / ".join(f"{s:g}pt" for s in m["sizes"])
                    issues.append(
                        IssueItem(
                            id=next_id("size", slide_idx, m["shape_id"]),
                            slide_index=slide_idx,
                            shape_id=m["shape_id"],
                            shape_name=m["name"],
                            category="font_size",
                            severity="warning",
                            title=f"{role_label}字号偏离规范",
                            description=f"当前字号 {cur_str}，超出 {role_label}标准 {target_sz:g}pt（容差 ±{rules.size_tolerance_pt:g}pt）",
                            auto_fixable=True,
                            fix_payload={"target_size_pt": target_sz, "role": role_label},
                        )
                    )

        # 3) 画布越界检查（仅修正真正超出画布边界的元素，不随意挪动画布内无重叠、无不对齐的正常文字）
        if rules.check_bounds_margin:
            min_l = 0.0
            min_t = 0.0
            max_r = slide_w
            max_b = slide_h

            for m in shapes_meta:
                if m["is_bg"] or m["width"] <= 1.0 or m["height"] <= 1.0:
                    continue
                l, t, w, h = m["prop_left"], m["prop_top"], m["prop_width"], m["prop_height"]
                r = l + w
                b = t + h

                reasons = []
                new_l, new_t, new_w, new_h = l, t, w, h

                if l < min_l - 1.0:
                    reasons.append(f"左侧超出画布边界 {abs(round(l, 1)):g}pt")
                    new_l = min_l
                if t < min_t - 1.0:
                    reasons.append(f"顶部超出画布边界 {abs(round(t, 1)):g}pt")
                    new_t = min_t
                if new_l + new_w > max_r + 1.0:
                    reasons.append(f"右侧超出画布边界 {round((r - max_r), 1):g}pt")
                    avail_w = max(max_r - min_l, 40.0)
                    if new_w <= avail_w:
                        new_l = max_r - new_w
                    else:
                        new_l = min_l
                        new_w = avail_w
                if new_t + new_h > max_b + 1.0:
                    reasons.append(f"底部超出画布边界 {round((b - max_b), 1):g}pt")
                    avail_h = max(max_b - min_t, 24.0)
                    if new_h <= avail_h:
                        new_t = max_b - new_h
                    else:
                        new_t = min_t
                        new_h = avail_h

                if reasons:
                    m["prop_left"] = round(new_l, 1)
                    m["prop_top"] = round(new_t, 1)
                    m["prop_width"] = round(new_w, 1)
                    m["prop_height"] = round(new_h, 1)
                    m["box_changed"] = True
                    issues.append(
                        IssueItem(
                            id=next_id("margin", slide_idx, m["shape_id"]),
                            slide_index=slide_idx,
                            shape_id=m["shape_id"],
                            shape_name=m["name"],
                            category="bounds_margin",
                            severity="error",
                            title="元素超出画布边界",
                            description="；".join(reasons),
                            auto_fixable=True,
                            fix_payload={
                                "target_left_pt": m["prop_left"],
                                "target_top_pt": m["prop_top"],
                                "target_width_pt": m["prop_width"],
                                "target_height_pt": m["prop_height"],
                            },
                        )
                    )

        # 4) 文本框溢出估算检查（仅在明显溢出时拉高文本框，绝不擅自缩小字号）
        if rules.check_text_overflow:
            max_b = slide_h - 8.0
            for m in shapes_meta:
                if m["kind"] not in ("title", "text") or not m["text"].strip() or m["is_bg"]:
                    continue
                default_sz = rules.title_size_pt if m["kind"] == "title" else rules.body_size_pt
                est_h, _ = _estimate_text_height_pt(m["shape"], m["prop_width"], default_sz)
                if est_h > m["prop_height"] * 1.25 and (est_h - m["prop_height"]) >= 12.0:
                    max_allowed_h = max(m["prop_height"], max_b - m["prop_top"])
                    target_h = round(min(est_h + 4.0, max_allowed_h), 1)
                    can_expand = target_h > m["prop_height"] + 2.0
                    if can_expand:
                        m["prop_height"] = target_h
                        m["box_changed"] = True
                    desc = (
                        f"估算文本所需高度约 {est_h:g}pt，当前框高仅 {m['height']:g}pt；"
                        + (
                            f"建议拉高框高至 {target_h:g}pt（保持原字号不变）"
                            if can_expand
                            else "下方空间不足，建议手动精简文案或调整框高（不自动缩放字号）"
                        )
                    )
                    issues.append(
                        IssueItem(
                            id=next_id("overflow", slide_idx, m["shape_id"]),
                            slide_index=slide_idx,
                            shape_id=m["shape_id"],
                            shape_name=m["name"],
                            category="text_overflow",
                            severity="error",
                            title="文本框内容可能溢出",
                            description=desc,
                            auto_fixable=can_expand,
                            fix_payload={"target_height_pt": target_h} if can_expand else {},
                        )
                    )

        # 5) 内容块重叠检测（仅检测带文本或表格/图表的非背景元素）
        if rules.check_overlap and not is_cover:
            content_blocks = [
                m
                for m in shapes_meta
                if not m["is_bg"]
                and (m["text"].strip() or m["kind"] in ("table", "chart"))
                and m["width"] > 10
                and m["height"] > 10
            ]
            content_blocks.sort(key=lambda x: (x["prop_top"], x["prop_left"]))
            max_b = slide_h - rules.margin_bottom_pt

            for i in range(len(content_blocks)):
                for j in range(i + 1, len(content_blocks)):
                    a = content_blocks[i]
                    b = content_blocks[j]
                    ox = min(a["prop_left"] + a["prop_width"], b["prop_left"] + b["prop_width"]) - max(
                        a["prop_left"], b["prop_left"]
                    )
                    oy = min(a["prop_top"] + a["prop_height"], b["prop_top"] + b["prop_height"]) - max(
                        a["prop_top"], b["prop_top"]
                    )
                    if ox > 5.0 and oy > 5.0:
                        inter_area = ox * oy
                        min_area = min(a["prop_width"] * a["prop_height"], b["prop_width"] * b["prop_height"])
                        if inter_area / max(min_area, 1.0) >= 0.06:
                            desired_top = round(a["prop_top"] + a["prop_height"] + 8.0, 1)
                            can_shift = (desired_top + b["prop_height"]) <= (max_b + 4.0)
                            if can_shift:
                                b["prop_top"] = desired_top
                                b["box_changed"] = True
                            issues.append(
                                IssueItem(
                                    id=next_id("overlap", slide_idx, b["shape_id"]),
                                    slide_index=slide_idx,
                                    shape_id=b["shape_id"],
                                    shape_name=b["name"],
                                    category="overlap",
                                    severity="error",
                                    title="内容块发生重叠",
                                    description=(
                                        f"与「{a['name']}」重叠（约 {round(ox)}×{round(oy)}pt），"
                                        + (
                                            f"建议下移至 Y={desired_top:g}pt 避让"
                                            if can_shift
                                            else "下方空间不足，建议手动精简或调整布局"
                                        )
                                    ),
                                    auto_fixable=can_shift,
                                    fix_payload={"target_top_pt": desired_top} if can_shift else {},
                                )
                            )

        # 6) 近邻左对齐 / 顶对齐吸附检测
        if rules.check_alignment and not is_cover:
            align_candidates = [
                m
                for m in shapes_meta
                if not m["is_bg"]
                and m["kind"] in ("title", "text", "table", "chart", "picture")
                and m["width"] > 15
                and m["height"] > 10
            ]
            # 按左边缘聚类
            used_left: set[int] = set()
            by_left = sorted(align_candidates, key=lambda x: x["prop_left"])
            for i, anchor in enumerate(by_left):
                if anchor["shape_id"] in used_left:
                    continue
                cluster = [anchor]
                for other in by_left[i + 1 :]:
                    if other["shape_id"] in used_left:
                        continue
                    diff = abs(other["prop_left"] - anchor["prop_left"])
                    if 2.0 <= diff <= rules.align_threshold_pt:
                        cluster.append(other)
                if len(cluster) >= 2:
                    base_left = anchor["prop_left"]
                    for item in cluster:
                        used_left.add(item["shape_id"])
                    for item in cluster[1:]:
                        diff = round(item["prop_left"] - base_left, 1)
                        item["prop_left"] = base_left
                        item["box_changed"] = True
                        issues.append(
                            IssueItem(
                                id=next_id("alignL", slide_idx, item["shape_id"]),
                                slide_index=slide_idx,
                                shape_id=item["shape_id"],
                                shape_name=item["name"],
                                category="alignment",
                                severity="info",
                                title="左边缘轻微未对齐",
                                description=f"与同列元素「{anchor['name']}」左边缘偏差 {abs(diff):g}pt，建议吸附对齐至 X={base_left:g}pt",
                                auto_fixable=True,
                                fix_payload={"target_left_pt": base_left},
                            )
                        )

            # 按顶边缘聚类（同行并排元素）
            used_top: set[int] = set()
            by_top = sorted(align_candidates, key=lambda x: x["prop_top"])
            for i, anchor in enumerate(by_top):
                if anchor["shape_id"] in used_top:
                    continue
                cluster = [anchor]
                for other in by_top[i + 1 :]:
                    if other["shape_id"] in used_top:
                        continue
                    diff = abs(other["prop_top"] - anchor["prop_top"])
                    # 仅对水平错开（并排）的元素做顶对齐
                    horizontally_separated = (
                        other["prop_left"] >= anchor["prop_left"] + anchor["prop_width"] - 4.0
                        or anchor["prop_left"] >= other["prop_left"] + other["prop_width"] - 4.0
                    )
                    if 2.0 <= diff <= rules.align_threshold_pt and horizontally_separated:
                        cluster.append(other)
                if len(cluster) >= 2:
                    base_top = anchor["prop_top"]
                    for item in cluster:
                        used_top.add(item["shape_id"])
                    for item in cluster[1:]:
                        diff = round(item["prop_top"] - base_top, 1)
                        item["prop_top"] = base_top
                        item["box_changed"] = True
                        issues.append(
                            IssueItem(
                                id=next_id("alignT", slide_idx, item["shape_id"]),
                                slide_index=slide_idx,
                                shape_id=item["shape_id"],
                                shape_name=item["name"],
                                category="alignment",
                                severity="info",
                                title="顶边缘轻微未对齐",
                                description=f"与同行元素「{anchor['name']}」顶边缘偏差 {abs(diff):g}pt，建议吸附对齐至 Y={base_top:g}pt",
                                auto_fixable=True,
                                fix_payload={"target_top_pt": base_top},
                            )
                        )

        # 7) 中文错别字与英文拼写检查（覆盖普通文本框、表格、组合图形）
        if rules.check_spelling:
            for m in shapes_meta:
                findings = collect_shape_spelling_findings(m["shape"])
                if not findings:
                    continue
                replacements = [
                    {"lang": f.lang, "wrong": f.wrong, "right": f.suggestion}
                    for f in findings
                    if f.suggestion
                ]
                zh_items = [
                    f"「{f.wrong}」→「{f.suggestion}」" if f.suggestion else f"「{f.wrong}」"
                    for f in findings
                    if f.lang == "zh"
                ]
                en_items = [
                    f"{f.wrong} → {f.suggestion}" if f.suggestion else f"{f.wrong}（未识别拼写）"
                    for f in findings
                    if f.lang == "en"
                ]
                parts = []
                if zh_items:
                    parts.append("中文疑似错别字：" + "、".join(zh_items))
                if en_items:
                    parts.append("英文疑似拼写错误：" + "、".join(en_items))

                issues.append(
                    IssueItem(
                        id=next_id("spell", slide_idx, m["shape_id"]),
                        slide_index=slide_idx,
                        shape_id=m["shape_id"],
                        shape_name=m["name"],
                        category="spelling",
                        severity="warning",
                        title=f"发现 {len(findings)} 处中英文拼写/错别字问题",
                        description="；".join(parts),
                        auto_fixable=len(replacements) > 0,
                        fix_payload={"replacements": replacements},
                    )
                )

        slide_shapes_out: list[ShapeBox] = []
        for m in shapes_meta:
            fonts_merged = sorted(set(m["zh_fonts"] + m["en_fonts"]))
            proposed = (
                BoxRect(
                    left_pt=m["prop_left"],
                    top_pt=m["prop_top"],
                    width_pt=m["prop_width"],
                    height_pt=m["prop_height"],
                )
                if m["box_changed"]
                else None
            )
            slide_shapes_out.append(
                ShapeBox(
                    shape_id=m["shape_id"],
                    name=m["name"],
                    kind=m["kind"],
                    left_pt=m["left"],
                    top_pt=m["top"],
                    width_pt=m["width"],
                    height_pt=m["height"],
                    text_preview=m["text"].replace("\n", " ")[:40],
                    fonts_used=fonts_merged,
                    font_sizes_pt=m["sizes"],
                    is_background=m["is_bg"],
                    proposed_box=proposed,
                )
            )

        slides_out.append(
            SlideSummary(
                slide_index=slide_idx,
                is_cover_or_section=is_cover,
                cover_reason=cover_reason,
                title_text=slide_title or f"第 {slide_idx} 页",
                shapes=slide_shapes_out,
                issue_count=len(issues) - slide_issue_start,
            )
        )

    stats: dict[str, int] = {
        "font_family": 0,
        "font_size": 0,
        "bounds_margin": 0,
        "text_overflow": 0,
        "overlap": 0,
        "alignment": 0,
        "spelling": 0,
    }
    for item in issues:
        stats[item.category] = stats.get(item.category, 0) + 1

    return AnalysisReport(
        file_id=file_id,
        filename=filename,
        slide_width_pt=slide_w,
        slide_height_pt=slide_h,
        slide_count=total_slides,
        rules=rules,
        slides=slides_out,
        issues=issues,
        stats=stats,
    )
