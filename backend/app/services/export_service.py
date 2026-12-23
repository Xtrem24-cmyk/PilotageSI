"""Service exports : XLSX, CSV, PDF, DOCX."""

from __future__ import annotations

import csv
import io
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


def export_pdf_pca(
    sous_titre: str,
    applications: list[list[str]],
    contacts: list[list[str]],
    critere_si: str = "",
) -> bytes:
    """PDF « Plan de Continuité / Restauration d'Activité (PCA/PCRA) ».

    applications : lignes triées par criticité décroissante
        (Application, Éditeur, Disponibilité, Hébergement, Support).
    contacts : lignes du tableau des contacts éditeurs
        (Fournisseur, Objet, Téléphone, Mail, Plage d'intervention).
    """
    tampon = io.BytesIO()
    doc = SimpleDocTemplate(tampon, pagesize=A4, title="PCA / PCRA — Plan de Continuité d'Activité", leftMargin=28, rightMargin=28, topMargin=32, bottomMargin=32)
    styles = getSampleStyleSheet()
    style_section = styles["Heading2"].clone("section", fontSize=12, spaceBefore=14, spaceAfter=6)
    elements = [
        Paragraph("Plan de Continuité / Restauration d'Activité (PCA / PCRA)", styles["Title"]),
        Paragraph("Annexe numérique — cartographie applicative et contacts des éditeurs", styles["Normal"]),
    ]
    if critere_si:
        elements.append(Paragraph(f"Périmètre : {critere_si}", styles["Normal"]))
    elements += [Paragraph(sous_titre, styles["Normal"]), Spacer(1, 10)]

    def _tableau(entetes: list[str], lignes: list[list[str]], largeurs: list[float]) -> Table:
        donnees = [entetes] + [l for l in lignes]
        table = Table(donnees, repeatRows=1, colWidths=largeurs)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
        ]))
        return table

    # Tableau 1 — applications par criticité décroissante (PCA)
    elements.append(Paragraph("Applications critiques et besoins en disponibilité", style_section))
    if applications:
        largeurs = [95, 105, 78, 62, 62, 128]
        elements.append(_tableau(
            ["Application", "Éditeur", "Disponibilité", "Hébergement", "Support", "Contact"],
            applications,
            largeurs,
        ))
    else:
        elements.append(Paragraph("Aucune application dans le périmètre.", styles["Normal"]))

    # Tableau 2 — contacts des éditeurs / supports (PCRA)
    elements.append(Paragraph("Contacts des éditeurs — support et maintenance", style_section))
    if contacts:
        elements.append(_tableau(
            ["Fournisseur", "Objet", "Téléphone", "Mail", "Plage d'intervention"],
            contacts,
            [105, 105, 72, 130, 118],
        ))
    else:
        elements.append(Paragraph("Aucun contact d'éditeur dans le périmètre.", styles["Normal"]))

    # Légende — critères de disponibilité (cf. Annexe 4, note explicative)
    elements.append(Paragraph("Critères de disponibilité", style_section))
    legende = Table(
        [
            ["Niveau", "Besoin", "Durée de remise en service maximale"],
            ["1", "Faible", "≤ 28 jours"],
            ["2", "Significatif", "≤ 24 h"],
            ["3", "Important", "≤ 4 h"],
            ["4", "Critique", "≤ 1 h"],
        ],
        colWidths=[45, 90, 200],
    )
    legende.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
    ]))
    elements.append(legende)
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        "Document généré automatiquement par PilotageSI à partir de la cartographie du SI "
        "(import « Plan blanc numérique — Annexe 4 »).", styles["Italic"]
    ))
    doc.build(elements)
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
