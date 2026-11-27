export type IssueCategory =
  | 'font_family'
  | 'font_size'
  | 'bounds_margin'
  | 'text_overflow'
  | 'overlap'
  | 'alignment'
  | 'spelling';

export type IssueSeverity = 'error' | 'warning' | 'info';

export type ShapeKind =
  | 'title'
  | 'text'
  | 'table'
  | 'chart'
  | 'group'
  | 'picture'
  | 'shape'
  | 'other';

export interface RuleConfig {
  preset_id: string;
  preset_name: string;
  zh_font: string;
  en_font: string;
  title_size_pt: number;
  subtitle_size_pt: number;
  body_size_pt: number;
  min_body_size_pt: number;
  size_tolerance_pt: number;
  margin_top_pt: number;
  margin_bottom_pt: number;
  margin_left_pt: number;
  margin_right_pt: number;
  align_threshold_pt: number;
  protect_cover_slides: boolean;
  check_font_family: boolean;
  check_font_size: boolean;
  check_bounds_margin: boolean;
  check_text_overflow: boolean;
  check_overlap: boolean;
  check_alignment: boolean;
  check_spelling: boolean;
}

export interface PresetItem {
  id: string;
  name: string;
  description: string;
  rules: RuleConfig;
}

export interface BoxRect {
  left_pt: number;
  top_pt: number;
  width_pt: number;
  height_pt: number;
}

export interface ShapeBox {
  shape_id: number;
  name: string;
  kind: ShapeKind;
  left_pt: number;
  top_pt: number;
  width_pt: number;
  height_pt: number;
  text_preview: string;
  fonts_used: string[];
  font_sizes_pt: number[];
  is_background: boolean;
  proposed_box: BoxRect | null;
}

export interface IssueItem {
  id: string;
  slide_index: number;
  shape_id: number;
  shape_name: string;
  category: IssueCategory;
  severity: IssueSeverity;
  title: string;
  description: string;
  auto_fixable: boolean;
  fix_payload: Record<string, unknown>;
}

export interface SlideSummary {
  slide_index: number;
  is_cover_or_section: boolean;
  cover_reason: string | null;
  title_text: string;
  shapes: ShapeBox[];
  issue_count: number;
}

export interface AnalysisReport {
  file_id: string;
  filename: string;
  slide_width_pt: number;
  slide_height_pt: number;
  slide_count: number;
  rules: RuleConfig;
  slides: SlideSummary[];
  issues: IssueItem[];
  stats: Record<IssueCategory, number>;
}

export interface FixResponse {
  download_id: string;
  download_filename: string;
  applied_count: number;
  skipped_count: number;
  summary: string[];
  after_report: AnalysisReport;
}

export interface ExtractTemplateResponse {
  rules: RuleConfig;
  notes: string[];
}

export const CATEGORY_META: Record<
  IssueCategory,
  { label: string; color: string; bg: string; border: string }
> = {
  font_family: {
    label: '字体统一',
    color: 'text-indigo-700',
    bg: 'bg-indigo-50',
    border: 'border-indigo-200',
  },
  font_size: {
    label: '字号层级',
    color: 'text-violet-700',
    bg: 'bg-violet-50',
    border: 'border-violet-200',
  },
  bounds_margin: {
    label: '越界/边距',
    color: 'text-rose-700',
    bg: 'bg-rose-50',
    border: 'border-rose-200',
  },
  text_overflow: {
    label: '文本溢出',
    color: 'text-orange-700',
    bg: 'bg-orange-50',
    border: 'border-orange-200',
  },
  overlap: {
    label: '元素重叠',
    color: 'text-red-700',
    bg: 'bg-red-50',
    border: 'border-red-200',
  },
  alignment: {
    label: '对齐偏差',
    color: 'text-sky-700',
    bg: 'bg-sky-50',
    border: 'border-sky-200',
  },
  spelling: {
    label: '错别字/拼写',
    color: 'text-teal-700',
    bg: 'bg-teal-50',
    border: 'border-teal-200',
  },
};

export const DEFAULT_RULES: RuleConfig = {
  preset_id: 'business',
  preset_name: '商务汇报',
  zh_font: '微软雅黑',
  en_font: 'Arial',
  title_size_pt: 24,
  subtitle_size_pt: 18,
  body_size_pt: 14,
  min_body_size_pt: 11,
  size_tolerance_pt: 1.5,
  margin_top_pt: 32,
  margin_bottom_pt: 28,
  margin_left_pt: 36,
  margin_right_pt: 36,
  align_threshold_pt: 8,
  protect_cover_slides: true,
  check_font_family: true,
  check_font_size: false,
  check_bounds_margin: true,
  check_text_overflow: true,
  check_overlap: true,
  check_alignment: true,
  check_spelling: true,
};
