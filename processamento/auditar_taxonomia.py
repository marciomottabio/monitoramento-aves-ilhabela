#!/usr/bin/env python3
"""Audita nomes científicos e classificação contra o CSV oficial eBird Taxonomy."""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "taxonomia" / "ebird_clements_v2026.csv"
OFFICIAL_DEFAULT = ROOT / "taxonomia" / "fontes" / "eBird_Taxonomy_v2026-october-2026.csv"
REPORT = ROOT / "docs" / "auditoria_taxonomia_v2026.csv"


def norm(value: str) -> str:
    return re.sub(r"\\s+", " ", (value or "").strip()).casefold()


def get_field(row, *candidates):
    normalized = {norm(k).replace("_", " "): v for k, v in row.items() if k}
    for candidate in candidates:
        key = norm(candidate).replace("_", " ")
        if key in normalized:
            return (normalized[key] or "").strip()
    return ""


def norm_family(value: str) -> str:
    # O CSV eBird inclui a descrição da família entre parênteses.
    return norm(re.split(r"\\s*\\(", value or "", maxsplit=1)[0])


def compare(expected: str, observed: str, family: bool = False) -> str:
    left = norm_family(expected) if family else norm(expected)
    right = norm_family(observed) if family else norm(observed)
    if not left or not right:
        return "CAMPO AUSENTE"
    return "OK" if left == right else "DIVERGÊNCIA"


def main():
    if len(sys.argv) > 2:
        raise SystemExit("Uso: python processamento/auditar_taxonomia.py [caminho/CSV_oficial]")

    official_path = Path(sys.argv[1]) if len(sys.argv) == 2 else OFFICIAL_DEFAULT
    if not official_path.is_absolute():
        official_path = ROOT / official_path
    if not official_path.exists():
        raise SystemExit(f"CSV oficial não encontrado: {official_path}")

    with REFERENCE.open(encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))

    required_reference = {"scientific_name", "family_expected", "order_expected", "category_expected"}
    if not expected or not required_reference.issubset(expected[0]):
        raise SystemExit(
            "A tabela de referência precisa conter: "
            + ", ".join(sorted(required_reference))
        )

    official = {}
    with official_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for row in reader:
            scientific = get_field(row, "Scientific name", "SCI_NAME", "Scientific Name", "sci_name")
            if scientific:
                official[norm(scientific)] = row

    if not official:
        raise SystemExit(
            "Não encontrei a coluna de nome científico. "
            f"Cabeçalhos identificados: {headers}"
        )

    alias = {"columba livia (feral pigeon)": "columba livia"}
    results, errors = [], []

    for item in expected:
        name = item["scientific_name"].strip()
        key = norm(name)
        matched_by = "exact"
        row = official.get(key)
        if row is None and key in alias:
            row = official.get(alias[key])
            matched_by = "alias documentado"

        if row is None:
            errors.append(f"Táxon não localizado: {name}. Verificar possível alteração de nomenclatura, sinonímia ou remoção.")
            results.append({
                "scientific_name_reference": name,
                "scientific_name_official": "",
                "family_expected": item["family_expected"],
                "family_official": "",
                "order_expected": item["order_expected"],
                "order_official": "",
                "category_expected": item["category_expected"],
                "category_official": "",
                "matched_by": "não encontrado",
                "scientific_name_status": "NÃO LOCALIZADO — REVISÃO NOMENCLATURAL",
                "family_status": "NÃO AVALIADO",
                "order_status": "NÃO AVALIADO",
                "category_status": "NÃO AVALIADO",
                "overall_status": "REVISAR",
            })
            continue

        scientific_official = get_field(row, "Scientific name", "SCI_NAME", "Scientific Name", "sci_name")
        family = get_field(row, "Family", "family")
        order = get_field(row, "Order", "order1", "order")
        category = get_field(row, "Category", "category")

        scientific_status = "OK" if matched_by == "exact" else "OK — ALIAS DOCUMENTADO"
        family_status = compare(item["family_expected"], family, family=True)
        order_status = compare(item["order_expected"], order)
        category_status = compare(item["category_expected"], category)
        statuses = [family_status, order_status, category_status]
        overall = "OK" if all(s == "OK" for s in statuses) else "DIVERGÊNCIA"

        if overall != "OK":
            errors.append(
                f"{name}: família={family_status} ({family}); "
                f"ordem={order_status} ({order}); categoria={category_status} ({category})"
            )

        results.append({
            "scientific_name_reference": name,
            "scientific_name_official": scientific_official,
            "family_expected": item["family_expected"],
            "family_official": family,
            "order_expected": item["order_expected"],
            "order_official": order,
            "category_expected": item["category_expected"],
            "category_official": category,
            "matched_by": matched_by,
            "scientific_name_status": scientific_status,
            "family_status": family_status,
            "order_status": order_status,
            "category_status": category_status,
            "overall_status": overall,
        })

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "scientific_name_reference", "scientific_name_official",
        "family_expected", "family_official", "order_expected", "order_official",
        "category_expected", "category_official", "matched_by",
        "scientific_name_status", "family_status", "order_status",
        "category_status", "overall_status",
    ]
    with REPORT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)

    counts = Counter(r["overall_status"] for r in results)
    field_counts = {
        "family": dict(Counter(r["family_status"] for r in results)),
        "order": dict(Counter(r["order_status"] for r in results)),
        "category": dict(Counter(r["category_status"] for r in results)),
        "scientific_name": dict(Counter(r["scientific_name_status"] for r in results)),
    }
    print(json.dumps({
        "version": "eBird Taxonomy v2026 (October 2026)",
        "official_source": str(official_path),
        "expected_taxa": len(expected),
        "matched_taxa": sum(r["matched_by"] != "não encontrado" for r in results),
        "overall_statuses": dict(counts),
        "field_statuses": field_counts,
        "report": str(REPORT),
    }, ensure_ascii=False, indent=2))

    if errors:
        raise SystemExit("\\n".join(errors))
    print("AUDITORIA TAXONÔMICA COMPLETA APROVADA")


if __name__ == "__main__":
    main()
