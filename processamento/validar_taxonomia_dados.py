#!/usr/bin/env python3
"""Confere se todos os táxons usados no dashboard constam da referência auditada."""
from __future__ import annotations
import csv, json, re
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dados" / "monitoramento.xlsx"
REFERENCE = ROOT / "taxonomia" / "ebird_clements_v2026.csv"
SHEETS = ["Estu_2023", "Estu_2024", "Estu_2025", "Estu_2026"]
REQUIRED = ["Submission ID", "Scientific Name", "Protocol"]

def norm(value):
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()

def main():
    for path in (SOURCE, REFERENCE):
        if not path.exists():
            raise SystemExit(f"Arquivo obrigatório não encontrado: {path.relative_to(ROOT)}")
    with REFERENCE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or "scientific_name" not in rows[0]:
        raise SystemExit("Tabela de referência sem a coluna scientific_name.")
    reference = {norm(row["scientific_name"]): row["scientific_name"] for row in rows}

    workbook = openpyxl.load_workbook(SOURCE, read_only=True, data_only=True)
    missing_sheets = [s for s in SHEETS if s not in workbook.sheetnames]
    if missing_sheets:
        raise SystemExit(f"Abas anuais ausentes: {missing_sheets}")

    taxa = {}
    for sheet_name in SHEETS:
        ws = workbook[sheet_name]
        it = ws.iter_rows(values_only=True)
        header = next(it, None)
        if not header:
            continue
        columns = {str(v).strip(): i for i, v in enumerate(header) if v is not None}
        missing = [c for c in REQUIRED if c not in columns]
        if missing:
            raise SystemExit(f"{sheet_name}: colunas obrigatórias ausentes: {missing}")
        for line, row in enumerate(it, start=2):
            if not any(v is not None for v in row):
                continue
            if str(row[columns["Protocol"]] or "").strip() != "eBird - Stationary Count":
                continue
            scientific = str(row[columns["Scientific Name"]] or "").strip()
            if not scientific:
                raise SystemExit(f"{sheet_name} linha {line}: Scientific Name vazio")
            entry = taxa.setdefault(norm(scientific), {"name": scientific, "sheets": set(), "records": 0})
            entry["sheets"].add(sheet_name)
            entry["records"] += 1

    unknown = []
    results = []
    for key, entry in sorted(taxa.items()):
        registered = key in reference
        status = "OK" if registered else "NOVO TÁXON — CADASTRO NECESSÁRIO"
        if not registered:
            unknown.append(entry["name"])
        results.append({
            "scientific_name": entry["name"],
            "status": status,
            "records": entry["records"],
            "sheets": ";".join(sorted(entry["sheets"])),
        })

    print(json.dumps({
        "workbook": str(SOURCE.relative_to(ROOT)),
        "reference": str(REFERENCE.relative_to(ROOT)),
        "stationary_distinct_taxa": len(taxa),
        "registered_taxa": len(taxa) - len(unknown),
        "unregistered_taxa": len(unknown),
        "results": results,
    }, ensure_ascii=False, indent=2))
    if unknown:
        raise SystemExit("Táxons novos ou não cadastrados: " + "; ".join(unknown))
    print("VALIDAÇÃO DOS TÁXONS DA PLANILHA APROVADA")

if __name__ == "__main__":
    main()
