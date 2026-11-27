import React, { useEffect, useMemo, useState } from 'react';
import {
  SlidersHorizontal,
  Wand2,
  UploadCloud,
  Download,
  Shield,
  Presentation,
  AlertCircle,
} from 'lucide-react';
import {
  analyzePpt,
  extractTemplateRules,
  fetchPresets,
  fixPpt,
  getDownloadUrl,
  reanalyzePpt,
} from './api/client';
import { IssueListPanel } from './components/IssueListPanel';
import { RuleConfigPanel } from './components/RuleConfigPanel';
import { UploadPanel } from './components/UploadPanel';
import { WireframeCanvas } from './components/WireframeCanvas';
import type { AnalysisReport, FixResponse, IssueItem, PresetItem, RuleConfig } from './types/ppt';
import { DEFAULT_RULES } from './types/ppt';

const STORAGE_KEY = 'slideguard_rules_v3';

function loadSavedRules(): RuleConfig {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      return { ...DEFAULT_RULES, ...JSON.parse(raw) };
    }
  } catch {
    // ignore
  }
  return { ...DEFAULT_RULES };
}

export default function App() {
  const [rules, setRules] = useState<RuleConfig>(loadSavedRules);
  const [presets, setPresets] = useState<PresetItem[]>([]);
  const [rulesOpen, setRulesOpen] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [extractNotes, setExtractNotes] = useState<string[]>([]);

  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [fixResult, setFixResult] = useState<FixResponse | null>(null);
  const [showingAfterReport, setShowingAfterReport] = useState(false);

  const [activeSlideIndex, setActiveSlideIndex] = useState(1);
  const [selectedShapeId, setSelectedShapeId] = useState<number | null>(null);
  const [selectedIssueIds, setSelectedIssueIds] = useState<Set<string>>(new Set());

  const [loading, setLoading] = useState(false);
  const [fixing, setFixing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    fetchPresets()
      .then(setPresets)
      .catch(() => {});
  }, []);

  const handleRulesChange = (next: RuleConfig) => {
    setRules(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const applyNewReport = (data: AnalysisReport) => {
    setReport(data);
    setFixResult(null);
    setShowingAfterReport(false);
    setActiveSlideIndex(1);
    setSelectedShapeId(null);
    setSelectedIssueIds(new Set(data.issues.filter((i) => i.auto_fixable).map((i) => i.id)));
  };

  const handleUpload = async (file: File) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await analyzePpt(file, rules);
      applyNewReport(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '文档解析失败');
    } finally {
      setLoading(false);
    }
  };

  const handleLoadDemo = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetch('/api/demo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(rules),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.detail || '示例加载失败');
      }
      const data: AnalysisReport = await res.json();
      applyNewReport(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '示例加载失败');
    } finally {
      setLoading(false);
    }
  };

  const handleExtractTemplate = async (file: File) => {
    setExtracting(true);
    setErrorMsg(null);
    try {
      const res = await extractTemplateRules(file);
      handleRulesChange(res.rules);
      setExtractNotes(res.notes);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '样板提取失败');
    } finally {
      setExtracting(false);
    }
  };

  const handleReanalyze = async () => {
    if (!report) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await reanalyzePpt(report.file_id, rules);
      applyNewReport(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '重新检测失败');
    } finally {
      setLoading(false);
    }
  };

  const handleApplyFix = async () => {
    if (!report || selectedIssueIds.size === 0) return;
    setFixing(true);
    setErrorMsg(null);
    try {
      const res = await fixPpt(report.file_id, rules, Array.from(selectedIssueIds));
      setFixResult(res);
      setShowingAfterReport(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '执行修复失败');
    } finally {
      setFixing(false);
    }
  };

  const activeReport = showingAfterReport && fixResult ? fixResult.after_report : report;

  const currentSlide = useMemo(() => {
    if (!activeReport) return null;
    return (
      activeReport.slides.find((s) => s.slide_index === activeSlideIndex) ||
      activeReport.slides[0] ||
      null
    );
  }, [activeReport, activeSlideIndex]);

  const currentSlideIssues = useMemo(() => {
    if (!activeReport || !currentSlide) return [];
    return activeReport.issues.filter((i) => i.slide_index === currentSlide.slide_index);
  }, [activeReport, currentSlide]);

  const handleToggleIssue = (id: string) => {
    setSelectedIssueIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleSelectAllFixable = (select: boolean) => {
    if (!report) return;
    if (select) {
      setSelectedIssueIds(new Set(report.issues.filter((i) => i.auto_fixable).map((i) => i.id)));
    } else {
      setSelectedIssueIds(new Set());
    }
  };

  const handleFocusIssue = (issue: IssueItem) => {
    setActiveSlideIndex(issue.slide_index);
    setSelectedShapeId(issue.shape_id);
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-50">
      {/* 顶部导航栏 */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 shadow-2xs">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Presentation className="h-4 w-4" />
          </div>
          <div className="leading-tight">
            <span className="text-sm font-bold tracking-tight text-slate-900">SlideGuard</span>
            <span className="ml-2 hidden text-xs text-slate-400 sm:inline">
              PPT 排版与字体体检修复
            </span>
          </div>
          {report && (
            <div className="ml-2 hidden items-center gap-2 rounded-lg bg-slate-100 px-2.5 py-1 text-xs text-slate-600 md:flex">
              <span className="max-w-[200px] truncate font-medium text-slate-800">
                {report.filename}
              </span>
              <span className="text-slate-400">· {report.slide_count} 页</span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setRulesOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-500" />
            <span>规范：{rules.preset_name}</span>
          </button>

          {report && (
            <>
              <button
                type="button"
                onClick={() => {
                  setReport(null);
                  setFixResult(null);
                  setShowingAfterReport(false);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                <UploadCloud className="h-3.5 w-3.5" />
                重新上传
              </button>

              {fixResult && (
                <a
                  href={getDownloadUrl(fixResult.download_id)}
                  download={fixResult.download_filename}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
                >
                  <Download className="h-3.5 w-3.5" />
                  下载已修复 PPT
                </a>
              )}

              {!showingAfterReport && (
                <button
                  type="button"
                  disabled={fixing || selectedIssueIds.size === 0}
                  onClick={handleApplyFix}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-45"
                >
                  <Wand2 className="h-3.5 w-3.5" />
                  {fixing ? '修复中...' : `一键修复 (${selectedIssueIds.size})`}
                </button>
              )}
            </>
          )}
        </div>
      </header>

      {/* 错误提示条 */}
      {errorMsg && (
        <div className="flex items-center justify-between bg-rose-50 px-4 py-2 text-xs text-rose-700 border-b border-rose-200">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={() => setErrorMsg(null)}
            className="font-medium underline"
          >
            关闭
          </button>
        </div>
      )}

      {/* 主体区域 */}
      {!activeReport ? (
        <main className="flex-1 overflow-y-auto">
          <UploadPanel
            rules={rules}
            loading={loading}
            onUpload={handleUpload}
            onLoadDemo={handleLoadDemo}
            onOpenRules={() => setRulesOpen(true)}
          />
        </main>
      ) : (
        <main className="flex min-h-0 flex-1 overflow-hidden">
          {/* 左侧：幻灯片缩略导航 */}
          <aside className="flex w-52 shrink-0 flex-col border-r border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-3 py-2.5 text-xs font-semibold text-slate-600">
              幻灯片列表 ({activeReport.slide_count})
            </div>
            <div className="flex-1 space-y-2 overflow-y-auto p-2.5">
              {activeReport.slides.map((s) => {
                const active = s.slide_index === activeSlideIndex;
                return (
                  <button
                    key={s.slide_index}
                    type="button"
                    onClick={() => {
                      setActiveSlideIndex(s.slide_index);
                      setSelectedShapeId(null);
                    }}
                    className={`w-full rounded-xl border p-2 text-left transition ${
                      active
                        ? 'border-indigo-500 bg-indigo-50/50 ring-1 ring-indigo-500/40'
                        : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                  >
                    {/* 迷你 SVG 缩略图 */}
                    <div className="relative overflow-hidden rounded border border-slate-200 bg-slate-50">
                      <svg
                        viewBox={`0 0 ${activeReport.slide_width_pt} ${activeReport.slide_height_pt}`}
                        className="block h-auto w-full"
                      >
                        <rect
                          x={0}
                          y={0}
                          width={activeReport.slide_width_pt}
                          height={activeReport.slide_height_pt}
                          fill="#ffffff"
                        />
                        {s.shapes.map((sh) => (
                          <rect
                            key={sh.shape_id}
                            x={sh.left_pt}
                            y={sh.top_pt}
                            width={Math.max(sh.width_pt, 4)}
                            height={Math.max(sh.height_pt, 4)}
                            fill={
                              sh.is_background
                                ? '#f1f5f9'
                                : sh.kind === 'title'
                                  ? '#c7d2fe'
                                  : '#cbd5e1'
                            }
                            rx={3}
                          />
                        ))}
                      </svg>
                      {s.is_cover_or_section && (
                        <span
                          title={s.cover_reason || '封面保护'}
                          className="absolute top-1 left-1 rounded bg-amber-100/95 p-0.5 text-amber-700"
                        >
                          <Shield className="h-2.5 w-2.5" />
                        </span>
                      )}
                      {s.issue_count > 0 && (
                        <span className="absolute top-1 right-1 rounded-full bg-rose-500 px-1.5 py-0.2 text-[10px] font-bold text-white">
                          {s.issue_count}
                        </span>
                      )}
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-1">
                      <span className="truncate text-[11px] font-medium text-slate-700">
                        {s.slide_index}. {s.title_text}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </aside>

          {/* 中间：SVG 线框预览画布 */}
          <section className="min-w-0 flex-1">
            {currentSlide && (
              <WireframeCanvas
                slide={currentSlide}
                slideWidth={activeReport.slide_width_pt}
                slideHeight={activeReport.slide_height_pt}
                rules={activeReport.rules}
                slideIssues={currentSlideIssues}
                selectedIssueIds={selectedIssueIds}
                selectedShapeId={selectedShapeId}
                onSelectShape={setSelectedShapeId}
              />
            )}
          </section>

          {/* 右侧：问题诊断与勾选列表 */}
          <aside className="w-[360px] shrink-0">
            <IssueListPanel
              report={activeReport}
              activeSlideIndex={activeSlideIndex}
              selectedIssueIds={selectedIssueIds}
              selectedShapeId={selectedShapeId}
              fixResult={fixResult}
              showingAfterReport={showingAfterReport}
              onToggleIssue={handleToggleIssue}
              onSelectAllFixable={handleSelectAllFixable}
              onFocusIssue={handleFocusIssue}
              onToggleAfterReport={setShowingAfterReport}
            />
          </aside>
        </main>
      )}

      {/* 规范配置抽屉 */}
      <RuleConfigPanel
        open={rulesOpen}
        rules={rules}
        presets={presets}
        hasDocument={Boolean(report)}
        extracting={extracting}
        extractNotes={extractNotes}
        onClose={() => setRulesOpen(false)}
        onChangeRules={handleRulesChange}
        onExtractTemplate={handleExtractTemplate}
        onApplyAndReanalyze={handleReanalyze}
      />
    </div>
  );
}
