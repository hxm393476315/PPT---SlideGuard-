import React, { useRef, useState } from 'react';
import { FileUp, Sparkles, SlidersHorizontal, ShieldCheck, Layers, Type } from 'lucide-react';
import type { RuleConfig } from '../types/ppt';

interface UploadPanelProps {
  rules: RuleConfig;
  loading: boolean;
  onUpload: (file: File) => void;
  onLoadDemo: () => void;
  onOpenRules: () => void;
}

export const UploadPanel: React.FC<UploadPanelProps> = ({
  rules,
  loading,
  onUpload,
  onLoadDemo,
  onOpenRules,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    if (!file.name.toLowerCase().endsWith('.pptx')) {
      alert('请上传 .pptx 格式的 PowerPoint 文档');
      return;
    }
    onUpload(file);
  };

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col items-center justify-center px-6 py-12">
      <div className="mb-8 text-center">
        <div className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
          <Sparkles className="h-3.5 w-3.5" />
          纯规则 OOXML 引擎 · 零重依赖极速体检
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">
          PPT 排版与字体自动检查修复
        </h1>
        <p className="mt-2.5 max-w-xl text-sm leading-relaxed text-slate-500">
          上传 <code className="rounded bg-slate-200/70 px-1.5 py-0.5 text-xs text-slate-700">.pptx</code>{' '}
          文档，自动检测中英文字体混乱、字号偏离、安全边距越界、文本溢出、内容重叠与微偏对齐，支持交互式线框前后对比与按项勾选修复。
        </p>
      </div>

      {/* 拖拽上传区 */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => !loading && inputRef.current?.click()}
        className={`group relative flex w-full cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-8 py-14 transition-all ${
          dragging
            ? 'border-indigo-500 bg-indigo-50/70 scale-[1.01]'
            : 'border-slate-300 bg-white hover:border-indigo-400 hover:bg-slate-50/60'
        } ${loading ? 'pointer-events-none opacity-60' : ''}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pptx"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 transition-transform group-hover:scale-105">
          <FileUp className="h-7 w-7" />
        </div>
        <p className="text-base font-semibold text-slate-800">
          {loading ? '正在解析幻灯片结构与排版规则...' : '点击选择或将 .pptx 文件拖拽至此'}
        </p>
        <p className="mt-1.5 text-xs text-slate-400">
          仅在本地临时会话中解析，无需登录；保留原稿颜色、加粗与封面布局
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
          >
            选择 PPT 文件
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={(e) => {
              e.stopPropagation();
              onLoadDemo();
            }}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-50"
          >
            加载示例问题 PPT 体验
          </button>
        </div>
      </div>

      {/* 当前生效规范摘要卡片 */}
      <div className="mt-6 flex w-full flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-3.5 shadow-2xs">
        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
            <SlidersHorizontal className="h-4 w-4 text-indigo-500" />
            当前规范：{rules.preset_name}
          </span>
          <span className="text-slate-300">|</span>
          <span>
            字体：<strong className="text-slate-800">{rules.zh_font}</strong> /{' '}
            <strong className="text-slate-800">{rules.en_font}</strong>
          </span>
          <span>
            字号：标题 <strong className="text-slate-800">{rules.title_size_pt}pt</strong> · 正文{' '}
            <strong className="text-slate-800">{rules.body_size_pt}pt</strong>
          </span>
          <span>
            边距：左右 <strong className="text-slate-800">{rules.margin_left_pt}pt</strong> · 上下{' '}
            <strong className="text-slate-800">{rules.margin_top_pt}pt</strong>
          </span>
        </div>
        <button
          type="button"
          onClick={onOpenRules}
          className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
        >
          修改规范 / 导入样板 PPT →
        </button>
      </div>

      {/* 能力特性 */}
      <div className="mt-8 grid w-full grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200/80 bg-white p-4">
          <Type className="mb-2 h-5 w-5 text-indigo-500" />
          <h3 className="text-sm font-semibold text-slate-800">中英文字体分离统一</h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">
            直接操作 OOXML 的东亚与拉丁字体节点，覆盖文本框、表格、组合图形与图表，同时完整保留原有颜色与加粗。
          </p>
        </div>
        <div className="rounded-xl border border-slate-200/80 bg-white p-4">
          <Layers className="mb-2 h-5 w-5 text-emerald-500" />
          <h3 className="text-sm font-semibold text-slate-800">线框前后实时对比</h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">
            无需 LibreOffice，通过交互式 SVG 画布清晰标出越界、重叠与对齐偏差，一键预览修复前后的位置变化。
          </p>
        </div>
        <div className="rounded-xl border border-slate-200/80 bg-white p-4">
          <ShieldCheck className="mb-2 h-5 w-5 text-amber-500" />
          <h3 className="text-sm font-semibold text-slate-800">保守安全与样板提取</h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">
            自动识别并保护封面/过渡页大字，支持上传企业标准模板一键提取字体、字号和版心边距规则。
          </p>
        </div>
      </div>
    </div>
  );
};
