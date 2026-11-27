import React, { useRef, useState } from 'react';
import { X, Upload, CheckCircle2, RotateCcw } from 'lucide-react';
import type { PresetItem, RuleConfig } from '../types/ppt';
import { DEFAULT_RULES } from '../types/ppt';

interface RuleConfigPanelProps {
  open: boolean;
  rules: RuleConfig;
  presets: PresetItem[];
  hasDocument: boolean;
  extracting: boolean;
  extractNotes: string[];
  onClose: () => void;
  onChangeRules: (next: RuleConfig) => void;
  onExtractTemplate: (file: File) => void;
  onApplyAndReanalyze: () => void;
}

export const RuleConfigPanel: React.FC<RuleConfigPanelProps> = ({
  open,
  rules,
  presets,
  hasDocument,
  extracting,
  extractNotes,
  onClose,
  onChangeRules,
  onExtractTemplate,
  onApplyAndReanalyze,
}) => {
  const tplInputRef = useRef<HTMLInputElement>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  if (!open) return null;

  const updateField = <K extends keyof RuleConfig>(key: K, value: RuleConfig[K]) => {
    onChangeRules({
      ...rules,
      [key]: value,
      preset_id: key === 'preset_id' ? String(value) : 'custom',
      preset_name: key === 'preset_name' ? String(value) : '自定义规范',
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/35 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
        {/* 顶部标题 */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">排版与字体规范配置</h2>
            <p className="text-xs text-slate-500">配置会自动保存在浏览器本地（localStorage）</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* 内容区 */}
        <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5">
          {/* 1. 预设切换 */}
          <section>
            <h3 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase">
              内置预设规范
            </h3>
            <div className="grid grid-cols-3 gap-2.5">
              {presets.map((p) => {
                const active = rules.preset_id === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => onChangeRules({ ...p.rules })}
                    className={`rounded-xl border p-3 text-left transition ${
                      active
                        ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500'
                        : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                  >
                    <div className="text-sm font-semibold text-slate-800">{p.name}</div>
                    <div className="mt-1 truncate text-[11px] text-slate-500">
                      {p.rules.zh_font} / {p.rules.en_font}
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          {/* 2. 上传样板提取 */}
          <section className="rounded-xl border border-dashed border-indigo-200 bg-indigo-50/40 p-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-indigo-950">从样板 PPT 自动提取规范</h3>
                <p className="mt-0.5 text-xs text-indigo-700/80">
                  上传标准模板 .pptx，自动识别主题/高频字体、标题正文字号与安全边距
                </p>
              </div>
              <input
                ref={tplInputRef}
                type="file"
                accept=".pptx"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = '';
                  if (!f) return;
                  if (!f.name.toLowerCase().endsWith('.pptx')) {
                    setLocalError('仅支持 .pptx 样板文件');
                    return;
                  }
                  setLocalError(null);
                  onExtractTemplate(f);
                }}
              />
              <button
                type="button"
                disabled={extracting}
                onClick={() => tplInputRef.current?.click()}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white shadow-xs hover:bg-indigo-700 disabled:opacity-50"
              >
                <Upload className="h-3.5 w-3.5" />
                {extracting ? '提取中...' : '上传样板'}
              </button>
            </div>
            {localError && <p className="mt-2 text-xs text-rose-600">{localError}</p>}
            {extractNotes.length > 0 && (
              <ul className="mt-3 space-y-1 rounded-lg bg-white/85 p-2.5 text-xs text-slate-700">
                {extractNotes.map((n, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                    <span>{n}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* 3. 字体设置 */}
          <section>
            <h3 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase">
              中英文字体统一
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">中文字体 (a:ea)</span>
                <input
                  type="text"
                  value={rules.zh_font}
                  onChange={(e) => updateField('zh_font', e.target.value)}
                  placeholder="如：微软雅黑 / 思源黑体 CN"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">英文/数字字体 (a:latin)</span>
                <input
                  type="text"
                  value={rules.en_font}
                  onChange={(e) => updateField('en_font', e.target.value)}
                  placeholder="如：Arial / Calibri"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
            </div>
          </section>

          {/* 4. 字号层级 */}
          <section>
            <h3 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase">
              字号层级规范 (pt)
            </h3>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">页面标题</span>
                <input
                  type="number"
                  step="1"
                  value={rules.title_size_pt}
                  onChange={(e) => updateField('title_size_pt', Number(e.target.value) || 24)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">小节副标题</span>
                <input
                  type="number"
                  step="1"
                  value={rules.subtitle_size_pt}
                  onChange={(e) => updateField('subtitle_size_pt', Number(e.target.value) || 18)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">正文标准</span>
                <input
                  type="number"
                  step="1"
                  value={rules.body_size_pt}
                  onChange={(e) => updateField('body_size_pt', Number(e.target.value) || 14)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">允许容差</span>
                <input
                  type="number"
                  step="0.5"
                  value={rules.size_tolerance_pt}
                  onChange={(e) => updateField('size_tolerance_pt', Number(e.target.value) || 0)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </label>
            </div>
          </section>

          {/* 5. 安全边距与对齐 */}
          <section>
            <h3 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase">
              版心安全边距与对齐阈值 (pt)
            </h3>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {(
                [
                  ['margin_left_pt', '左边距'],
                  ['margin_right_pt', '右边距'],
                  ['margin_top_pt', '上边距'],
                  ['margin_bottom_pt', '下边距'],
                  ['align_threshold_pt', '对齐阈值'],
                ] as const
              ).map(([field, label]) => (
                <label key={field} className="block">
                  <span className="text-xs font-medium text-slate-700">{label}</span>
                  <input
                    type="number"
                    step="2"
                    value={rules[field]}
                    onChange={(e) => updateField(field, Number(e.target.value) || 0)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                </label>
              ))}
            </div>
          </section>

          {/* 6. 检查规则开关 */}
          <section>
            <h3 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase">
              启用的检查项与保护策略
            </h3>
            <div className="grid grid-cols-2 gap-2.5">
              {(
                [
                  ['protect_cover_slides', '保护封面与过渡页大字'],
                  ['check_font_family', '中英文字体统一'],
                  ['check_font_size', '强制统一字号层级（默认关闭）'],
                  ['check_bounds_margin', '画布越界拉回（不动正常边距）'],
                  ['check_text_overflow', '严重文本溢出拉高（不改字号）'],
                  ['check_overlap', '内容块重叠避让'],
                  ['check_alignment', '近邻对齐吸附'],
                  ['check_spelling', '中文错别字与英文拼写检查'],
                ] as const
              ).map(([field, label]) => (
                <label
                  key={field}
                  className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <input
                    type="checkbox"
                    checked={rules[field]}
                    onChange={(e) => updateField(field, e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  {label}
                </label>
              ))}
            </div>
          </section>
        </div>

        {/* 底部操作栏 */}
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-5 py-3.5">
          <button
            type="button"
            onClick={() => onChangeRules({ ...DEFAULT_RULES })}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-700"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            恢复默认
          </button>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              关闭
            </button>
            {hasDocument && (
              <button
                type="button"
                onClick={() => {
                  onApplyAndReanalyze();
                  onClose();
                }}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-indigo-700"
              >
                应用规范并重新检测
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
