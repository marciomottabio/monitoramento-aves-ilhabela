#!/usr/bin/env python3
"""Valida os táxons presentes na planilha antes da publicação do dashboard."""
from __future__ import annotations
import csv, json, re
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dados" / "monitoramento.xlsx"
REFERENCE = ROOT / "taxonomia" / "ebird_clements_v2026.csv"
OFFICIAL = ROOT / "taxonomia" / "fontes" / "eBird_Taxonomy_v2026-october-2026.csv"
SHEETS = ["Estu_2023", "Estu_2024", "Estu_2025", "Estu_2026"]
REQUIRED = ["Submission ID", "Scientific Name", "Protocol"]
ALIASES = {"columba livia (feral pigeon)": "columba livia"}

def norm(value):
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()

def norm_family(value):
    return norm(re.split(r"\s*\(", value or "", maxsplit=1)[0])

def field(row, *names):
    lookup = {norm(k).replace("_", " "): v for k, v in row.items() if k}
    for name in names:
        key = norm(name).replace("_", " ")
        if key in lookup:
            return str(lookup[key] or "").strip()
    return ""

def main():
    for path in (SOURCE, REFERENCE, OFFICIAL):
        if not path.exists():
            raise SystemExit(f"Arquivo obrigatório não encontrado: {path.relative_to(ROOT)}")
    with REFERENCE.open(encoding="utf-8-sig", newline="") as f:
        ref_rows = list(csv.DictReader(f))
    required_ref = {"scientific_name", "family_expected", "order_expected", "category_expected"}
    if not ref_rows or not required_ref.issubset(ref_rows[0]):
        raise SystemExit(f"Referência taxonômica deve conter: {sorted(required_ref)}")
    ref = {norm(r["scientific_name"]): r for r in ref_rows}

    official = {}
    with OFFICIAL.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for row in reader:
            sci = field(row, "Scientific name", "SCI_NAME")
            if sci:
                official.setdefault(norm(sci), []).append(row)
    if not official:
        raise SystemExit(f"CSV oficial sem coluna de nome científico reconhecida: {headers}")

    wb = openpyxl.load_workbook(SOURCE, read_only=True, data_only=True)
    missing_sheets = [s for s in SHEETS if s not in wb.sheetnames]
    if missing_sheets:
        raise SystemExit(f"Abas anuais ausentes: {missing_sheets}")
    taxa = {}
    for sheet_name in SHEETS:
        ws = wb[sheet_name]
        it = ws.iter_rows(values_only=True)
        header = next(it, None)
        if not header:
            continue
        cols = {str(v).strip(): i for i, v in enumerate(header) if v is not None}
        missing = [c for c in REQUIRED if c not in cols]
        if missing:
            raise SystemExit(f"{sheet_name}: colunas obrigatórias ausentes: {missing}")
        for line, row in enumerate(it, start=2):
            if not any(v is not None for v in row):
                continue
            if str(row[cols["Protocol"]] or "").strip() != "eBird - Stationary Count":
                continue
            sci = str(row[cols["Scientific Name"]] or "").strip()
            if not sci:
                raise SystemExit(f"{sheet_name} linha {line}: Scientific Name vazio")
            entry = taxa.setdefault(norm(sci), {"name": sci, "sheets": set(), "rows": 0})
            entry["sheets"].add(sheet_name)
            entry["rows"] += 1

    errors, results = [], []
    for key, info in sorted(taxa.items()):
        name = info["name"]
        expected = ref.get(key)
        official_rows = official.get(ALIASES.get(key, key), [])
        if expected is None:
            status = "NÃO CADASTRADO NA REFERÊNCIA"
            errors.append(f"TÁXON NOVO/NÃO CADASTRADO: {name}")
            results.append({"taxon": name, "status": status})
            continue
        if not official_rows:
            status = "NÃO LOCALIZADO NA FONTE OFICIAL"
            errors.append(f"TÁXON DA REFERÊNCIA NÃO LOCALIZADO NO eBird v2026: {name}")
            results.append({"taxon": name, "status": status})
            continue
        # O CSV eBird pode conter mais de uma linha para o mesmo nome científico
        # (por exemplo, categoria species e domestic). Seleciona a linha cuja
        # classificação completa corresponde à referência versionada.
        candidates = []
        for official_row in official_rows:
            family = field(official_row, "Family")
            order = field(official_row, "Order", "order1")
            category = field(official_row, "Category")
            checks = {
                "família": norm_family(expected["family_expected"]) == norm_family(family),
                "ordem": norm(expected["order_expected"]) == norm(order),
                "categoria": norm(expected["category_expected"]) == norm(category),
            }
            candidates.append((all(checks.values()), family, order, category, checks))
        matching = [candidate for candidate in candidates if candidate[0]]
        if matching:
            _, family, order, category, checks = matching[0]
            status = "OK"
        else:
            _, family, order, category, checks = candidates[0]
            failed = [label for label, ok in checks.items() if not ok]
            status = "DIVERGÊNCIA: " + ", ".join(failed)
            options = "; ".join(
                f"{field(row, 'Family')} | {field(row, 'Order', 'order1')} | {field(row, 'Category')}"
                for row in official_rows
            )
            errors.append(
                f"{name}: {status}; referência=({expected['family_expected']}, "
                f"{expected['order_expected']}, {expected['category_expected']}); "
                f"opções eBird=({options})"
            )
        results.append({
            "taxon": name, "status": status, "family_official": family,
            "order_official": order, "category_official": category,
            "records": info["rows"], "sheets": ";".join(sorted(info["sheets"])),
        })

    print(json.dumps({
        "source": str(SOURCE.relative_to(ROOT)),
        "taxonomy_version": "eBird Taxonomy v2026 (October 2026)",
        "distinct_stationary_taxa": len(taxa),
        "registered_taxa": sum(r["status"] == "OK" for r in results),
        "new_or_unregistered_taxa": sum(r["status"] == "NÃO CADASTRADO NA REFERÊNCIA" for r in results),
        "classification_divergences": sum(str(r["status"]).startswith("DIVERGÊNCIA") for r in results),
        "results": results,
    }, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit("\n".join(errors))
    print("VALIDAÇÃO TAXONÔMICA DA PLANILHA APROVADA")

if __name__ == "__main__":
    main()
