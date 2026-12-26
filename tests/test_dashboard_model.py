"""The Power BI model must match the tables it reads, or the report breaks when it refreshes."""

import json
import re
import subprocess
from pathlib import Path

import pytest
from test_dashboard_export import con  # noqa: F401  (the fixture with every dashboard table)

from mandiwatch.config import ROOT

MODEL = ROOT / "dashboard" / "MandiWatch.SemanticModel" / "definition"
TYPES = {
    "INTEGER": "int64",
    "BIGINT": "int64",
    "DOUBLE": "double",
    "VARCHAR": "string",
    "BOOLEAN": "boolean",
    "DATE": "dateTime",
}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def model_columns():
    """Every column in the model, as (table, column): type."""
    found = {}
    for path in (MODEL / "tables").glob("*.tmdl"):
        for block in re.split(r"\n\tcolumn ", read(path))[1:]:
            source = re.search(r"\n\t\tsourceColumn: (\S+)", block)[1]
            found[path.stem, source] = re.search(r"\n\t\tdataType: (\S+)", block)[1]
    return found


def test_model_columns_exist_in_the_exported_files(con):  # noqa: F811
    columns = model_columns()
    assert len({table for table, _ in columns}) == 14
    for table in {table for table, _ in columns}:
        real = {name: TYPES[kind] for name, kind, *_ in con.sql(f"describe {table}").fetchall()}
        assert {c: kind for (t, c), kind in columns.items() if t == table} == real, table


def test_measures_and_relationships_use_real_columns():
    columns = set(model_columns())
    used = {
        pair
        for path in (MODEL / "tables").glob("*.tmdl")
        for pair in re.findall(r"\b((?:mart|dim)_\w+)\[(\w+)\]", read(path))
    }
    links = re.findall(r"(?:from|to)Column: (\w+)\.(\w+)", read(MODEL / "relationships.tmdl"))
    assert used
    assert links
    assert used | set(links) <= columns


def test_filters_flow_one_way():
    text = read(MODEL / "relationships.tmdl")
    assert "bothDirections" not in text
    assert "isActive: false" not in text


@pytest.mark.parametrize("name", ["localSettings.json", "cache.abf"])
def test_private_power_bi_files_are_ignored(name):
    assert f"**/.pbi/{name}" in read(ROOT / ".gitignore").splitlines()


def test_charts_use_real_fields():
    measures = {
        (path.stem, name)
        for path in (MODEL / "tables").glob("*.tmdl")
        for name in re.findall(r"\n\tmeasure '([^']+)'", read(path))
    }
    fields = set()

    def collect(node):
        if isinstance(node, dict):
            for kind in ("Column", "Measure"):
                source = node.get(kind, {}).get("Expression", {}).get("SourceRef", {})
                if "Entity" in source:
                    fields.add((kind, source["Entity"], node[kind]["Property"]))
        for child in node.values() if isinstance(node, dict) else node:
            if isinstance(child, dict | list):
                collect(child)

    pages = ROOT / "dashboard" / "MandiWatch.Report" / "definition" / "pages"
    for path in pages.glob("*/visuals/*/visual.json"):
        collect(json.loads(read(path)))
    assert fields
    columns = {("Column", *column) for column in model_columns()}
    assert fields <= columns | {("Measure", *measure) for measure in measures}


def test_no_home_folder_is_stored_in_git():
    # Searches what Git holds, not the working copy, which needs a real path for Power BI.
    found = subprocess.run(
        [
            "git",
            "grep",
            "--cached",
            "-l",
            "-i",
            "-E",
            r"[a-z]:[\\/]+users[\\/]+",
            "--",
            "dashboard",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert found.returncode in (0, 1), found.stderr
    assert found.stdout.splitlines() == []


def test_git_holds_every_table_the_model_reads_and_no_daily_prices():
    listed = subprocess.run(
        ["git", "ls-files", "dashboard/data/*.parquet"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    stored = {Path(name).stem for name in listed.stdout.splitlines()}
    model = {path.stem for path in (MODEL / "tables").glob("*.tmdl")}
    assert model <= stored
    assert {name for name in stored if not name.startswith(("mart_", "dim_"))} == set()
