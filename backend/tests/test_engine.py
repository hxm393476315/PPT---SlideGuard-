from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Pt

from app.analyzer import analyze_presentation
from app.demo import generate_demo_pptx
from app.extractor import extract_rules_from_template
from app.fixer import apply_selected_fixes
from app.main import app
from app.schemas import RuleConfig
from app.utils.ooxml import collect_shape_fonts, _ensure_rpr, set_rpr_fonts


def test_analyze_and_fix_demo_pptx(tmp_path: Path):
    src = generate_demo_pptx(tmp_path / "demo.pptx")
    rules = RuleConfig(zh_font="微软雅黑", en_font="Arial")

    report = analyze_presentation(src, "f1", "demo.pptx", rules)
    assert report.slide_count == 4
    assert report.slides[0].is_cover_or_section is True
    assert report.stats["font_family"] >= 4
    assert report.stats["bounds_margin"] >= 1
    assert report.stats["overlap"] >= 1
    assert report.stats["text_overflow"] >= 1
    assert report.stats["alignment"] >= 1
    assert report.stats["spelling"] >= 1

    # 默认规则下不随意改动字号
    assert report.stats["font_size"] == 0

    # 全选可修复项执行修复
    fixable_ids = [i.id for i in report.issues if i.auto_fixable]
    dst = tmp_path / "fixed.pptx"
    applied, skipped, summary, after = apply_selected_fixes(
        src, dst, "f1", "demo.pptx", rules, fixable_ids
    )
    assert applied == len(fixable_ids)
    assert skipped == 0
    assert dst.exists()
    assert after.stats["font_family"] == 0
    assert after.stats["bounds_margin"] == 0
    assert after.stats["spelling"] == 0

    # 验证颜色、加粗、所有原稿字号被完整保留，且画布内无重叠无不对齐的标题位置绝对不变
    prs_src = Presentation(str(src))
    prs_fixed = Presentation(str(dst))
    cover_title = prs_fixed.slides[0].shapes[0]
    run0 = cover_title.text_frame.paragraphs[0].runs[0]
    assert run0.font.size == Pt(40)
    assert run0.font.bold is True
    assert run0.font.color.rgb == RGBColor(30, 58, 138)
    zh_set, en_set = collect_shape_fonts(cover_title)
    assert zh_set == {"微软雅黑"}
    assert en_set == {"Arial"}

    # 第 2 页标题位于 (16, 18)，既未越界也未重叠/不对齐，位置和 29pt 字号必须保持原样
    s2_title_src = prs_src.slides[1].shapes[0]
    s2_title_fixed = prs_fixed.slides[1].shapes[0]
    assert s2_title_fixed.left == s2_title_src.left
    assert s2_title_fixed.top == s2_title_src.top
    assert s2_title_fixed.text_frame.paragraphs[0].runs[0].font.size == Pt(29)

    # 验证表格内部字体已统一
    table_shape = prs_fixed.slides[3].shapes[1]
    t_zh, t_en = collect_shape_fonts(table_shape)
    assert t_zh == {"微软雅黑"}
    assert t_en == {"Arial"}


def test_extract_rules_from_template(tmp_path: Path):
    prs = Presentation()
    prs.slide_width = Pt(960)
    prs.slide_height = Pt(540)
    blank = prs.slide_layouts[6]

    # 第 1 页封面
    s1 = prs.slides.add_slide(blank)
    b1 = s1.shapes.add_textbox(Pt(100), Pt(200), Pt(600), Pt(60))
    r1 = b1.text_frame.paragraphs[0].add_run()
    r1.text = "标准样板封面"
    r1.font.size = Pt(42)
    set_rpr_fonts(_ensure_rpr(r1._r), "思源黑体 CN", "Helvetica Neue")

    # 第 2 页正文标准
    s2 = prs.slides.add_slide(blank)
    t = s2.shapes.add_textbox(Pt(48), Pt(40), Pt(864), Pt(44))
    rt = t.text_frame.paragraphs[0].add_run()
    rt.text = "标准标题样式 Title"
    rt.font.size = Pt(26)
    set_rpr_fonts(_ensure_rpr(rt._r), "思源黑体 CN", "Helvetica Neue")

    body = s2.shapes.add_textbox(Pt(48), Pt(110), Pt(864), Pt(380))
    rb = body.text_frame.paragraphs[0].add_run()
    rb.text = "标准正文内容 Body 2026"
    rb.font.size = Pt(15)
    set_rpr_fonts(_ensure_rpr(rb._r), "思源黑体 CN", "Helvetica Neue")

    tpl_path = tmp_path / "company_template.pptx"
    prs.save(str(tpl_path))

    res = extract_rules_from_template(tpl_path, "company_template.pptx")
    assert res.rules.zh_font == "思源黑体 CN"
    assert res.rules.en_font == "Helvetica Neue"
    assert res.rules.title_size_pt == 26.0
    assert res.rules.body_size_pt == 15.0
    assert res.rules.margin_left_pt == 48.0


def test_api_endpoints(tmp_path: Path):
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    presets = client.get("/api/presets").json()
    assert len(presets) == 3

    # 测试一键加载示例并修复下载
    demo_res = client.post("/api/demo", json=RuleConfig().model_dump())
    assert demo_res.status_code == 200
    report = demo_res.json()
    assert report["slide_count"] == 4

    fixable_ids = [i["id"] for i in report["issues"] if i["auto_fixable"]]
    fix_res = client.post(
        "/api/fix",
        json={
            "file_id": report["file_id"],
            "rules": report["rules"],
            "selected_issue_ids": fixable_ids,
        },
    )
    assert fix_res.status_code == 200
    fix_data = fix_res.json()
    assert fix_data["applied_count"] == len(fixable_ids)

    dl_res = client.get(f"/api/download/{fix_data['download_id']}")
    assert dl_res.status_code == 200
    assert len(dl_res.content) > 1000


def test_spelling_check_and_preserve_styles(tmp_path: Path):
    from app.utils.spellcheck import check_text_spelling

    # 验证常见缩写/驼峰/URL 不会误报，错别字与拼写错误可精准检出
    findings = check_text_spelling(
        "KPI 与 OOXML 和 TraceID 正常；以经完成 Data analisis，详见 https://example.com/presntation"
    )
    wrongs = {(f.lang, f.wrong): f.suggestion for f in findings}
    assert wrongs[("zh", "以经")] == "已经"
    assert wrongs[("en", "analisis")] == "analysis"
    assert ("en", "KPI") not in wrongs
    assert ("en", "TraceID") not in wrongs
    assert ("en", "presntation") not in wrongs
