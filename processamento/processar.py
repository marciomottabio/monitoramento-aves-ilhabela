#!/usr/bin/env python3
"""Processa abas anuais do eBird e gera JSON consumido pelo dashboard."""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dados" / "monitoramento.xlsx"
OUTPUT = ROOT / "site" / "data" / "dados.json"
ANNUAL_SHEETS = ["Estu_2023", "Estu_2024", "Estu_2025", "Estu_2026"]
REQUIRED = ["Submission ID", "Common Name", "Scientific Name", "Count", "Date", "Protocol", "Duration (Min)"]

def serial(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()[:10]
    return str(value) if value is not None else ""

def number(value):
    if value is None or str(value).strip() == "" or str(value).strip().upper() == "X":
        return None
    try:
        result = float(value)
        return int(result) if result.is_integer() else result
    except (TypeError, ValueError):
        return None

def main():
    if not SOURCE.exists():
        raise SystemExit(f"Planilha não encontrada: {SOURCE}")
    workbook = openpyxl.load_workbook(SOURCE, read_only=True, data_only=True)
    missing_sheets = [name for name in ANNUAL_SHEETS if name not in workbook.sheetnames]
    if missing_sheets:
        raise SystemExit(f"Abas anuais ausentes: {missing_sheets}")

    observations = {}
    checklists = {}
    diagnostics = {
        "traveling_rows_excluded": 0,
        "non_stationary_rows_excluded": 0,
        "duplicate_observations_removed": 0,
        "x_records": 0,
        "sheets_used": ANNUAL_SHEETS,
        "aggregate_sheet_ignored": "2025-2026",
    }

    for sheet_name in ANNUAL_SHEETS:
        worksheet = workbook[sheet_name]
        iterator = worksheet.iter_rows(values_only=True)
        header = next(iterator, None)
        if not header:
            continue
        columns = {str(value).strip(): index for index, value in enumerate(header) if value is not None}
        missing = [column for column in REQUIRED if column not in columns]
        if missing:
            raise SystemExit(f"{sheet_name}: colunas obrigatórias ausentes: {missing}")

        for row_number, row in enumerate(iterator, start=2):
            # A exportação pode deixar mais de um milhão de linhas formatadas vazias.
            if not any(value is not None for value in row):
                continue
            protocol = str(row[columns["Protocol"]] or "").strip()
            if protocol == "eBird - Traveling Count":
                diagnostics["traveling_rows_excluded"] += 1
                continue
            if protocol != "eBird - Stationary Count":
                diagnostics["non_stationary_rows_excluded"] += 1
                continue

            submission_id = str(row[columns["Submission ID"]] or "").strip()
            scientific_name = str(row[columns["Scientific Name"]] or "").strip()
            if not submission_id or not scientific_name:
                raise SystemExit(f"{sheet_name} linha {row_number}: Submission ID ou Scientific Name vazio")

            date_text = serial(row[columns["Date"]])
            try:
                observed_date = datetime.fromisoformat(date_text).date()
            except ValueError:
                raise SystemExit(f"{sheet_name} linha {row_number}: data inválida: {date_text}")

            duration = number(row[columns["Duration (Min)"]])
            raw_count = str(row[columns["Count"]] if row[columns["Count"]] is not None else "").strip()
            is_x = raw_count.upper() == "X"
            count = number(raw_count)
            if is_x:
                diagnostics["x_records"] += 1

            key = (submission_id, scientific_name)
            record = {
                "id": submission_id,
                "date": observed_date.isoformat(),
                "year": observed_date.year,
                "month": observed_date.month,
                "common": str(row[columns["Common Name"]] or ""),
                "sci": scientific_name,
                "count": count,
                "raw": "X" if is_x else raw_count,
                "duration": duration,
            }
            if key in observations:
                if observations[key] != record:
                    raise SystemExit(f"Duplicidade inconsistente para {key} em {sheet_name} linha {row_number}")
                diagnostics["duplicate_observations_removed"] += 1
                continue
            observations[key] = record

            checklist = checklists.setdefault(
                submission_id,
                {"id": submission_id, "date": observed_date.isoformat(), "year": observed_date.year,
                 "month": observed_date.month, "duration": duration},
            )
            if (checklist["date"], checklist["duration"]) != (observed_date.isoformat(), duration):
                raise SystemExit(f"Metadados inconsistentes para checklist {submission_id}")

    rows = sorted(observations.values(), key=lambda item: (item["date"], item["id"], item["sci"]))
    ids_by_year = defaultdict(set)
    species_by_year = defaultdict(set)
    individuals_by_year = Counter()
    lists_15_by_year = Counter()

    for item in rows:
        ids_by_year[item["year"]].add(item["id"])
        species_by_year[item["year"]].add(item["sci"])
        if item["count"] is not None:
            individuals_by_year[item["year"]] += item["count"]
    for checklist in checklists.values():
        if checklist["duration"] == 15:
            lists_15_by_year[checklist["year"]] += 1

    annual = []
    for year in range(2023, datetime.now().year + 1):
        list_count = len(ids_by_year[year])
        annual.append({
            "year": year,
            "lists": list_count,
            "species": len(species_by_year[year]) if list_count else None,
            "individuals": individuals_by_year[year] if list_count else None,
            "lists_15min": lists_15_by_year[year],
        })

    summary = {
        "checklists": len(checklists),
        "observations": len(rows),
        "species": len({item["sci"] for item in rows}),
        "individuals": sum(item["count"] or 0 for item in rows),
        "lists_15min": sum(1 for item in checklists.values() if item["duration"] == 15),
        "annual": annual,
        "diagnostics": diagnostics,
        "source_file": SOURCE.name,
        "generated_at": datetime.now().astimezone().isoformat(),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({"summary": summary, "data": rows}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
