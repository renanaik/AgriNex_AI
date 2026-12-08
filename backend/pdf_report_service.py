"""
Binary PDF Report Generator using ReportLab.

Builds printable, structured multi-section PDF reports in memory (BytesIO)
for both Laboratory/AI Soil Test Reports and Combined Crop Advisories,
including:
- Regional language font support (EN, GU, HI, KN via Unicode TTF registration)
- Embedded Grad-CAM overlays and SHAP feature contribution charts + tables
- Decision-level Hybrid Fusion synthesis
- Historical soil degradation trend summaries & deltas
- Quantitative fertilizer dosage & split schedule with KVK disclaimers
"""

import base64
from datetime import datetime, timezone
import io
import os
from typing import Any, Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from i18n_ai import get_pdf_labels, normalize_lang

PRIMARY_GREEN = colors.HexColor("#15803d")
DARK_SLATE = colors.HexColor("#0f172a")
MUTED_SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#f8fafc")
BORDER_GRAY = colors.HexColor("#cbd5e1")
WARN_BORDER = colors.HexColor("#eab308")

_REGISTERED_FONT_PAIRS: Dict[str, Tuple[str, str]] = {}


def _resolve_pdf_fonts(lang: str = "en") -> Tuple[str, str]:
    """
    Resolve ReportLab fonts capable of rendering Unicode Indic scripts (GU/HI/KN)
    when non-English languages are requested, falling back cleanly to Helvetica.
    """
    code = normalize_lang(lang)
    if code == "en":
        return "Helvetica", "Helvetica-Bold"
    if code in _REGISTERED_FONT_PAIRS:
        return _REGISTERED_FONT_PAIRS[code]

    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    script_specific = {
        "hi": ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"],
        "gu": ["/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf"],
        "kn": ["/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf"],
    }
    ordered = script_specific.get(code, []) + candidates

    for fpath in ordered:
        if os.path.isfile(fpath):
            reg_name = f"AgriUnicode_{code}"
            try:
                if reg_name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(reg_name, fpath))
                _REGISTERED_FONT_PAIRS[code] = (reg_name, reg_name)
                return reg_name, reg_name
            except Exception:
                continue

    return "Helvetica", "Helvetica-Bold"


def _styles(lang: str = "en") -> Dict[str, Any]:
    base = getSampleStyleSheet()
    reg_font, bold_font = _resolve_pdf_fonts(lang)
    return {
        "_font": reg_font,
        "_bold_font": bold_font,
        "title": ParagraphStyle(
            f"AgriTitle_{lang}",
            parent=base["Heading1"],
            fontName=bold_font,
            fontSize=16,
            leading=21,
            textColor=colors.white,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            f"AgriSubtitle_{lang}",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#dcfce7"),
        ),
        "h2": ParagraphStyle(
            f"AgriH2_{lang}",
            parent=base["Heading2"],
            fontName=bold_font,
            fontSize=11.5,
            leading=16,
            textColor=PRIMARY_GREEN,
            spaceBefore=10,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            f"AgriBody_{lang}",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=9.2,
            leading=13.5,
            textColor=DARK_SLATE,
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            f"AgriSmall_{lang}",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=8.2,
            leading=12,
            textColor=MUTED_SLATE,
        ),
        "bold": ParagraphStyle(
            f"AgriBold_{lang}",
            parent=base["Normal"],
            fontName=bold_font,
            fontSize=9.2,
            leading=13.5,
            textColor=DARK_SLATE,
        ),
    }


def _esc(val: Any) -> str:
    if val is None:
        return "N/A"
    return (
        str(val)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _cell(val: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_esc(val), style)


def _decode_base64_rl_image(
    b64_str: Optional[str],
    max_width_mm: float = 75,
    max_height_mm: float = 56,
) -> Optional[RLImage]:
    if not b64_str:
        return None
    try:
        raw = b64_str.split(",", 1)[1] if "," in b64_str else b64_str
        img_bytes = base64.b64decode(raw)
        buf = io.BytesIO(img_bytes)
        rl_img = RLImage(buf)
        iw, ih = float(rl_img.imageWidth or 1), float(rl_img.imageHeight or 1)
        scale = min((max_width_mm * mm) / iw, (max_height_mm * mm) / ih)
        rl_img.drawWidth = iw * scale
        rl_img.drawHeight = ih * scale
        return rl_img
    except Exception:
        return None


def _styled_table(
    data: List[List[Any]],
    col_widths: List[float],
    styles: Dict[str, Any],
    header: bool = True,
) -> Table:
    reg_font = styles.get("_font", "Helvetica")
    bold_font = styles.get("_bold_font", "Helvetica-Bold")
    tbl = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), reg_font),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header and len(data) > 0:
        cmds.extend([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_GREEN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), bold_font),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ])
    else:
        cmds.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [LIGHT_BG, colors.white]))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def _header_banner(title_text: str, subtitle_text: str, styles: Dict[str, Any]) -> Table:
    banner = Table(
        [[Paragraph(_esc(title_text), styles["title"])], [Paragraph(_esc(subtitle_text), styles["subtitle"])]],
        colWidths=[176 * mm],
    )
    banner.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_GREEN),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (0, 0), 10),
            ("BOTTOMPADDING", (0, 1), (0, 1), 10),
        ])
    )
    return banner


def _append_xai_section(
    story: List[Any],
    styles: Dict[str, Any],
    labels: Dict[str, str],
    gradcam_data: Optional[Dict[str, Any]],
    shap_data: Optional[Dict[str, Any]],
):
    if not gradcam_data and not shap_data:
        return
    story.append(Paragraph(_esc(labels["xai_title"]), styles["h2"]))

    visual_cells: List[Any] = []
    if gradcam_data:
        g_img = _decode_base64_rl_image(gradcam_data.get("overlay_image_base64"))
        g_caption = Paragraph(
            f"<b>{_esc(labels['gradcam_box'])}</b><br/>"
            f"Layer: {_esc(gradcam_data.get('target_layer'))}<br/>"
            f"Hotspot: {_esc(gradcam_data.get('hotspot_region'))} "
            f"({_esc(gradcam_data.get('high_activation_area_pct'))}% active)<br/>"
            f"{_esc(gradcam_data.get('explanation'))}",
            styles["small"],
        )
        visual_cells.append([g_img or Paragraph("Grad-CAM image unavailable", styles["small"]), Spacer(1, 3), g_caption])

    if shap_data:
        chart_b64 = shap_data.get("chart_image_base64") or shap_data.get("waterfall_image_base64")
        shap_summary = shap_data.get("explanation_summary") or shap_data.get("summary") or ""
        s_img = _decode_base64_rl_image(chart_b64)
        s_caption = Paragraph(
            f"<b>{_esc(labels['shap_box'])}</b><br/>"
            f"{_esc(labels['pred_category'])}: {_esc(shap_data.get('predicted_category'))}<br/>"
            f"{_esc(shap_summary)}",
            styles["small"],
        )
        visual_cells.append([s_img or Paragraph("SHAP chart unavailable", styles["small"]), Spacer(1, 3), s_caption])

    if visual_cells:
        if len(visual_cells) == 2:
            grid = Table([[visual_cells[0], visual_cells[1]]], colWidths=[88 * mm, 88 * mm])
        else:
            grid = Table([[visual_cells[0]]], colWidths=[176 * mm])
        grid.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(grid)
        story.append(Spacer(1, 6))

    contribs = (shap_data or {}).get("feature_contributions") or (shap_data or {}).get("contributions")
    if contribs:
        rows = [[
            _esc(labels["shap_feature"]),
            _esc(labels["shap_obs"]),
            _esc(labels["shap_impact"]),
            _esc(labels["shap_dir"]),
        ]]
        for c in contribs:
            val_str = (
                f"{c.get('value')} {c.get('unit', '')}".strip()
                if c.get("value") is not None
                else f"Imputed ({c.get('effective_value')})"
            )
            rows.append([
                _cell(c.get("label"), styles["small"]),
                _cell(val_str, styles["small"]),
                f"{float(c.get('shap_pct_points', 0.0)):+.2f}",
                _cell(c.get("direction"), styles["small"]),
            ])
        story.append(_styled_table(rows, [48 * mm, 44 * mm, 44 * mm, 40 * mm], styles, header=True))
        story.append(Spacer(1, 6))


def _append_degradation_section(
    story: List[Any],
    styles: Dict[str, Any],
    labels: Dict[str, str],
    degradation_analysis: Optional[Dict[str, Any]],
):
    if not degradation_analysis:
        return
    story.append(Paragraph(_esc(labels["history_title"]), styles["h2"]))

    if not degradation_analysis.get("has_sufficient_data"):
        msg = degradation_analysis.get("insufficient_message") or degradation_analysis.get("summary") or ""
        story.append(Paragraph(_esc(msg), styles["body"]))
        return

    span_days = (degradation_analysis.get("period") or {}).get("span_days", 0)
    story.append(
        Paragraph(
            f"<b>{_esc(degradation_analysis.get('status_label'))}</b> "
            f"({degradation_analysis.get('test_count')} tests / {span_days} days): "
            f"{_esc(degradation_analysis.get('summary'))}",
            styles["body"],
        )
    )

    params = degradation_analysis.get("parameters") or {}
    if params:
        rows = [[
            _esc(labels["parameter"]),
            "Baseline",
            "Latest",
            "Delta",
            "Trend",
        ]]
        for p in params.values():
            if p.get("earliest_value") is None and p.get("latest_value") is None:
                continue
            unit = p.get("unit") or ""
            delta_val = p.get("delta")
            delta_str = f"{delta_val:+.2f}" if isinstance(delta_val, (int, float)) else "-"
            pct = p.get("pct_change")
            if isinstance(pct, (int, float)):
                delta_str += f" ({pct:+.1f}%)"
            rows.append([
                _cell(p.get("label"), styles["small"]),
                _cell(f"{p.get('earliest_value')} {unit}".strip(), styles["small"]),
                _cell(f"{p.get('latest_value')} {unit}".strip(), styles["small"]),
                _cell(delta_str, styles["small"]),
                _cell(p.get("trend"), styles["small"]),
            ])
        if len(rows) > 1:
            story.append(_styled_table(rows, [42 * mm, 32 * mm, 32 * mm, 42 * mm, 28 * mm], styles, header=True))
            story.append(Spacer(1, 5))

    for al in degradation_analysis.get("alerts") or []:
        story.append(
            Paragraph(
                f"&bull; <b>{_esc(al.get('title'))}</b> [{_esc(al.get('severity'))}]: {_esc(al.get('explanation'))}",
                styles["small"],
            )
        )


def _append_fertilizer_section(
    story: List[Any],
    styles: Dict[str, Any],
    labels: Dict[str, str],
    fert: Optional[Dict[str, Any]],
):
    if not fert:
        return
    story.append(Paragraph(_esc(labels["fert_title"]), styles["h2"]))
    if not fert.get("ready"):
        story.append(Paragraph(_esc(fert.get("message") or "Fertilizer schedule unavailable without NPK inputs."), styles["body"]))
        return

    pa = fert.get("products_per_acre") or {}
    ph = fert.get("products_per_hectare") or {}
    story.append(
        Paragraph(
            f"Crop: <b>{_esc(fert.get('crop_reference'))}</b> &nbsp;|&nbsp; "
            f"Per Acre: Urea <b>{pa.get('urea_kg_acre')} kg</b>, DAP <b>{pa.get('dap_kg_acre')} kg</b>, "
            f"MOP <b>{pa.get('mop_kg_acre')} kg</b>, Compost/FYM <b>{pa.get('fym_tonnes_acre')} t</b> "
            f"(Per Ha: Urea {ph.get('urea_kg_ha')} kg, DAP {ph.get('dap_kg_ha')} kg, MOP {ph.get('mop_kg_ha')} kg).",
            styles["body"],
        )
    )
    tot = fert.get("total_for_farm")
    if tot:
        story.append(
            Paragraph(
                f"Whole Field ({tot.get('area_acres')} acres / {tot.get('area_hectares')} ha): "
                f"Urea {tot.get('urea_kg')} kg ({tot.get('urea_50kg_bags')} bags), "
                f"DAP {tot.get('dap_kg')} kg ({tot.get('dap_50kg_bags')} bags), "
                f"MOP {tot.get('mop_kg')} kg ({tot.get('mop_50kg_bags')} bags), FYM {tot.get('fym_tonnes')} t.",
                styles["bold"],
            )
        )

    sched = fert.get("application_schedule") or []
    if sched:
        rows = [[
            _esc(labels["fert_stage"]),
            _esc(labels["fert_timing"]),
            _esc(labels["fert_dose"]),
            _esc(labels["fert_guidance"]),
        ]]
        for s in sched:
            p = s.get("per_acre") or {}
            dose = f"Urea {p.get('urea_kg', 0)}kg, DAP {p.get('dap_kg', 0)}kg, MOP {p.get('mop_kg', 0)}kg"
            if p.get("fym_tonnes"):
                dose += f", FYM {p.get('fym_tonnes')}t"
            rows.append([
                _cell(s.get("stage"), styles["small"]),
                _cell(s.get("timing"), styles["small"]),
                _cell(dose, styles["small"]),
                _cell(s.get("guidance"), styles["small"]),
            ])
        story.append(_styled_table(rows, [36 * mm, 44 * mm, 46 * mm, 50 * mm], styles, header=True))
        story.append(Spacer(1, 5))

    if fert.get("disclaimer"):
        story.append(Paragraph(f"<i>{_esc(fert.get('disclaimer'))}</i>", styles["small"]))


def build_soil_test_pdf(
    user_name: str,
    farm: Optional[Dict[str, Any]],
    soil_test: Dict[str, Any],
    deficiency: Optional[Dict[str, Any]] = None,
    image_analysis: Optional[Dict[str, Any]] = None,
    fusion: Optional[Dict[str, Any]] = None,
    gradcam: Optional[Dict[str, Any]] = None,
    shap: Optional[Dict[str, Any]] = None,
    fertilizer_schedule: Optional[Dict[str, Any]] = None,
    degradation_analysis: Optional[Dict[str, Any]] = None,
    lang: str = "en",
) -> bytes:
    """Render a standalone Soil Test + Hybrid Fusion + XAI + Historical Trend binary PDF."""
    code = normalize_lang(lang)
    labels = get_pdf_labels(code)
    styles = _styles(code)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"AgriNex Soil Report #{soil_test.get('id', '')}",
    )
    story: List[Any] = []

    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        _header_banner(
            f"{labels['soil_title']} #{soil_test.get('id', '')}",
            f"{gen_ts}  |  {labels['soil_subtitle']}",
            styles,
        )
    )
    story.append(Spacer(1, 8))

    farm = farm or {}
    status_display = labels.get(str(soil_test.get("status") or ""), str(soil_test.get("status") or "N/A"))
    meta_rows = [
        [_cell(labels["farmer"], styles["small"]), _cell(user_name, styles["small"]), _cell(labels["farm_field"], styles["small"]), _cell(f"{farm.get('farm_name') or 'Unassigned'} ({farm.get('field_name') or '-'})", styles["small"])],
        [_cell(labels["location"], styles["small"]), _cell(farm.get("location") or "-", styles["small"]), _cell(labels["area"], styles["small"]), _cell(f"{farm.get('area')} acres" if farm.get("area") else "-", styles["small"])],
        [_cell(labels["status"], styles["small"]), _cell(status_display, styles["small"]), _cell(labels["tested_at"], styles["small"]), _cell(str(soil_test.get("tested_at") or "")[:19], styles["small"])],
    ]
    story.append(_styled_table(meta_rows, [30 * mm, 58 * mm, 30 * mm, 58 * mm], styles, header=False))

    # Soil Test Table
    story.append(Paragraph(_esc(labels["lab_readings"]), styles["h2"]))
    param_rows = [
        [_esc(labels["parameter"]), _esc(labels["measured"]), _esc(labels["benchmark"])],
        ["Nitrogen (N)", f"{_esc(soil_test.get('nitrogen'))} mg/kg", "60 - 150 mg/kg"],
        ["Phosphorus (P)", f"{_esc(soil_test.get('phosphorus'))} mg/kg", "20 - 50 mg/kg"],
        ["Potassium (K)", f"{_esc(soil_test.get('potassium'))} mg/kg", "100 - 200 mg/kg"],
        ["Soil pH", f"{_esc(soil_test.get('ph'))}", "6.0 - 7.5"],
        ["Organic Matter", f"{soil_test.get('organic_matter')}%" if soil_test.get("organic_matter") is not None else "N/A", "1.0% - 3.0%+"],
        ["Moisture", f"{soil_test.get('moisture')}%" if soil_test.get("moisture") is not None else "N/A", "15% - 45%"],
    ]
    story.append(_styled_table(param_rows, [55 * mm, 55 * mm, 66 * mm], styles, header=True))

    # Deficiency Section
    if deficiency:
        story.append(Paragraph(_esc(labels["deficiency_title"]), styles["h2"]))
        story.append(
            Paragraph(
                f"{_esc(labels['pred_category'])}: <b>{_esc(deficiency.get('predicted_category'))}</b> "
                f"({_esc(labels['confidence'])}: {_esc(deficiency.get('confidence'))}%)",
                styles["body"],
            )
        )
        for act in deficiency.get("recommended_actions") or []:
            story.append(Paragraph(f"&bull; {_esc(act)}", styles["small"]))

    # Image Classification & Hybrid Fusion (exact fusion_service keys)
    if image_analysis or fusion:
        story.append(Paragraph(_esc(labels["img_fusion_title"]), styles["h2"]))
        if image_analysis:
            story.append(
                Paragraph(
                    f"{_esc(labels['img_class_label'])}: <b>{_esc(image_analysis.get('predicted_soil_name') or image_analysis.get('predicted_soil_type'))}</b> "
                    f"({_esc(image_analysis.get('confidence'))}%)",
                    styles["body"],
                )
            )
        if fusion:
            fa = fusion.get("fused_assessment") or {}
            mc = fa.get("modality_contributions") or {}
            tier = fa.get("overall_health_tier") or "-"
            tier_disp = labels.get(tier, tier)
            story.append(
                Paragraph(
                    f"{_esc(labels['fusion_tier_label'])}: <b>{_esc(tier_disp)}</b> "
                    f"[Mode: {_esc(fusion.get('mode'))}, Image weight: {_esc(mc.get('image_weight'))}, "
                    f"Structured weight: {_esc(mc.get('structured_weight'))}]<br/>"
                    f"{_esc(fa.get('summary'))}",
                    styles["body"],
                )
            )
            for finding in fa.get("cross_modal_findings") or []:
                story.append(Paragraph(f"&bull; {_esc(finding)}", styles["small"]))

    _append_xai_section(story, styles, labels, gradcam, shap)
    _append_degradation_section(story, styles, labels, degradation_analysis)
    _append_fertilizer_section(story, styles, labels, fertilizer_schedule)

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.6, color=WARN_BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(_esc(labels["disclaimer"]), styles["small"]))

    doc.build(story)
    return buf.getvalue()


def build_advisory_pdf(
    user_name: str,
    advisory: Dict[str, Any],
    farm: Optional[Dict[str, Any]] = None,
    gradcam: Optional[Dict[str, Any]] = None,
    shap: Optional[Dict[str, Any]] = None,
    degradation_analysis: Optional[Dict[str, Any]] = None,
    lang: str = "en",
) -> bytes:
    """Render a Combined AI Crop & Soil Advisory Report as binary PDF."""
    code = normalize_lang(lang)
    labels = get_pdf_labels(code)
    styles = _styles(code)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"AgriNex Advisory Report #{advisory.get('id', '')}",
    )
    story: List[Any] = []

    report_data = advisory.get("report_data") or {}
    overview = report_data.get("soil_overview") or {}
    combined = report_data.get("combined_assessment") or {}
    farm = farm or {}

    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        _header_banner(
            f"{labels['adv_title']} #{advisory.get('id', '')}",
            f"{gen_ts}  |  v{advisory.get('advisory_version', '1.0')}",
            styles,
        )
    )
    story.append(Spacer(1, 8))

    status_raw = str(advisory.get("overall_status") or "")
    status_disp = labels.get(status_raw, status_raw or "N/A")
    meta_rows = [
        [_cell(labels["farmer"], styles["small"]), _cell(user_name, styles["small"]), _cell(labels["farm_field"], styles["small"]), _cell(overview.get("farm_name") or farm.get("farm_name") or "-", styles["small"])],
        [_cell(labels["location"], styles["small"]), _cell(overview.get("location") or farm.get("location") or "-", styles["small"]), _cell(labels["area"], styles["small"]), _cell(f"{overview.get('area_acres')} acres" if overview.get("area_acres") else "-", styles["small"])],
        [_cell(labels["season"], styles["small"]), _cell(advisory.get("season") or overview.get("season"), styles["small"]), _cell(labels["irrigation"], styles["small"]), _cell(advisory.get("irrigation_available") or overview.get("irrigation_available"), styles["small"])],
        [_cell(labels["status"], styles["small"]), _cell(status_disp, styles["small"]), _cell(labels["soil_type_ai"], styles["small"]), _cell(f"{overview.get('ai_predicted_soil_type') or 'N/A'} ({overview.get('ai_confidence') or '-'}%)", styles["small"])],
    ]
    story.append(_styled_table(meta_rows, [30 * mm, 58 * mm, 30 * mm, 58 * mm], styles, header=False))

    if combined.get("summary"):
        story.append(Paragraph(_esc(labels["soil_title"]), styles["h2"]))
        story.append(Paragraph(_esc(combined.get("summary")), styles["body"]))

    raw_crops = report_data.get("recommended_crops") or {}
    crops = raw_crops.get("crops", []) if isinstance(raw_crops, dict) else list(raw_crops)
    if crops:
        story.append(Paragraph(_esc(labels["crop_title"]), styles["h2"]))
        crop_rows = [[
            _esc(labels["crop"]),
            _esc(labels["suitability"]),
            _esc(labels["water_need"]),
            _esc(labels["key_reason"]),
        ]]
        for c in crops[:6]:
            suit = c.get("suitability") or (f"{c.get('suitability_score')}%" if c.get("suitability_score") is not None else "-")
            why_raw = c.get("why_suitable")
            why = "; ".join(why_raw[:2]) if isinstance(why_raw, list) else str(why_raw or "-")
            crop_rows.append([
                _cell(c.get("crop_name"), styles["small"]),
                _cell(suit, styles["small"]),
                _cell(c.get("water_requirement") or "-", styles["small"]),
                _cell(why, styles["small"]),
            ])
        story.append(_styled_table(crop_rows, [40 * mm, 24 * mm, 26 * mm, 86 * mm], styles, header=True))

    _append_fertilizer_section(story, styles, labels, report_data.get("fertilizer_schedule"))
    _append_degradation_section(story, styles, labels, degradation_analysis)
    _append_xai_section(story, styles, labels, gradcam, shap)

    plan = report_data.get("soil_improvement_plan") or []
    if plan:
        story.append(Paragraph(_esc(labels["plan_title"]), styles["h2"]))
        for p in plan[:6]:
            issue_txt = p.get("problem") or p.get("issue") or "Soil Care"
            action_txt = p.get("what_to_do") or p.get("action") or "-"
            when_txt = p.get("when_to_do") or "-"
            story.append(
                Paragraph(
                    f"<b>{_esc(issue_txt)}:</b> {_esc(action_txt)} "
                    f"<i>({_esc(when_txt)})</i>",
                    styles["small"],
                )
            )

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.6, color=WARN_BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(_esc(labels["disclaimer"]), styles["small"]))

    doc.build(story)
    return buf.getvalue()
