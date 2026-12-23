"""Service exports : XLSX, CSV, PDF, DOCX."""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_xlsx(titre: str, entetes: list[str], lignes: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = titre[:31] or "Export"
    ws.append(entetes)
    for ligne in lignes:
        ws.append(list(ligne))
    for i, _ in enumerate(entetes, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(
            12, min(50, len(str(entetes[i - 1])) + 4)
        )
    tampon = io.BytesIO()
    wb.save(tampon)
    return tampon.getvalue()


def export_csv(entetes: list[str], lignes: list[list[Any]]) -> bytes:
    tampon = io.StringIO()
    writer = csv.writer(tampon, delimiter=";")
    writer.writerow(entetes)
    writer.writerows(lignes)
    return tampon.getvalue().encode("utf-8-sig")


def export_pdf(titre: str, entetes: list[str], lignes: list[list[Any]], sous_titre: str = "") -> bytes:
    tampon = io.BytesIO()
    doc = SimpleDocTemplate(tampon, pagesize=A4, title=titre)
    styles = getSampleStyleSheet()
    elements = [Paragraph(titre, styles["Title"])]
    if sous_titre:
        elements.append(Paragraph(sous_titre, styles["Normal"]))
        elements.append(Spacer(1, 8))
    donnees = [[str(e) for e in entetes]] + [[str(c) for c in l] for l in lignes]
    table = Table(donnees, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
    ]))
    elements.append(table)
    doc.build(elements)
    return tampon.getvalue()


def export_pdf_rapport(
    titre: str,
    sous_titre: str,
    sections: list[dict],
    critere_si: str = "",
) -> bytes:
    """PDF multi-sections pour les rapports de pilotage.

    Chaque section est un dict :
        {"titre": str,
         "kpis": [(libellé, valeur), ...],            # optionnel : bandeau de compteurs
         "tableau": (entetes, lignes, largeurs),      # optionnel : un tableau
         "texte": str}                                # optionnel : paragraphe
    Les cellules sont des Paragraph (retour à la ligne automatique) et les
    en-têtes de tableaux sont répétés en haut de page.
    """
    from reportlab.lib.styles import ParagraphStyle

    tampon = io.BytesIO()
    doc = SimpleDocTemplate(
        tampon, pagesize=A4, title=titre,
        leftMargin=28, rightMargin=28, topMargin=48, bottomMargin=40,
    )
    styles = getSampleStyleSheet()
    style_section = styles["Heading2"].clone("section", fontSize=12, spaceBefore=16, spaceAfter=6)
    style_cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=9.5)
    style_cell_head = ParagraphStyle(
        "cellH", fontName="Helvetica-Bold", fontSize=7.5, leading=9.5, textColor=colors.white
    )

    def _pied(canvas, doc_):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.setFont("Helvetica", 7)
        canvas.line(28, A4[1] - 30, A4[0] - 28, A4[1] - 30)
        canvas.drawString(28, A4[1] - 26, titre)
        canvas.drawRightString(A4[0] - 28, A4[1] - 26, date.today().strftime("%d/%m/%Y"))
        canvas.line(28, 30, A4[0] - 28, 30)
        canvas.drawString(28, 20, "PilotageSI — document généré automatiquement")
        canvas.drawRightString(A4[0] - 28, 20, f"Page {doc_.page}")
        canvas.restoreState()

    elements = [Paragraph(titre, styles["Title"])]
    if critere_si:
        elements.append(Paragraph(f"Périmètre : {critere_si}", styles["Normal"]))
    elements += [Paragraph(sous_titre, styles["Normal"]), Spacer(1, 8)]

    def _paragraphe(valeur: str) -> Paragraph:
        return Paragraph((valeur or "—").replace("\n", "<br/>"), style_cell)

    for section in sections:
        elements.append(Paragraph(section.get("titre", ""), style_section))
        kpis = section.get("kpis") or []
        if kpis:
            n = len(kpis)
            cellules = [
                Paragraph(
                    f'<font size="11"><b>{valeur}</b></font><br/><font size="6.5">{libelle}</font>',
                    ParagraphStyle(f"kpi{i}", alignment=1),
                )
                for i, (libelle, valeur) in enumerate(kpis)
            ]
            bandeau = Table([cellules], colWidths=[539 / n] * n)
            bandeau.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f2f5f8")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            elements += [bandeau, Spacer(1, 6)]
        tableau = section.get("tableau")
        if tableau:
            entetes, lignes, largeurs = tableau
            donnees = [[Paragraph(e, style_cell_head) for e in entetes]]
            for ligne in lignes:
                donnees.append([_paragraphe(str(c)) for c in ligne])
            table = Table(donnees, repeatRows=1, colWidths=largeurs)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
            ]))
            elements.append(table)
        if section.get("texte"):
            elements += [Spacer(1, 4), Paragraph(section["texte"], styles["Normal"])]

    doc.build(elements, onFirstPage=_pied, onLaterPages=_pied)
    return tampon.getvalue()


def export_pdf_pca(
    sous_titre: str,
    applications: list[list[str]],
    contacts: list[list[str]],
    critere_si: str = "",
) -> bytes:
    """PDF « Plan de Continuité / Restauration d'Activité (PCA/PCRA) ».

    applications : lignes triées par criticité décroissante
        (Application, Éditeur, Disponibilité, Hébergement, Support, Contact).
    contacts : lignes du tableau des contacts éditeurs
        (Fournisseur, Objet, Téléphone, Mail, Plage d'intervention).

    Les cellules sont des Paragraph (retour à la ligne automatique, même pour
    les adresses e-mail longues), avec synthèse par niveau de criticité,
    couleurs, en-tête/pied de page et pagination.
    """
    from reportlab.lib.styles import ParagraphStyle

    tampon = io.BytesIO()
    doc = SimpleDocTemplate(
        tampon, pagesize=A4, title="PCA / PCRA — Plan de Continuité d'Activité",
        leftMargin=28, rightMargin=28, topMargin=48, bottomMargin=40,
    )
    styles = getSampleStyleSheet()
    style_section = styles["Heading2"].clone("section", fontSize=12, spaceBefore=16, spaceAfter=6)

    style_cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=9.5)
    style_cell_centré = ParagraphStyle("cellC", parent=style_cell, alignment=1)
    style_cell_head = ParagraphStyle(
        "cellH", fontName="Helvetica-Bold", fontSize=7.5, leading=9.5, textColor=colors.white
    )
    styles_criticité = {
        "4": ParagraphStyle("crit4", parent=style_cell_centré, fontName="Helvetica-Bold", textColor=colors.HexColor("#b91c1c")),
        "3": ParagraphStyle("crit3", parent=style_cell_centré, fontName="Helvetica-Bold", textColor=colors.HexColor("#c2410c")),
        "2": ParagraphStyle("crit2", parent=style_cell_centré, textColor=colors.HexColor("#854d0e")),
        "1": ParagraphStyle("crit1", parent=style_cell_centré, textColor=colors.HexColor("#475569")),
    }

    def _pied(canvas, doc_):
        """En-tête et pied de page : titre, date, pagination."""
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.setFont("Helvetica", 7)
        # En-tête (repère de section sur les pages suivantes)
        canvas.line(28, A4[1] - 30, A4[0] - 28, A4[1] - 30)
        canvas.drawString(28, A4[1] - 26, "PCA / PCRA — Plan de Continuité / Restauration d'Activité")
        canvas.drawRightString(A4[0] - 28, A4[1] - 26, date.today().strftime("%d/%m/%Y"))
        # Pied de page
        canvas.line(28, 30, A4[0] - 28, 30)
        canvas.drawString(28, 20, "PilotageSI — document généré automatiquement")
        canvas.drawRightString(A4[0] - 28, 20, f"Page {doc_.page}")
        canvas.restoreState()

    elements = [
        Paragraph("Plan de Continuité / Restauration d'Activité (PCA / PCRA)", styles["Title"]),
        Paragraph("Annexe numérique — cartographie applicative et contacts des éditeurs", styles["Normal"]),
    ]
    if critere_si:
        elements.append(Paragraph(f"Périmètre : {critere_si}", styles["Normal"]))
    elements += [Paragraph(sous_titre, styles["Normal"]), Spacer(1, 10)]

    def _cellule(valeur: str, style: ParagraphStyle) -> Paragraph:
        return Paragraph((valeur or "—").replace("\n", "<br/>"), style)

    def _tableau(
        entetes: list[str], lignes: list[list[str]], largeurs: list[float],
        coloration_criticité: bool = False, centrées: set[int] | None = None,
    ) -> Table:
        centrées = centrées or set()
        donnees: list[list[Any]] = [
            [_cellule(e, style_cell_head) for e in entetes]
        ]
        for ligne in lignes:
            rangee = []
            for i, valeur in enumerate(ligne):
                style = style_cell_centré if i in centrées else style_cell
                if coloration_criticité and i == 2:
                    style = styles_criticité.get((valeur or "_")[:1], style_cell_centré)
                rangee.append(_cellule(valeur, style))
            donnees.append(rangee)
        table = Table(donnees, repeatRows=1, colWidths=largeurs)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
        ]))
        return table

    # Synthèse — nombre d'applications par niveau de criticité (KPI colorés)
    if applications:
        préfixes = [
            ("4", "Critique ≤ 1 h", "#fee2e2", "#b91c1c"),
            ("3", "Important ≤ 4 h", "#ffedd5", "#c2410c"),
            ("2", "Significatif ≤ 24 h", "#fef9c3", "#854d0e"),
            ("1", "Faible ≤ 28 j", "#e2e8f0", "#475569"),
        ]
        compteurs, libellés = [], []
        for préfixe, libellé, fond, texte in préfixes:
            total = sum(1 for a in applications if (a[2] or "_")[:1] == préfixe)
            style_kpi = ParagraphStyle(
                f"kpi{préfixe}", fontName="Helvetica-Bold", fontSize=13, alignment=1, textColor=colors.HexColor(texte)
            )
            style_kpi_lib = ParagraphStyle(
                f"kpil{préfixe}", fontName="Helvetica", fontSize=7, alignment=1, textColor=colors.HexColor(texte)
            )
            compteurs.append(Paragraph(str(total), style_kpi))
            libellés.append(Paragraph(libellé, style_kpi_lib))
        kpi = Table([compteurs, libellés], colWidths=[539 / 4] * 4)
        kpi.setStyle(TableStyle([
            ("BACKGROUND", (i, 0), (i, -1), colors.HexColor(fond))
            for i, (_, _, fond, _) in enumerate(préfixes)
        ] + [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(kpi)
        elements.append(Spacer(1, 4))

    # Tableau 1 — applications par criticité décroissante (PCA)
    elements.append(Paragraph("Applications et besoins en disponibilité", style_section))
    if applications:
        elements.append(_tableau(
            ["Application", "Éditeur", "Disponibilité", "Hébergement", "Support", "Contact"],
            applications,
            [92, 100, 92, 60, 70, 125],
            coloration_criticité=True,
            centrées={2, 3},
        ))
    else:
        elements.append(Paragraph("Aucune application dans le périmètre.", styles["Normal"]))

    # Tableau 2 — contacts des éditeurs / supports (PCRA)
    elements.append(Paragraph("Contacts des éditeurs — support et maintenance", style_section))
    if contacts:
        elements.append(_tableau(
            ["Fournisseur", "Objet", "Téléphone", "Mail", "Plage d'intervention"],
            contacts,
            [95, 95, 78, 140, 131],
        ))
    else:
        elements.append(Paragraph("Aucun contact d'éditeur dans le périmètre.", styles["Normal"]))

    # Légende — critères de disponibilité (cf. Annexe 4, note explicative)
    elements.append(Paragraph("Critères de disponibilité", style_section))
    legende = _tableau(
        ["Niveau", "Besoin", "Durée de remise en service maximale"],
        [
            ["1 — Faible", "L'application peut être indisponible sans limite.", "≤ 28 jours"],
            ["2 — Significatif", "Absence de besoin critique de disponibilité.", "≤ 24 h"],
            ["3 — Important", "Indisponibilité possible pendant une courte durée.", "≤ 4 h"],
            ["4 — Critique", "L'application ne doit pas être indisponible.", "≤ 1 h"],
        ],
        [95, 250, 194],
        coloration_criticité=True,
    )
    elements.append(legende)
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        "Document généré automatiquement par PilotageSI à partir de la cartographie du SI "
        "(import « Plan blanc numérique — Annexe 4 »).", styles["Italic"]
    ))
    doc.build(elements, onFirstPage=_pied, onLaterPages=_pied)
    return tampon.getvalue()


def export_docx(titre: str, entetes: list[str], lignes: list[list[Any]], sous_titre: str = "") -> bytes:
    doc = DocxDocument()
    doc.add_heading(titre, level=1)
    if sous_titre:
        doc.add_paragraph(sous_titre)
    table = doc.add_table(rows=1, cols=len(entetes))
    table.style = "Light Grid Accent 1"
    for i, entete in enumerate(entetes):
        table.rows[0].cells[i].text = str(entete)
    for ligne in lignes:
        cells = table.add_row().cells
        for i, valeur in enumerate(ligne):
            cells[i].text = "" if valeur is None else str(valeur)
    tampon = io.BytesIO()
    doc.save(tampon)
    return tampon.getvalue()


def construire_export(
    format_export: str, titre: str, entetes: list[str], lignes: list[list[Any]], sous_titre: str = ""
) -> tuple[bytes, str]:
    if format_export == "xlsx":
        return export_xlsx(titre, entetes, lignes), "xlsx"
    if format_export == "csv":
        return export_csv(entetes, lignes), "csv"
    if format_export == "pdf":
        return export_pdf(titre, entetes, lignes, sous_titre), "pdf"
    if format_export == "docx":
        return export_docx(titre, entetes, lignes, sous_titre), "docx"
    raise ValueError(f"Format d'export inconnu : {format_export}")


def ecrire_export(contenu: bytes, dossier: Path, nom_fichier: str) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / nom_fichier
    chemin.write_bytes(contenu)
    return chemin
