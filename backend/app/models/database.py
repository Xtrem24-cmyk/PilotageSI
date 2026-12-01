"""Instancie la Base importable sans dépendance circulaire."""

from app.core.database import Base

__all__ = ["Base"]
