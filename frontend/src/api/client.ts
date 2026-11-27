import type {
  AnalysisReport,
  ExtractTemplateResponse,
  FixResponse,
  PresetItem,
  RuleConfig,
} from '../types/ppt';

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (data?.detail) return String(data.detail);
  } catch {
    // ignore
  }
  return `请求失败 (${res.status})`;
}

export async function fetchPresets(): Promise<PresetItem[]> {
  const res = await fetch('/api/presets');
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function extractTemplateRules(file: File): Promise<ExtractTemplateResponse> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch('/api/extract-template', {
    method: 'POST',
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function analyzePpt(file: File, rules: RuleConfig): Promise<AnalysisReport> {
  const form = new FormData();
  form.append('file', file);
  form.append('rules_json', JSON.stringify(rules));
  const res = await fetch('/api/analyze', {
    method: 'POST',
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function reanalyzePpt(fileId: string, rules: RuleConfig): Promise<AnalysisReport> {
  const res = await fetch('/api/reanalyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_id: fileId, rules }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function fixPpt(
  fileId: string,
  rules: RuleConfig,
  selectedIssueIds: string[]
): Promise<FixResponse> {
  const res = await fetch('/api/fix', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      file_id: fileId,
      rules,
      selected_issue_ids: selectedIssueIds,
    }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export function getDownloadUrl(downloadId: string): string {
  return `/api/download/${encodeURIComponent(downloadId)}`;
}
