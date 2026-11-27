import React, { useMemo, useState } from 'react';
import { ShieldAlert, Eye, Layers, Sparkles } from 'lucide-react';
import type { IssueItem, RuleConfig, ShapeBox, SlideSummary } from '../types/ppt';

type PreviewMode = 'before' | 'after' | 'overlay';

interface WireframeCanvasProps {
  slide: SlideSummary;
  slideWidth: number;
  slideHeight: number;
  rules: RuleConfig;
  slideIssues: IssueItem[];
  selectedIssueIds: Set<string>;
  selectedShapeId: number | null;
  onSelectShape: (shapeId: number | null) => void;
}

const KIND_STYLE: Record<
  ShapeBox['kind'],
  { fill: string; stroke: string; label: string }
> = {
  title: { fill: '#eef2ff', stroke: '#6366f1', label: '标题' },
  text: { fill: '#f8fafc', stroke: '#64748b', label: '文本' },
  table: { fill: '#ecfdf5', stroke: '#10b981', label: '表格' },
  chart: { fill: '#fffbeb', stroke: '#f59e0b', label: '图表' },
  group: { fill: '#f5f3ff', stroke: '#8b5cf6', label: '组合' },
  picture: { fill: '#f0f9ff', stroke: '#0ea5e9', label: '图片' },
  shape: { fill: '#f1f5f9', stroke: '#94a3b8', label: '图形' },
  other: { fill: '#f1f5f9', stroke: '#94a3b8', label: '元素' },
};

export const WireframeCanvas: React.FC<WireframeCanvasProps> = ({
  slide,
  slideWidth,
  slideHeight,
  rules,
  slideIssues,
  selectedIssueIds,
  selectedShapeId,
  onSelectShape,
}) => {
  const [mode, setMode] = useState<PreviewMode>('overlay');
  const [showMargins, setShowMargins] = useState(true);

  // 按 shape_id 聚合该页的问题
  const issuesByShape = useMemo(() => {
    const map = new Map<number, IssueItem[]>();
    for (const issue of slideIssues) {
      const list = map.get(issue.shape_id) || [];
      list.push(issue);
      map.set(issue.shape_id, list);
    }
    return map;
  }, [slideIssues]);

  const selectedShape = useMemo(
    () => slide.shapes.find((s) => s.shape_id === selectedShapeId) || null,
    [slide.shapes, selectedShapeId]
  );

  // 为画布留出四周 28pt 越界观察区
  const pad = 28;
  const viewBox = `${-pad} ${-pad} ${slideWidth + pad * 2} ${slideHeight + pad * 2}`;

  const hasSelectedLayoutFix = (shapeId: number): boolean => {
    const list = issuesByShape.get(shapeId) || [];
    return list.some(
      (i) =>
        selectedIssueIds.has(i.id) &&
        (i.category === 'bounds_margin' ||
          i.category === 'text_overflow' ||
          i.category === 'overlap' ||
          i.category === 'alignment')
    );
  };

  return (
    <div className="flex h-full flex-col bg-slate-100/80">
      {/* 顶部工具条 */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
            第 {slide.slide_index} 页
          </span>
          <span className="max-w-xs truncate text-sm font-medium text-slate-800">
            {slide.title_text}
          </span>
          {slide.is_cover_or_section && (
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700">
              <ShieldAlert className="h-3 w-3" />
              {slide.cover_reason || '封面/过渡页保护'}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3">
          {/* 预览模式切换 */}
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(
              [
                ['before', '修复前', Eye],
                ['overlay', '对比叠加', Layers],
                ['after', '修复后预览', Sparkles],
              ] as const
            ).map(([m, label, Icon]) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition ${
                  mode === m
                    ? 'bg-white text-indigo-600 shadow-2xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            ))}
          </div>

          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={showMargins}
              onChange={(e) => setShowMargins(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
            />
            安全边距
          </label>
        </div>
      </div>

      {/* SVG 画布容器 */}
      <div
        className="flex flex-1 items-center justify-center overflow-auto p-5"
        onClick={() => onSelectShape(null)}
      >
        <div className="w-full max-w-4xl">
          <svg
            viewBox={viewBox}
            className="h-auto w-full drop-shadow-sm select-none"
            style={{ maxHeight: 'calc(100vh - 235px)' }}
          >
            {/* 越界观察底色 */}
            <rect
              x={-pad}
              y={-pad}
              width={slideWidth + pad * 2}
              height={slideHeight + pad * 2}
              rx={8}
              fill="#e2e8f0"
            />

            {/* 幻灯片白底画布 */}
            <rect
              x={0}
              y={0}
              width={slideWidth}
              height={slideHeight}
              fill="#ffffff"
              stroke="#94a3b8"
              strokeWidth={1.2}
            />

            {/* 安全边距虚线框 */}
            {showMargins && !slide.is_cover_or_section && (
              <rect
                x={rules.margin_left_pt}
                y={rules.margin_top_pt}
                width={Math.max(0, slideWidth - rules.margin_left_pt - rules.margin_right_pt)}
                height={Math.max(0, slideHeight - rules.margin_top_pt - rules.margin_bottom_pt)}
                fill="none"
                stroke="#6366f1"
                strokeWidth={1}
                strokeDasharray="6 4"
                opacity={0.55}
              />
            )}

            {/* 渲染所有元素 */}
            {slide.shapes.map((shape) => {
              const style = KIND_STYLE[shape.kind] || KIND_STYLE.other;
              const shapeIssues = issuesByShape.get(shape.shape_id) || [];
              const hasError = shapeIssues.some((i) => i.severity === 'error');
              const hasWarning = shapeIssues.some((i) => i.severity === 'warning');
              const hasAnyIssue = shapeIssues.length > 0;
              const isSelected = selectedShapeId === shape.shape_id;

              const showProposed =
                shape.proposed_box !== null &&
                hasSelectedLayoutFix(shape.shape_id) &&
                (mode === 'after' || mode === 'overlay');

              const drawBox =
                mode === 'after' && showProposed && shape.proposed_box
                  ? shape.proposed_box
                  : {
                      left_pt: shape.left_pt,
                      top_pt: shape.top_pt,
                      width_pt: shape.width_pt,
                      height_pt: shape.height_pt,
                    };

              const strokeColor =
                mode === 'after' && showProposed
                  ? '#10b981'
                  : hasError
                    ? '#ef4444'
                    : hasWarning
                      ? '#f59e0b'
                      : hasAnyIssue
                        ? '#0ea5e9'
                        : style.stroke;

              return (
                <g
                  key={shape.shape_id}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectShape(shape.shape_id);
                  }}
                  className="cursor-pointer"
                >
                  {/* 原位置或主位置框 */}
                  <rect
                    x={drawBox.left_pt}
                    y={drawBox.top_pt}
                    width={Math.max(drawBox.width_pt, 4)}
                    height={Math.max(drawBox.height_pt, 4)}
                    rx={3}
                    fill={shape.is_background ? '#f1f5f9' : style.fill}
                    fillOpacity={shape.is_background ? 0.35 : 0.85}
                    stroke={isSelected ? '#4f46e5' : strokeColor}
                    strokeWidth={isSelected ? 2.6 : hasAnyIssue ? 1.8 : 1}
                    strokeDasharray={shape.is_background ? '4 4' : undefined}
                  />

                  {/* 叠加模式下，绘制绿色虚线预测新位置 + 位移连线 */}
                  {mode === 'overlay' && showProposed && shape.proposed_box && (
                    <>
                      <rect
                        x={shape.proposed_box.left_pt}
                        y={shape.proposed_box.top_pt}
                        width={Math.max(shape.proposed_box.width_pt, 4)}
                        height={Math.max(shape.proposed_box.height_pt, 4)}
                        rx={3}
                        fill="#10b981"
                        fillOpacity={0.1}
                        stroke="#10b981"
                        strokeWidth={1.6}
                        strokeDasharray="5 3"
                      />
                      <line
                        x1={shape.left_pt + shape.width_pt / 2}
                        y1={shape.top_pt + shape.height_pt / 2}
                        x2={shape.proposed_box.left_pt + shape.proposed_box.width_pt / 2}
                        y2={shape.proposed_box.top_pt + shape.proposed_box.height_pt / 2}
                        stroke="#10b981"
                        strokeWidth={1.4}
                        strokeDasharray="3 2"
                      />
                    </>
                  )}

                  {/* 元素标签与文本摘要 */}
                  {!shape.is_background && drawBox.width_pt >= 36 && drawBox.height_pt >= 16 && (
                    <g pointerEvents="none">
                      <text
                        x={drawBox.left_pt + 6}
                        y={drawBox.top_pt + Math.min(14, drawBox.height_pt - 3)}
                        fontSize={Math.min(10, Math.max(7.5, drawBox.height_pt * 0.28))}
                        fill="#334155"
                        fontWeight={shape.kind === 'title' ? 700 : 500}
                      >
                        {`[${style.label}] ${(shape.text_preview || shape.name).slice(0, 22)}`}
                      </text>
                      {drawBox.height_pt >= 32 && shape.fonts_used.length > 0 && (
                        <text
                          x={drawBox.left_pt + 6}
                          y={drawBox.top_pt + 26}
                          fontSize={8}
                          fill="#64748b"
                        >
                          {shape.fonts_used.slice(0, 2).join(', ')}
                          {shape.font_sizes_pt.length > 0
                            ? ` · ${shape.font_sizes_pt.join('/')}pt`
                            : ''}
                        </text>
                      )}
                    </g>
                  )}

                  {/* 问题角标 */}
                  {hasAnyIssue && (
                    <g pointerEvents="none">
                      <circle
                        cx={drawBox.left_pt + drawBox.width_pt - 2}
                        cy={drawBox.top_pt + 2}
                        r={8}
                        fill={hasError ? '#ef4444' : hasWarning ? '#f59e0b' : '#0ea5e9'}
                      />
                      <text
                        x={drawBox.left_pt + drawBox.width_pt - 2}
                        y={drawBox.top_pt + 5}
                        textAnchor="middle"
                        fontSize={9}
                        fontWeight={700}
                        fill="#ffffff"
                      >
                        {shapeIssues.length}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}
          </svg>

          {/* 图例 */}
          <div className="mt-2.5 flex flex-wrap items-center justify-center gap-4 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs border border-indigo-500 border-dashed" />
              安全版心区
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-red-500" />
              越界/溢出/重叠
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-amber-500" />
              字体/字号/边距警告
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs border border-emerald-500 border-dashed bg-emerald-100" />
              勾选后的预测位置
            </span>
          </div>
        </div>
      </div>

      {/* 底部选中元素属性栏 */}
      <div className="border-t border-slate-200 bg-white px-4 py-2 text-xs text-slate-600">
        {selectedShape ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="font-semibold text-slate-800">{selectedShape.name}</span>
            <span>
              坐标：X={selectedShape.left_pt}pt, Y={selectedShape.top_pt}pt
            </span>
            <span>
              尺寸：{selectedShape.width_pt} × {selectedShape.height_pt}pt
            </span>
            {selectedShape.fonts_used.length > 0 && (
              <span>字体：{selectedShape.fonts_used.join(' / ')}</span>
            )}
            {selectedShape.font_sizes_pt.length > 0 && (
              <span>字号：{selectedShape.font_sizes_pt.join(' / ')}pt</span>
            )}
          </div>
        ) : (
          <span className="text-slate-400">
            画布尺寸：{slideWidth} × {slideHeight}pt · 点击任意元素框可查看坐标与字体详情
          </span>
        )}
      </div>
    </div>
  );
};
