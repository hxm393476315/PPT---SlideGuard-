from __future__ import annotations

import json
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.analyzer import analyze_presentation
from app.demo import generate_demo_pptx
from app.extractor import extract_rules_from_template
from app.fixer import apply_selected_fixes
from app.presets import PRESETS
from app.schemas import (
    AnalysisReport,
    ExtractTemplateResponse,
    FixRequest,
    FixResponse,
    PresetItem,
    ReanalyzeRequest,
    RuleConfig,
)

# 临时文件存储目录（免数据库，超过 TTL 自动清理）
STORAGE_DIR = Path(tempfile.gettempdir()) / "ppt_checker_sessions"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
FILE_TTL_SECONDS = 3600 * 2  # 2 小时自动过期

# 内存索引：file_id / download_id -> (path, original_filename, created_ts)
UPLOAD_INDEX: dict[str, tuple[Path, str, float]] = {}
DOWNLOAD_INDEX: dict[str, tuple[Path, str, float]] = {}

app = FastAPI(title="PPT 排版与字体自动检查修复服务", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _cleanup_expired() -> None:
    now = time.time()
    for store in (UPLOAD_INDEX, DOWNLOAD_INDEX):
        expired = [k for k, (_, _, ts) in store.items() if now - ts > FILE_TTL_SECONDS]
        for k in expired:
            path, _, _ = store.pop(k)
            try:
                if path.exists():
                    path.unlink()
            except Exception:
                pass


def _validate_pptx(file: UploadFile) -> str:
    filename = file.filename or "untitled.pptx"
    if not filename.lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="仅支持 .pptx 格式的 PowerPoint 文档")
    return filename


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/presets", response_model=list[PresetItem])
def get_presets() -> list[PresetItem]:
    return PRESETS


@app.post("/api/extract-template", response_model=ExtractTemplateResponse)
async def extract_template(file: UploadFile = File(...)) -> ExtractTemplateResponse:
    _cleanup_expired()
    filename = _validate_pptx(file)
    tmp_path = STORAGE_DIR / f"tpl_{uuid.uuid4().hex}.pptx"
    try:
        with tmp_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        return extract_rules_from_template(tmp_path, filename)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"样板解析失败：{exc}") from exc
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


@app.post("/api/analyze", response_model=AnalysisReport)
async def analyze_ppt(
    file: UploadFile = File(...),
    rules_json: str = Form(default=""),
) -> AnalysisReport:
    _cleanup_expired()
    filename = _validate_pptx(file)

    try:
        rules = RuleConfig.model_validate(json.loads(rules_json)) if rules_json.strip() else RuleConfig()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"规则参数格式错误：{exc}") from exc

    file_id = uuid.uuid4().hex
    saved_path = STORAGE_DIR / f"src_{file_id}.pptx"
    try:
        with saved_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        report = analyze_presentation(saved_path, file_id, filename, rules)
        UPLOAD_INDEX[file_id] = (saved_path, filename, time.time())
        return report
    except HTTPException:
        saved_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"PPT 解析失败，请确认文件未损坏或加密：{exc}") from exc


@app.post("/api/demo", response_model=AnalysisReport)
def load_demo_ppt(rules: RuleConfig = RuleConfig()) -> AnalysisReport:
    _cleanup_expired()
    file_id = uuid.uuid4().hex
    saved_path = STORAGE_DIR / f"src_{file_id}.pptx"
    filename = "示例_数字化转型复盘报告.pptx"
    generate_demo_pptx(saved_path)
    report = analyze_presentation(saved_path, file_id, filename, rules)
    UPLOAD_INDEX[file_id] = (saved_path, filename, time.time())
    return report


@app.post("/api/reanalyze", response_model=AnalysisReport)
def reanalyze_ppt(req: ReanalyzeRequest) -> AnalysisReport:
    _cleanup_expired()
    entry = UPLOAD_INDEX.get(req.file_id)
    if entry is None or not entry[0].exists():
        raise HTTPException(status_code=404, detail="文件会话已过期，请重新上传 PPT")
    saved_path, filename, _ = entry
    return analyze_presentation(saved_path, req.file_id, filename, req.rules)


@app.post("/api/fix", response_model=FixResponse)
def fix_ppt(req: FixRequest) -> FixResponse:
    _cleanup_expired()
    entry = UPLOAD_INDEX.get(req.file_id)
    if entry is None or not entry[0].exists():
        raise HTTPException(status_code=404, detail="文件会话已过期，请重新上传 PPT")
    src_path, filename, _ = entry

    download_id = uuid.uuid4().hex
    dst_path = STORAGE_DIR / f"fixed_{download_id}.pptx"
    stem = Path(filename).stem
    download_filename = f"{stem}_已规范.pptx"

    try:
        applied, skipped, summary, after_report = apply_selected_fixes(
            src_path=src_path,
            dst_path=dst_path,
            file_id=req.file_id,
            filename=filename,
            rules=req.rules,
            selected_issue_ids=req.selected_issue_ids,
        )
    except Exception as exc:
        dst_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"执行自动修复失败：{exc}") from exc

    DOWNLOAD_INDEX[download_id] = (dst_path, download_filename, time.time())
    return FixResponse(
        download_id=download_id,
        download_filename=download_filename,
        applied_count=applied,
        skipped_count=skipped,
        summary=summary,
        after_report=after_report,
    )


@app.get("/api/download/{download_id}")
def download_fixed_ppt(download_id: str):
    _cleanup_expired()
    entry = DOWNLOAD_INDEX.get(download_id)
    if entry is None or not entry[0].exists():
        raise HTTPException(status_code=404, detail="下载链接已过期，请重新执行修复")
    path, filename, _ = entry
    encoded = quote(filename)
    return FileResponse(
        path=str(path),
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )
