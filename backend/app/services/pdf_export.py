from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.schemas import MeasurementCertainty, RecipeRecord

CREAM = colors.HexColor("#FAF6F0")
LINEN = colors.HexColor("#F3ECE1")
TERRACOTTA = colors.HexColor("#C05A37")
BROWN_DARK = colors.HexColor("#3A281E")
BROWN_BODY = colors.HexColor("#5B4336")
MUTED = colors.HexColor("#8A7060")
BORDER = colors.HexColor("#E2D3C1")
SAGE = colors.HexColor("#5F7056")
AMBER = colors.HexColor("#B97428")

CERTAINTY_LABELS = {
    MeasurementCertainty.EXACT: "Exact measurement",
    MeasurementCertainty.APPROXIMATE: "Approximate",
    MeasurementCertainty.TRADITIONAL: "Traditional unit",
    MeasurementCertainty.NEEDS_CONFIRMATION: "Needs confirmation",
}


def generate_recipe_pdf(recipe: RecipeRecord) -> bytes:
    """Render a warm editorial recipe PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=recipe.title,
        author="Andaaz Se",
    )

    styles = getSampleStyleSheet()
    kicker_style = ParagraphStyle(
        "Kicker",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=TERRACOTTA,
        spaceAfter=4,
        alignment=TA_CENTER,
    )
    title_style = ParagraphStyle(
        "RecipeTitle",
        parent=styles["Title"],
        fontName="Times-Bold",
        fontSize=24,
        leading=28,
        textColor=BROWN_DARK,
        spaceAfter=6,
        alignment=TA_CENTER,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Times-Italic",
        fontSize=11,
        leading=15,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Times-Bold",
        fontSize=15,
        leading=18,
        textColor=TERRACOTTA,
        spaceBefore=14,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyWarm",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14,
        textColor=BROWN_BODY,
        spaceAfter=4,
    )
    quote_style = ParagraphStyle(
        "Quote",
        parent=styles["Normal"],
        fontName="Times-Italic",
        fontSize=9.5,
        leading=13.5,
        textColor=BROWN_DARK,
        leftIndent=10,
        spaceBefore=3,
        spaceAfter=4,
    )
    cue_style = ParagraphStyle(
        "Cue",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.5,
        textColor=SAGE,
        leftIndent=10,
        spaceAfter=3,
    )
    warn_style = ParagraphStyle(
        "Warn",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=12,
        textColor=AMBER,
        leftIndent=10,
        spaceAfter=3,
    )
    small_style = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=MUTED,
        alignment=TA_LEFT,
    )

    story = []

    story.append(Paragraph("ANDAAZ SE &middot; FAMILY RECIPE ARCHIVE", kicker_style))
    story.append(Paragraph(escape(recipe.title), title_style))
    if recipe.subtitle:
        story.append(Paragraph(escape(recipe.subtitle), subtitle_style))
    story.append(
        Paragraph(
            escape(f"Shared by {recipe.cook_name} ({recipe.family_relation}) &middot; {recipe.region} &middot; {recipe.category}"),
            ParagraphStyle("MetaLine", parent=subtitle_style, fontName="Helvetica", fontSize=8.5, spaceAfter=8),
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=10))

    meta_table = Table(
        [
            [
                Paragraph(f"<b>Prep Time</b><br/>{escape(recipe.prep_time_label)}", body_style),
                Paragraph(f"<b>Cook Time</b><br/>{escape(recipe.cook_time_label)}", body_style),
                Paragraph(f"<b>Servings</b><br/>{escape(recipe.servings_label)}", body_style),
                Paragraph(f"<b>Difficulty</b><br/>{escape(recipe.difficulty)}", body_style),
            ]
        ],
        colWidths=[4.3 * cm] * 4,
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LINEN),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(escape(recipe.introduction), body_style))

    # Ingredients Table
    story.append(Paragraph("Ingredients &amp; Measurements", section_style))
    ing_rows = [[
        Paragraph("<b>Ingredient</b>", body_style),
        Paragraph("<b>Quantity / Note</b>", body_style),
        Paragraph("<b>Certainty</b>", body_style),
    ]]
    for ing in recipe.ingredients:
        label = CERTAINTY_LABELS.get(ing.certainty, "Needs confirmation")
        if ing.confirmed_by_user:
            label += " (Confirmed)"
        name_html = f"<b>{escape(ing.name)}</b>"
        if ing.hindi_name:
            name_html += f"<br/><font size='8' color='#8A7060'>{escape(ing.hindi_name)}</font>"
        qty_html = escape(ing.quantity_display)
        if ing.original_expression:
            qty_html += f"<br/><font size='8' color='#8A7060'>Heard: \"{escape(ing.original_expression)}\"</font>"
        ing_rows.append([
            Paragraph(name_html, body_style),
            Paragraph(qty_html, body_style),
            Paragraph(escape(label), small_style),
        ])
    ing_table = Table(ing_rows, colWidths=[6.2 * cm, 7.2 * cm, 4.0 * cm], repeatRows=1)
    ing_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LINEN),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDER),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(ing_table)
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "Note: Andaaz Se never invents exact gram/ml numbers when they were not stated or visually measurable in the recording.",
            small_style,
        )
    )

    # Steps
    story.append(Paragraph("Step-by-Step Cooking Instructions", section_style))
    for step in recipe.steps:
        story.append(
            Paragraph(
                f"<b>Step {step.step_number}: {escape(step.title)}</b> "
                f"<font size='8.5' color='#8A7060'>[{escape(step.timestamp_label)}]</font>",
                ParagraphStyle("StepHead", parent=body_style, fontSize=10.5, textColor=BROWN_DARK, spaceBefore=6),
            )
        )
        story.append(Paragraph(escape(step.instruction), body_style))
        if step.visual_cue:
            story.append(Paragraph(f"<b>Visual cue:</b> {escape(step.visual_cue)}", cue_style))
        if step.original_quote:
            story.append(Paragraph(f"{escape(step.speaker)} says: \"{escape(step.original_quote)}\"", quote_style))
        if step.uncertainty_warning:
            story.append(Paragraph(f"Alignment note: {escape(step.uncertainty_warning)}", warn_style))

    # Tips & Common Mistakes
    if recipe.tips_and_tricks:
        story.append(Paragraph("Family Tips &amp; Wisdom", section_style))
        for tip in recipe.tips_and_tricks:
            story.append(Paragraph(f"&bull; {escape(tip)}", body_style))

    if recipe.common_mistakes:
        story.append(Paragraph("Common Mistakes Beginners Should Avoid", section_style))
        for mistake in recipe.common_mistakes:
            story.append(Paragraph(f"&bull; {escape(mistake)}", body_style))

    # Transcript
    if recipe.transcript:
        story.append(Paragraph("Original Timestamped Transcript", section_style))
        for seg in recipe.transcript:
            story.append(
                Paragraph(
                    f"<b>{escape(seg.timestamp_label)} &middot; {escape(seg.speaker)}:</b> "
                    f"\"{escape(seg.original_text)}\" "
                    f"<font color='#8A7060'>({escape(seg.english_text)})</font>",
                    ParagraphStyle("Trans", parent=body_style, fontSize=8.5, leading=12),
                )
            )

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "\"Recipes aren't just measured. They're felt, seen, and passed down.\" &mdash; Documented with Andaaz Se",
            ParagraphStyle("Footer", parent=small_style, alignment=TA_CENTER, fontName="Times-Italic"),
        )
    )

    doc.build(story)
    return buffer.getvalue()
