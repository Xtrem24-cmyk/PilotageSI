"""Service risques : cotation, criticité, niveaux."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.risque import ScenarioRisque


def calcule_criticite(impact: int | None, vraisemblance: int | None) -> int | None:
    if impact is None or vraisemblance is None:
        return None
    return int(impact) * int(vraisemblance)


def niveau_criticite(criticite: int | None) -> str | None:
    if criticite is None:
        return None
    if criticite <= 2:
        return "mineur"
    if criticite <= 6:
        return "modere"
    if criticite <= 9:
        return "important"
    return "majeur"


def recalcule_scenario(scenario: ScenarioRisque) -> ScenarioRisque:
    scenario.criticite = calcule_criticite(scenario.impact, scenario.vraisemblance)
    scenario.criticite_net = calcule_criticite(scenario.impact_net, scenario.vraisemblance_net)
    return scenario


async def heatmap_data(db: AsyncSession, scenarios: list[ScenarioRisque]) -> dict:
    """Matrice impact (lignes) × vraisemblance (colonnes) avec comptes de scénarios."""
    matrice: dict[str, int] = {}
    for s in scenarios:
        i, v = s.impact, s.vraisemblance
        if i is not None and v is not None:
            key = f"{i}x{v}"
            matrice[key] = matrice.get(key, 0) + 1
    return {
        "niveaux": [1, 2, 3, 4],
        "matrice": matrice,
        "total": len(scenarios),
    }
