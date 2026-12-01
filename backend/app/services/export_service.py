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
