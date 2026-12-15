"""Git-versioned YAML rule packs for column aliases and UOM synonyms.

Built-in aliases stay in ``TABLE_SCHEMAS`` / ``UOM_SYNONYM_MAP``. Rule packs only add to them,
so a plant can version its own ERP profiles without editing Python source::

    version: 1
    name: acme-sap-profile
    column_aliases:
      PURCHASE_ORDER_LINES:
        po_number: ["Beleg", "Einkaufsbeleg"]
    uom_synonyms:
      STK: EA

Packs listed in ``TONOPLAST_RULE_PACKS`` (files or directories, ``os.pathsep``-separated) load on import.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List

from pydantic import BaseModel, ConfigDict, field_validator, model_validator
import yaml

from tonoplast.engine.harmonizer import UOM_SYNONYM_MAP
from tonoplast.ingestion.loader import TABLE_SCHEMAS, _normalize_header, get_all_canonical_columns

SUPPORTED_RULE_PACK_VERSIONS = {1}


class RulePack(BaseModel):
    """Validated rule pack. Unknown keys, tables, or canonical columns are rejected."""

    model_config = ConfigDict(extra="forbid")

    version: int = 1
    name: str
    column_aliases: Dict[str, Dict[str, List[str]]] = {}
    uom_synonyms: Dict[str, str] = {}

    @field_validator("version")
    @classmethod
    def _check_version(cls, v: int) -> int:
        if v not in SUPPORTED_RULE_PACK_VERSIONS:
            raise ValueError(f"Unsupported rule pack version {v}; supported: {sorted(SUPPORTED_RULE_PACK_VERSIONS)}")
        return v

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Rule pack name must be non-empty")
        return cleaned

    @field_validator("uom_synonyms")
    @classmethod
    def _check_uom_synonyms(cls, v: Dict[str, str]) -> Dict[str, str]:
        normalized: Dict[str, str] = {}
        for raw, target in v.items():
            norm_raw = raw.strip().upper()
            norm_target = target.strip().upper()
            if not norm_raw or not norm_target:
                raise ValueError(f"UOM synonym entries must be non-empty ({raw!r}: {target!r})")
            if norm_raw in normalized and normalized[norm_raw] != norm_target:
                raise ValueError(f"Conflicting UOM synonym '{norm_raw}' in rule pack")
            normalized[norm_raw] = norm_target
        return normalized

    @model_validator(mode="after")
    def _check_targets(self) -> "RulePack":
        for table, cols in self.column_aliases.items():
            if table.upper() not in TABLE_SCHEMAS:
                raise ValueError(f"Unknown table '{table}' in rule pack '{self.name}'")
            canonical = set(get_all_canonical_columns(table))
            for col in cols:
                if col not in canonical:
                    raise ValueError(f"Unknown column '{table}.{col}' in rule pack '{self.name}'")
        return self


def apply_rule_pack(pack: RulePack) -> None:
    """Append pack aliases (normalized, de-duplicated, lowest priority) and UOM synonyms in place."""
    for table, cols in pack.column_aliases.items():
        aliases = TABLE_SCHEMAS[table.upper()]["aliases"]
        for col, extra in cols.items():
            current = aliases.setdefault(col, [col])
            for al in extra:
                norm = _normalize_header(al)
                if norm and norm not in current:
                    current.append(norm)
    for raw, target in pack.uom_synonyms.items():
        UOM_SYNONYM_MAP.setdefault(str(raw).strip().upper(), str(target).strip().upper())


def load_rule_pack(path: str | Path) -> RulePack:
    """Parse, validate, and apply one YAML rule pack file."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    pack = RulePack.model_validate(data)
    apply_rule_pack(pack)
    return pack


def load_rule_packs(paths: str | Path | List[str | Path]) -> List[RulePack]:
    """Load rule pack files, or every ``*.yml`` / ``*.yaml`` in given directories (sorted by name)."""
    if isinstance(paths, (str, Path)):
        paths = [p for p in str(paths).split(os.pathsep) if p.strip()]
    packs: List[RulePack] = []
    for entry in paths:
        p = Path(entry).expanduser()
        files = sorted([*p.glob("*.yml"), *p.glob("*.yaml")]) if p.is_dir() else [p]
        packs.extend(load_rule_pack(f) for f in files)
    return packs


def load_env_rule_packs() -> List[RulePack]:
    """Load packs from ``TONOPLAST_RULE_PACKS``; a broken pack fails loudly rather than being skipped."""
    raw = os.getenv("TONOPLAST_RULE_PACKS", "")
    return load_rule_packs(raw) if raw.strip() else []
