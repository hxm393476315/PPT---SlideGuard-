from __future__ import annotations

from typing import Iterable, Optional
from lxml import etree
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Pt

EMU_PER_PT = 12700.0
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"

# OOXML CT_TextCharacterProperties 子元素顺序（用于保持严格 Schema 兼容性）
_RPR_AFTER_FONTS = {
    f"{{{A_NS}}}sym",
    f"{{{A_NS}}}hlinkClick",
    f"{{{A_NS}}}hlinkMouseOver",
    f"{{{A_NS}}}rtl",
    f"{{{A_NS}}}extLst",
}


def emu_to_pt(value: Optional[int | float]) -> float:
    if value is None:
        return 0.0
    return round(float(value) / EMU_PER_PT, 2)


def pt_to_emu(value: float) -> int:
    return int(round(value * EMU_PER_PT))


def has_cjk(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if (
            0x4E00 <= code <= 0x9FFF
            or 0x3400 <= code <= 0x4DBF
            or 0x3000 <= code <= 0x303F
            or 0xFF00 <= code <= 0xFFEF
        ):
            return True
    return False


def has_latin_or_digit(text: str) -> bool:
    for ch in text:
        if ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9"):
            return True
    return False


def _ensure_rpr(r_elem: etree._Element) -> etree._Element:
    rpr = r_elem.find(f"{{{A_NS}}}rPr")
    if rpr is None:
        rpr = etree.Element(f"{{{A_NS}}}rPr")
        r_elem.insert(0, rpr)
    return rpr


def _set_font_child(rpr: etree._Element, tag_local: str, typeface: str) -> None:
    """在 a:rPr 中按 OOXML 合法顺序设置 a:latin / a:ea / a:cs。"""
    full_tag = f"{{{A_NS}}}{tag_local}"
    elem = rpr.find(full_tag)
    if elem is not None:
        elem.set("typeface", typeface)
        return

    new_elem = etree.Element(full_tag)
    new_elem.set("typeface", typeface)

    # 确定插入位置：latin -> ea -> cs，均在 sym/hlinkClick/rtl/extLst 之前
    order_after = set(_RPR_AFTER_FONTS)
    if tag_local == "latin":
        order_after.update({f"{{{A_NS}}}ea", f"{{{A_NS}}}cs"})
    elif tag_local == "ea":
        order_after.add(f"{{{A_NS}}}cs")

    insert_idx = len(rpr)
    for idx, child in enumerate(rpr):
        if child.tag in order_after:
            insert_idx = idx
            break
    rpr.insert(insert_idx, new_elem)


def get_rpr_fonts(rpr: Optional[etree._Element]) -> tuple[Optional[str], Optional[str]]:
    """返回 (ea_font, latin_font)。"""
    if rpr is None:
        return None, None
    ea = rpr.find(f"{{{A_NS}}}ea")
    latin = rpr.find(f"{{{A_NS}}}latin")
    ea_name = ea.get("typeface") if ea is not None else None
    latin_name = latin.get("typeface") if latin is not None else None
    return ea_name, latin_name


def set_rpr_fonts(rpr: etree._Element, zh_font: str, en_font: str) -> None:
    """仅替换中英文字体，保留颜色、加粗、斜体、字号等其他所有属性。"""
    _set_font_child(rpr, "latin", en_font)
    _set_font_child(rpr, "ea", zh_font)
    _set_font_child(rpr, "cs", en_font)


def extract_theme_fonts(prs) -> tuple[Optional[str], Optional[str]]:
    """尝试从幻灯片母版关联的 theme XML 中提取默认中英文字体。"""
    zh_font: Optional[str] = None
    en_font: Optional[str] = None
    try:
        for rel in prs.slide_master.part.rels.values():
            if "theme" in rel.reltype:
                root = etree.fromstring(rel.target_part.blob)
                minor = root.find(f".//{{{A_NS}}}minorFont")
                major = root.find(f".//{{{A_NS}}}majorFont")
                for section in (minor, major):
                    if section is None:
                        continue
                    if en_font is None:
                        latin = section.find(f"{{{A_NS}}}latin")
                        if latin is not None and latin.get("typeface"):
                            en_font = latin.get("typeface")
                    if zh_font is None:
                        ea = section.find(f"{{{A_NS}}}ea")
                        if ea is not None and ea.get("typeface"):
                            zh_font = ea.get("typeface")
                        else:
                            hans = section.find(f"{{{A_NS}}}font[@script='Hans']")
                            if hans is not None and hans.get("typeface"):
                                zh_font = hans.get("typeface")
                break
    except Exception:
        pass
    return zh_font, en_font


def iter_text_frames_in_shape(shape) -> Iterable:
    """递归遍历单个顶层 shape 内的所有 text_frame（含 Group 与 Table 单元格）。"""
    if getattr(shape, "has_text_frame", False):
        yield shape.text_frame
    if getattr(shape, "has_table", False):
        for row in shape.table.rows:
            for cell in row.cells:
                if cell.text_frame is not None:
                    yield cell.text_frame
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            yield from iter_text_frames_in_shape(sub)


def iter_chart_rprs(shape) -> Iterable[etree._Element]:
    """遍历图表内部 XML 中所有文本 run 属性（a:rPr / a:defRPr）。"""
    if not getattr(shape, "has_chart", False):
        return
    try:
        chart_space = shape.chart._chartSpace
        for r_elem in chart_space.findall(f".//{{{A_NS}}}r"):
            yield _ensure_rpr(r_elem)
        for def_rpr in chart_space.findall(f".//{{{A_NS}}}defRPr"):
            yield def_rpr
    except Exception:
        return


def collect_shape_fonts(
    shape, theme_zh: Optional[str] = None, theme_en: Optional[str] = None
) -> tuple[set[str], set[str]]:
    """收集 shape 内实际用到的 (zh_fonts, en_fonts)。"""
    zh_fonts: set[str] = set()
    en_fonts: set[str] = set()

    for tf in iter_text_frames_in_shape(shape):
        for para in tf.paragraphs:
            para_rpr = para._p.find(f"{{{A_NS}}}pPr/{{{A_NS}}}defRPr")
            p_ea, p_latin = get_rpr_fonts(para_rpr)
            for run in para.runs:
                text = run.text or ""
                if not text.strip():
                    continue
                rpr = run._r.find(f"{{{A_NS}}}rPr")
                ea, latin = get_rpr_fonts(rpr)

                # 解析主题占位符（如 +mn-ea / +mj-lt）
                eff_ea = ea or p_ea or latin or p_latin or theme_zh
                eff_latin = latin or p_latin or theme_en

                if eff_ea and eff_ea.startswith("+"):
                    eff_ea = theme_zh or eff_ea
                if eff_latin and eff_latin.startswith("+"):
                    eff_latin = theme_en or eff_latin

                if has_cjk(text) and eff_ea:
                    zh_fonts.add(eff_ea)
                if has_latin_or_digit(text) and eff_latin:
                    en_fonts.add(eff_latin)
                if not has_cjk(text) and not has_latin_or_digit(text) and eff_latin:
                    en_fonts.add(eff_latin)

    if getattr(shape, "has_chart", False):
        try:
            chart_space = shape.chart._chartSpace
            for r_elem in chart_space.findall(f".//{{{A_NS}}}r"):
                t_elem = r_elem.find(f"{{{A_NS}}}t")
                txt = t_elem.text if t_elem is not None and t_elem.text else ""
                if not txt.strip():
                    continue
                ea, latin = get_rpr_fonts(r_elem.find(f"{{{A_NS}}}rPr"))
                eff_ea = ea or latin or theme_zh
                eff_latin = latin or theme_en
                if has_cjk(txt) and eff_ea:
                    zh_fonts.add(eff_ea)
                if has_latin_or_digit(txt) and eff_latin:
                    en_fonts.add(eff_latin)
        except Exception:
            pass

    return zh_fonts, en_fonts


def apply_shape_fonts(shape, zh_font: str, en_font: str) -> int:
    """将 shape 内所有文本（含表格、组合图形、图表）统一为目标中英文字体，保留原色/加粗/字号。"""
    changed_runs = 0
    for tf in iter_text_frames_in_shape(shape):
        for para in tf.paragraphs:
            ppr = para._p.find(f"{{{A_NS}}}pPr")
            if ppr is not None:
                def_rpr = ppr.find(f"{{{A_NS}}}defRPr")
                if def_rpr is not None:
                    set_rpr_fonts(def_rpr, zh_font, en_font)
            for run in para.runs:
                if not (run.text or "").strip():
                    continue
                rpr = _ensure_rpr(run._r)
                set_rpr_fonts(rpr, zh_font, en_font)
                changed_runs += 1

    if getattr(shape, "has_chart", False):
        for rpr in iter_chart_rprs(shape):
            set_rpr_fonts(rpr, zh_font, en_font)
            changed_runs += 1

    return changed_runs


def get_effective_run_size_pt(run, para) -> Optional[float]:
    """获取 run 的有效字号(pt)，未显式设置时回退到段落默认字号。"""
    if run.font.size is not None:
        return round(run.font.size.pt, 1)
    if para.font.size is not None:
        return round(para.font.size.pt, 1)
    return None


def collect_shape_font_sizes(shape) -> list[float]:
    """收集普通文本框中各非空 run 的字号列表(pt)。"""
    sizes: list[float] = []
    if not getattr(shape, "has_text_frame", False):
        return sizes
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            if not (run.text or "").strip():
                continue
            sz = get_effective_run_size_pt(run, para)
            if sz is not None:
                sizes.append(sz)
    return sizes


def apply_text_frame_font_size(shape, target_size_pt: float) -> int:
    """仅修改普通文本框的字号，保留原色、加粗、斜体与字体族。"""
    if not getattr(shape, "has_text_frame", False):
        return 0
    changed = 0
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            if not (run.text or "").strip():
                continue
            run.font.size = Pt(target_size_pt)
            changed += 1
    return changed
