from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Pt

from app.utils.ooxml import set_rpr_fonts, _ensure_rpr


def _add_textbox(
    slide,
    left_pt: float,
    top_pt: float,
    width_pt: float,
    height_pt: float,
    text: str,
    zh_font: str,
    en_font: str,
    size_pt: float,
    bold: bool = False,
    color_rgb: tuple[int, int, int] = (30, 41, 59),
):
    box = slide.shapes.add_textbox(Pt(left_pt), Pt(top_pt), Pt(width_pt), Pt(height_pt))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color_rgb)
    set_rpr_fonts(_ensure_rpr(run._r), zh_font, en_font)
    return box


def generate_demo_pptx(output_path: Path) -> Path:
    """生成一份包含典型字体混乱、字号偏离、越界、溢出、重叠与对齐偏差的 4 页演示 PPT。"""
    prs = Presentation()
    prs.slide_width = Pt(960)
    prs.slide_height = Pt(540)
    blank = prs.slide_layouts[6]

    # 第 1 页：封面页（大字标题，测试封面保护不被强改字号，但会统一字体）
    s1 = prs.slides.add_slide(blank)
    _add_textbox(
        s1, 90, 175, 780, 75,
        "2026 年度数字化转型复盘报告 Q4",
        zh_font="宋体", en_font="Times New Roman", size_pt=40, bold=True, color_rgb=(30, 58, 138)
    )
    _add_textbox(
        s1, 90, 265, 520, 40,
        "汇报人：产品研发部 · 2026.11",
        zh_font="楷体", en_font="Times New Roman", size_pt=18, color_rgb=(100, 116, 139)
    )

    # 第 2 页：字体混乱 + 侵入左边距 + 近邻左对齐偏差
    s2 = prs.slides.add_slide(blank)
    _add_textbox(
        s2, 16, 18, 520, 44,
        "一、核心业务增长概览 (KPI 2026)",
        zh_font="黑体", en_font="Calibri", size_pt=29, bold=True, color_rgb=(15, 23, 42)
    )
    _add_textbox(
        s2, 42, 95, 400, 120,
        "本季度活跃用户突破 128 万，同比增长 34.5%。重点行业大客户续费率保持在 92% 以上。",
        zh_font="宋体", en_font="Times New Roman", size_pt=17, color_rgb=(51, 65, 85)
    )
    _add_textbox(
        s2, 48, 235, 400, 120,
        "移动端转化漏斗优化后，以经将注册到首单转化周期从 6.2 天缩短至 3.8 天（Data analisis）。",
        zh_font="仿宋", en_font="Verdana", size_pt=14, color_rgb=(51, 65, 85)
    )
    # 右侧超边界文本框
    _add_textbox(
        s2, 540, 102, 435, 250,
        "区域市场亮点：华东区与华南区贡献了 68% 的新增 ARR，海外试水版本已上线 3 个国家。",
        zh_font="微软雅黑", en_font="Arial", size_pt=14, color_rgb=(30, 64, 175)
    )

    # 第 3 页：内容块重叠 + 文本框溢出
    s3 = prs.slides.add_slide(blank)
    _add_textbox(
        s3, 40, 36, 560, 42,
        "二、架构演进与性能瓶颈分析",
        zh_font="微软雅黑", en_font="Arial", size_pt=24, bold=True
    )
    _add_textbox(
        s3, 40, 105, 380, 110,
        "核心网关已完成异步化改造，P99 响应时间从 420ms 降至 85ms，峰值并发支撑能力提升 4 倍。",
        zh_font="宋体", en_font="Arial", size_pt=14
    )
    # 刻意与上一个框重叠
    _add_textbox(
        s3, 55, 180, 380, 95,
        "风险提示：高峰期日志落盘偶发抖动，需要在下月完成冷热数据分离与异步批量写入改造。",
        zh_font="黑体", en_font="Calibri", size_pt=14, color_rgb=(185, 28, 28)
    )
    # 刻意制造文本溢出（高度太矮）
    _add_textbox(
        s3, 480, 105, 420, 46,
        "详细优化清单：1. 引入多级本地缓存降低热点 Key 回源压力；2. 重构报表导出任务为分片流式处理，避免 OOM；3. 统一全链路 TraceID 埋点规范，实现秒级慢查询定位与告警联动。",
        zh_font="微软雅黑", en_font="Arial", size_pt=14
    )

    # 第 4 页：表格字体不统一（保守策略：仅统一表格字体，不改动表格布局）
    s4 = prs.slides.add_slide(blank)
    _add_textbox(
        s4, 40, 36, 520, 42,
        "三、季度项目里程碑排期表",
        zh_font="微软雅黑", en_font="Arial", size_pt=24, bold=True
    )
    table_shape = s4.shapes.add_table(3, 3, Pt(40), Pt(105), Pt(880), Pt(220))
    data = [
        ["阶段", "核心交付物", "目标完成时间"],
        ["Phase 1", "规则引擎与 SVG 线框预览上线", "2026-12"],
        ["Phase 2", "企业级样板规范库与批量校验", "2027-02"],
    ]
    for r_idx, row_vals in enumerate(data):
        for c_idx, val in enumerate(row_vals):
            cell = table_shape.table.cell(r_idx, c_idx)
            cell.text = val
            for p in cell.text_frame.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(14)
                    if r_idx == 0:
                        run.font.bold = True
                    set_rpr_fonts(_ensure_rpr(run._r), "宋体", "Times New Roman")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path
