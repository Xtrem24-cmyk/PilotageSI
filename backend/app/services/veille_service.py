"""Veille vulnérabilités : analyse des flux RSS/Atom (CERT-FR) sans dépendance externe.

Deux modes d'import complémentaires :
- flux distant (bouton « Importer le flux CERT-FR ») : le backend télécharge le flux
  quand le poste a un accès réseau (std lib urllib, dans un thread) ;
- fichier local : l'utilisateur enregistre le XML du flux (ou d'une page CERT-FR)
  et le dépose — chemin 100 % hors ligne.
"""
from __future__ import annotations

import asyncio
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

URL_FLUX_CERT_FR = "https://www.cert.ssi.gouv.fr/feed/"

RE_CVE = re.compile(r"CVE-\d{4}-\d{4,}", re.IGNORECASE)
RE_REFERENCE_CERTFR = re.compile(r"(CERTFR-\d{4}-\w{3,4}-\d{3,})", re.IGNORECASE)
RE_HTML = re.compile(r"<[^>]+>")
RE_ESPACE = re.compile(r"\s+")


class ErreurFlux(Exception):
    """Le flux n'a pas pu être téléchargé ou analysé."""


def _texte(noeud: ET.Element | None) -> str:
    if noeud is None or noeud.text is None:
        return ""
    return RE_ESPACE.sub(" ", noeud.text).strip()


def _nettoyer_html(texte: str) -> str:
    return RE_ESPACE.sub(" ", RE_HTML.sub(" ", texte)).strip()


def _date_iso(brute: str | None) -> str | None:
    if not brute:
        return None
    brute = brute.strip()
    try:
        return parsedate_to_datetime(brute).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        pass
    m = re.match(r"(\d{4}-\d{2}-\d{2})", brute)
    return m.group(1) if m else None


def _reference(titre: str, lien: str) -> str:
    m = RE_REFERENCE_CERTFR.search(lien) or RE_REFERENCE_CERTFR.search(titre)
    if m:
        return m.group(1).upper()
    m = RE_CVE.search(titre)
    if m:
        return m.group(0).upper()
    return titre[:60] or "SANS-REFERENCE"


def _type_avis(titre: str, lien: str) -> str:
    bas = f"{titre} {lien}".lower()
    if "/alerte" in bas or "-ale-" in bas:
        return "alerte"
    return "avis"


def parse_flux(contenu: bytes | str) -> list[dict]:
    """Analyse un flux RSS 2.0 ou Atom et retourne la liste des bulletins."""
    if isinstance(contenu, str):
        contenu = contenu.encode("utf-8", errors="replace")
    try:
        racine = ET.fromstring(contenu)
    except ET.ParseError as exc:
        raise ErreurFlux(f"XML invalide : {exc}") from exc

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entrees: list[dict] = []

    items = racine.findall(".//item")
    for item in items:
        titre = _texte(item.find("title"))
        lien = _texte(item.find("link")) or _texte(item.find("guid"))
        description = _nettoyer_html(_texte(item.find("description")))
        entrees.append(
            {
                "reference": _reference(titre, lien),
                "titre": titre or "Bulletin sans titre",
                "date_publication": _date_iso(_texte(item.find("pubDate"))),
                "description": description,
                "lien": lien,
                "type_avis": _type_avis(titre, lien),
            }
        )

    if not entrees:
        for entry in racine.findall(".//atom:entry", ns):
            titre = _texte(entry.find("atom:title", ns))
            lien = ""
            lien_elt = entry.find("atom:link", ns)
            if lien_elt is not None:
                lien = lien_elt.attrib.get("href", "")
            description = _nettoyer_html(_texte(entry.find("atom:summary", ns)))
            publie = _date_iso(_texte(entry.find("atom:published", ns)) or _texte(entry.find("atom:updated", ns)))
            entrees.append(
                {
                    "reference": _reference(titre, lien),
                    "titre": titre or "Bulletin sans titre",
                    "date_publication": publie,
                    "description": description,
                    "lien": lien,
                    "type_avis": _type_avis(titre, lien),
                }
            )

    if not entrees:
        raise ErreurFlux("Aucun item trouvé dans le flux (RSS/Atom attendu)")
    return entrees


def telecharger_flux(url: str, timeout: int = 15) -> bytes:
    """Télécharge le flux (appel bloquant, à exécuter dans un thread)."""
    requete = urllib.request.Request(url, headers={"User-Agent": "PilotageSI/0.14 (veille CVE)"})
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as reponse:
            return reponse.read()
    except Exception as exc:  # noqa: BLE001 — toute erreur réseau devient ErreurFlux
        raise ErreurFlux(f"Flux inaccessible ({url}) : {exc}") from exc


async def telecharger_flux_async(url: str, timeout: int = 15) -> bytes:
    return await asyncio.to_thread(telecharger_flux, url, timeout)


def extraire_cve_ids(*textes: str | None) -> list[str]:
    """Identifiants CVE uniques, dans l'ordre d'apparition, normalisés en majuscules."""
    vus: list[str] = []
    for texte in textes:
        if not texte:
            continue
        for m in RE_CVE.finditer(texte):
            ref = m.group(0).upper()
            if ref not in vus:
                vus.append(ref)
    return vus
