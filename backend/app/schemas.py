from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


IssueCategory = Literal[
    "font_family",
    "font_size",
    "bounds_margin",
    "text_overflow",
    "overlap",
    "alignment",
    "spelling",
]

IssueSeverity = Literal["error", "warning", "info"]

ShapeKind = Literal[
    "title",
    "text",
    "table",
    "chart",
    "group",
    "picture",
    "shape",
    "other",
]


class RuleConfig(BaseModel):
    preset_id: str = Field(default="business", description="预设规范标识")
    preset_name: str = Field(default="商务汇报", description="规范名称")
    zh_font: str = Field(default="微软雅黑", description="中文字体 (a:ea)")
    en_font: str = Field(default="Arial", description="英文及数字字体 (a:latin)")
    title_size_pt: float = Field(default=24.0, ge=12.0, le=72.0, description="页面标题标准字号(pt)")
    subtitle_size_pt: float = Field(default=18.0, ge=10.0, le=48.0, description="副标题/小标题标准字号(pt)")
    body_size_pt: float = Field(default=14.0, ge=8.0, le=36.0, description="正文标准字号(pt)")
    min_body_size_pt: float = Field(default=11.0, ge=8.0, le=24.0, description="正文最小允许字号(pt)")
    size_tolerance_pt: float = Field(default=1.5, ge=0.0, le=6.0, description="字号容差(pt)")
    margin_top_pt: float = Field(default=32.0, ge=0.0, le=150.0, description="上安全边距(pt)")
    margin_bottom_pt: float = Field(default=28.0, ge=0.0, le=150.0, description="下安全边距(pt)")
    margin_left_pt: float = Field(default=36.0, ge=0.0, le=150.0, description="左安全边距(pt)")
    margin_right_pt: float = Field(default=36.0, ge=0.0, le=150.0, description="右安全边距(pt)")
    align_threshold_pt: float = Field(default=8.0, ge=2.0, le=30.0, description="近邻对齐吸附阈值(pt)")
    protect_cover_slides: bool = Field(default=True, description="保护封面/章节过渡页大字与布局")
    check_font_family: bool = Field(default=True, description="检查中英文字体统一")
    check_font_size: bool = Field(default=False, description="强制统一字号层级（默认关闭以保留原稿字号）")
    check_bounds_margin: bool = Field(default=True, description="检查画布越界（仅修正超出画布边界的元素）")
    check_text_overflow: bool = Field(default=True, description="检查严重文本溢出（不改动字号）")
    check_overlap: bool = Field(default=True, description="检查内容块重叠")
    check_alignment: bool = Field(default=True, description="检查近邻元素对齐")
    check_spelling: bool = Field(default=True, description="检查中文错别字与英文拼写")


class PresetItem(BaseModel):
    id: str
    name: str
    description: str
    rules: RuleConfig


class BoxRect(BaseModel):
    left_pt: float
    top_pt: float
    width_pt: float
    height_pt: float


class ShapeBox(BaseModel):
    shape_id: int
    name: str
    kind: ShapeKind
    left_pt: float
    top_pt: float
    width_pt: float
    height_pt: float
    text_preview: str = ""
    fonts_used: list[str] = Field(default_factory=list)
    font_sizes_pt: list[float] = Field(default_factory=list)
    is_background: bool = False
    proposed_box: Optional[BoxRect] = None


class IssueItem(BaseModel):
    id: str
    slide_index: int
    shape_id: int
    shape_name: str
    category: IssueCategory
    severity: IssueSeverity
    title: str
    description: str
    auto_fixable: bool = True
    fix_payload: dict[str, Any] = Field(default_factory=dict)


class SlideSummary(BaseModel):
    slide_index: int
    is_cover_or_section: bool = False
    cover_reason: Optional[str] = None
    title_text: str = ""
    shapes: list[ShapeBox] = Field(default_factory=list)
    issue_count: int = 0


class AnalysisReport(BaseModel):
    file_id: str
    filename: str
    slide_width_pt: float
    slide_height_pt: float
    slide_count: int
    rules: RuleConfig
    slides: list[SlideSummary]
    issues: list[IssueItem]
    stats: dict[str, int]


class ReanalyzeRequest(BaseModel):
    file_id: str
    rules: RuleConfig


class FixRequest(BaseModel):
    file_id: str
    rules: RuleConfig
    selected_issue_ids: list[str]


class FixResponse(BaseModel):
    download_id: str
    download_filename: str
    applied_count: int
    skipped_count: int
    summary: list[str]
    after_report: AnalysisReport


class ExtractTemplateResponse(BaseModel):
    rules: RuleConfig
    notes: list[str]
