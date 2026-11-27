import React, { useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Info,
  CheckCircle2,
  Download,
  CheckSquare,
  Square,
} from 'lucide-react';
import type { AnalysisReport, FixResponse, IssueCategory, IssueItem } from '../types/ppt';
import { CATEGORY_META } from '../types/ppt';
import { getDownloadUrl } from '../api/client';

interface IssueListPanelProps {
  report: AnalysisReport;
  activeSlideIndex: number;
  selectedIssueIds: Set<string>;
  selectedShapeId: number | null;
  fixResult: FixResponse | null;
  showingAfterReport: boolean;
  onToggleIssue: (id: string) => void;
  onSelectAllFixable: (select: boolean) => void;
  onFocusIssue: (issue: IssueItem) => void;
  onToggleAfterReport: (showAfter: boolean) => void;
}

export const IssueListPanel: React.FC<IssueListPanelProps> = ({
  report,
  activeSlideIndex,
  selectedIssueIds,
  selectedShapeId,
  fixResult,
  showingAfterReport,
  onToggleIssue,
  onSelectAllFixable,
  onFocusIssue,
  onToggleAfterReport,
}) => {
  const [scope, setScope] = useState<'current' | 'all'>('current');
  const [activeCategory, setActiveCategory] = useState<IssueCategory | 'all'>('all');

  const fixableCount = useMemo(
    () => report.issues.filter((i) => i.auto_fixable).length,
    [report.issues]
  );

  const filteredIssues = useMemo(() => {
    return report.issues.filter((i) => {
      if (scope === 'current' && i.slide_index !== activeSlideIndex) return false;
      if (activeCategory !== 'all' && i.category !== activeCategory) return false;
      return true;
    });
  }, [report.issues, scope, activeSlideIndex, activeCategory]);

  const allSelected = fixableCount > 0 && selectedIssueIds.size >= fixableCount;

  const renderSeverityIcon = (sev: IssueItem['severity']) => {
    if (sev === 'error') return <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />;
    if (sev === 'warning')
      return <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />;
    return <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-500" />;
  };

  return (
    <div className="flex h-full flex-col border-l border-slate-200 bg-white">
      {/* 修复成功提示横幅 */}
      {fixResult && (
        <div className="border-b border-emerald-200 bg-emerald-50/90 p-3.5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-1.5 text-sm font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              已自动修复 {fixResult.applied_count} 项问题
            </div>
            <a
              href={getDownloadUrl(fixResult.download_id)}
              download={fixResult.download_filename}
              className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white shadow-2xs hover:bg-emerald-700"
            >
              <Download className="h-3.5 w-3.5" />
              下载 PPT
            </a>
          </div>
          <ul className="mt-1.5 space-y-0.5 text-[11px] text-emerald-700">
            {fixResult.summary.map((line, idx) => (
              <li key={idx}>• {line}</li>
            ))}
          </ul>
          <div className="mt-2 flex items-center gap-2 text-[11px]">
            <button
              type="button"
              onClick={() => onToggleAfterReport(!showingAfterReport)}
              className="font-medium text-emerald-700 underline hover:text-emerald-900"
            >
              {showingAfterReport ? '切回修复前诊断报告' : '查看修复后复检结果'}
            </button>
          </div>
        </div>
      )}

      {/* 顶部统计与过滤 */}
      <div className="border-b border-slate-200 p-3.5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              {showingAfterReport ? '修复后复检报告' : '诊断问题清单'}
            </h2>
            <p className="text-[11px] text-slate-500">
              {showingAfterReport
                ? `复检剩余 ${report.issues.length} 项问题`
                : `共检出 ${report.issues.length} 项 · 已勾选 ${selectedIssueIds.size}/${fixableCount} 项`}
            </p>
          </div>
          {!showingAfterReport && fixableCount > 0 && (
            <button
              type="button"
              onClick={() => onSelectAllFixable(!allSelected)}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              {allSelected ? (
                <>
                  <CheckSquare className="h-3.5 w-3.5 text-indigo-600" />
                  取消全选
                </>
              ) : (
                <>
                  <Square className="h-3.5 w-3.5" />
                  全选可修复
                </>
              )}
            </button>
          )}
        </div>

        {/* 范围切换：当前页 / 全部页 */}
        <div className="mt-2.5 flex rounded-lg bg-slate-100 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setScope('current')}
            className={`flex-1 rounded-md py-1 font-medium transition ${
              scope === 'current' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'
            }`}
          >
            当前第 {activeSlideIndex} 页
          </button>
          <button
            type="button"
            onClick={() => setScope('all')}
            className={`flex-1 rounded-md py-1 font-medium transition ${
              scope === 'all' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'
            }`}
          >
            全部 {report.slide_count} 页 ({report.issues.length})
          </button>
        </div>

        {/* 分类过滤胶囊 */}
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setActiveCategory('all')}
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition ${
              activeCategory === 'all'
                ? 'bg-slate-800 text-white'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            }`}
          >
            全部
          </button>
          {(Object.keys(CATEGORY_META) as IssueCategory[]).map((cat) => {
            const cnt = report.stats[cat] || 0;
            if (cnt === 0) return null;
            const meta = CATEGORY_META[cat];
            const active = activeCategory === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCategory(active ? 'all' : cat)}
                className={`rounded-full border px-2 py-0.5 text-[11px] font-medium transition ${
                  active
                    ? 'border-indigo-600 bg-indigo-600 text-white'
                    : `${meta.border} ${meta.bg} ${meta.color} hover:opacity-85`
                }`}
              >
                {meta.label} {cnt}
              </button>
            );
          })}
        </div>
      </div>

      {/* 问题列表 */}
      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {filteredIssues.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-14 text-center">
            <CheckCircle2 className="mb-2 h-9 w-9 text-emerald-400" />
            <p className="text-sm font-medium text-slate-700">当前筛选范围内没有问题</p>
            <p className="mt-1 text-xs text-slate-400">字体与排版均符合所选规范</p>
          </div>
        ) : (
          filteredIssues.map((issue) => {
            const meta = CATEGORY_META[issue.category];
            const checked = selectedIssueIds.has(issue.id);
            const isHighlighted =
              issue.slide_index === activeSlideIndex && issue.shape_id === selectedShapeId;

            return (
              <div
                key={issue.id}
                onClick={() => onFocusIssue(issue)}
                className={`cursor-pointer rounded-xl border p-3 transition ${
                  isHighlighted
                    ? 'border-indigo-500 bg-indigo-50/40 ring-1 ring-indigo-500/40'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex items-start gap-2.5">
                  {!showingAfterReport && (
                    <input
                      type="checkbox"
                      disabled={!issue.auto_fixable}
                      checked={checked}
                      onClick={(e) => e.stopPropagation()}
                      onChange={() => onToggleIssue(issue.id)}
                      className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500 disabled:opacity-40"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {renderSeverityIcon(issue.severity)}
                      <span className="text-xs font-semibold text-slate-800">{issue.title}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${meta.bg} ${meta.color}`}
                      >
                        {meta.label}
                      </span>
                      {scope === 'all' && (
                        <span className="ml-auto text-[10px] font-medium text-slate-400">
                          P{issue.slide_index}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                      {issue.description}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400">
                      <span className="truncate">元素：{issue.shape_name}</span>
                      {!issue.auto_fixable && (
                        <span className="shrink-0 text-amber-600">需手动微调</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
