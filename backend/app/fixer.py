from __future__ import annotations

from pathlib import Path
from pptx import Presentation

from app.analyzer import analyze_presentation
from app.schemas import AnalysisReport, IssueItem, RuleConfig
from app.utils.ooxml import (
    apply_shape_fonts,
    apply_text_frame_font_size,
    pt_to_emu,
)
from app.utils.spellcheck import apply_shape_spelling_fixes


def apply_selected_fixes(
    src_path: Path,
    dst_path: Path,
    file_id: str,
    filename: str,
    rules: RuleConfig,
    selected_issue_ids: list[str],
) -> tuple[int, int, list[str], AnalysisReport]:
    """按用户勾选的问题 ID 执行安全修复并保存为新 .pptx，返回修复统计与复检报告。"""
    # 先重新分析获取与当前规则一致的完整问题清单
    report = analyze_presentation(src_path, file_id, filename, rules)
    selected_set = set(selected_issue_ids)
    issues_to_fix: list[IssueItem] = [
        item for item in report.issues if item.id in selected_set and item.auto_fixable
    ]

    prs = Presentation(str(src_path))
    slide_map = {idx: slide for idx, slide in enumerate(prs.slides, start=1)}

    applied_count = 0
    skipped_count = 0
    category_counts: dict[str, int] = {}

    for issue in issues_to_fix:
        slide = slide_map.get(issue.slide_index)
        if slide is None:
            skipped_count += 1
            continue

        target_shape = None
        for shape in slide.shapes:
            if shape.shape_id == issue.shape_id:
                target_shape = shape
                break

        if target_shape is None:
            skipped_count += 1
            continue

        payload = issue.fix_payload
        try:
            if issue.category == "font_family":
                zh_font = payload.get("zh_font", rules.zh_font)
                en_font = payload.get("en_font", rules.en_font)
                apply_shape_fonts(target_shape, zh_font, en_font)

            elif issue.category == "font_size":
                target_sz = payload.get("target_size_pt")
                if target_sz is not None:
                    apply_text_frame_font_size(target_shape, float(target_sz))

            elif issue.category == "bounds_margin":
                if "target_left_pt" in payload:
                    target_shape.left = pt_to_emu(float(payload["target_left_pt"]))
                if "target_top_pt" in payload:
                    target_shape.top = pt_to_emu(float(payload["target_top_pt"]))
                if "target_width_pt" in payload:
                    target_shape.width = pt_to_emu(float(payload["target_width_pt"]))
                if "target_height_pt" in payload:
                    target_shape.height = pt_to_emu(float(payload["target_height_pt"]))

            elif issue.category == "text_overflow":
                if "target_height_pt" in payload:
                    target_shape.height = pt_to_emu(float(payload["target_height_pt"]))
                if getattr(target_shape, "has_text_frame", False):
                    target_shape.text_frame.word_wrap = True

            elif issue.category == "overlap":
                if "target_top_pt" in payload:
                    target_shape.top = pt_to_emu(float(payload["target_top_pt"]))

            elif issue.category == "alignment":
                if "target_left_pt" in payload:
                    target_shape.left = pt_to_emu(float(payload["target_left_pt"]))
                if "target_top_pt" in payload:
                    target_shape.top = pt_to_emu(float(payload["target_top_pt"]))

            elif issue.category == "spelling":
                replacements = payload.get("replacements") or []
                if replacements:
                    apply_shape_spelling_fixes(target_shape, replacements)

            applied_count += 1
            category_counts[issue.category] = category_counts.get(issue.category, 0) + 1
        except Exception:
            skipped_count += 1

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(dst_path))

    label_map = {
        "font_family": "字体统一",
        "font_size": "字号规范",
        "bounds_margin": "边距与越界修正",
        "text_overflow": "文本溢出修正",
        "overlap": "重叠避让",
        "alignment": "元素对齐吸附",
        "spelling": "错别字与英文拼写纠错",
    }
    summary = [
        f"{label_map.get(cat, cat)}：已修复 {cnt} 项"
        for cat, cnt in category_counts.items()
    ]
    if not summary:
        summary = ["未应用任何自动修复项"]

    after_report = analyze_presentation(dst_path, file_id, filename, rules)
    return applied_count, skipped_count, summary, after_report
