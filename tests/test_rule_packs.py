"""Tests for YAML column-alias / UOM rule packs (issue #9)."""

from __future__ import annotations

import copy

import pandas as pd
import pytest
from pydantic import ValidationError

from tonoplast.engine.harmonizer import UOM_SYNONYM_MAP, normalize_uom_quantity
from tonoplast.ingestion import TABLE_SCHEMAS, load_rule_packs, validate_and_prepare_table
from tonoplast.ingestion.rule_packs import load_env_rule_packs

PACK = """
version: 1
name: demo-german-sap
column_aliases:
  PURCHASE_ORDER_LINES:
    po_number: ["Einkaufsbeleg"]
    internal_part_num: ["Materialnummer"]
    ordered_qty: ["Bestellmenge"]
uom_synonyms:
  stk: EA
"""


@pytest.fixture(autouse=True)
def _restore_globals():
    schemas, uoms = copy.deepcopy(TABLE_SCHEMAS), dict(UOM_SYNONYM_MAP)
    yield
    TABLE_SCHEMAS.clear()
    TABLE_SCHEMAS.update(schemas)
    UOM_SYNONYM_MAP.clear()
    UOM_SYNONYM_MAP.update(uoms)


def test_rule_pack_adds_aliases_and_uom_synonyms(tmp_path) -> None:
    df = pd.DataFrame([{"Einkaufsbeleg": "PO-1", "Materialnummer": "M-1", "Bestellmenge": 5}])
    assert validate_and_prepare_table(df, "PURCHASE_ORDER_LINES").is_valid is False

    (tmp_path / "sap_de.yml").write_text(PACK)
    packs = load_rule_packs([tmp_path])
    assert [p.name for p in packs] == ["demo-german-sap"]

    rep = validate_and_prepare_table(df, "PURCHASE_ORDER_LINES")
    assert rep.is_valid is True
    assert rep.mapped_columns == {
        "Einkaufsbeleg": "po_number",
        "Materialnummer": "internal_part_num",
        "Bestellmenge": "ordered_qty",
    }
    assert UOM_SYNONYM_MAP["STK"] == "EA"
    assert normalize_uom_quantity(3, "STK", "EA") == 3.0

    # Re-loading is idempotent and built-in aliases keep priority.
    load_rule_packs([tmp_path / "sap_de.yml"])
    aliases = TABLE_SCHEMAS["PURCHASE_ORDER_LINES"]["aliases"]["po_number"]
    assert aliases[0] == "po_number" and aliases.count("einkaufsbeleg") == 1

    # Built-in UOM synonyms keep priority over pack overrides.
    override_pack = tmp_path / "override.yml"
    override_pack.write_text("version: 1\nname: override-test\nuom_synonyms:\n  KGS: EA\n")
    load_rule_packs([override_pack])
    assert UOM_SYNONYM_MAP["KGS"] == "KG"


def test_env_rule_packs_and_validation_errors(tmp_path, monkeypatch) -> None:
    good = tmp_path / "good.yaml"
    good.write_text(PACK)
    monkeypatch.setenv("TONOPLAST_RULE_PACKS", str(good))
    assert [p.name for p in load_env_rule_packs()] == ["demo-german-sap"]
    monkeypatch.delenv("TONOPLAST_RULE_PACKS")
    assert load_env_rule_packs() == []

    for bad in (
        "version: 2\nname: x\n",
        "version: 1\nname: '   '\n",
        "name: x\ncolumn_aliases:\n  NOT_A_TABLE:\n    a: [b]\n",
        "name: x\ncolumn_aliases:\n  ITEM_MASTER:\n    not_a_column: [b]\n",
        "name: x\nunknown_key: 1\n",
        "name: x\nuom_synonyms:\n  '': EA\n",
        "name: x\nuom_synonyms:\n  STK: '   '\n",
        "name: x\nuom_synonyms:\n  stk: EA\n  STK: PCS\n",
    ):
        f = tmp_path / "bad.yml"
        f.write_text(bad)
        with pytest.raises(ValidationError):
            load_rule_packs([f])
