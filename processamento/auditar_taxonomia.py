#!/usr/bin/env python3
"""Audita a tabela taxonômica versionada contra o CSV oficial eBird Taxonomy."""
from __future__ import annotations
import csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "taxonomia" / "ebird_clements_v2026.csv"
REPORT = ROOT / "docs" / "auditoria_taxonomia_v2026.csv"

def norm(value: str) -> str:
    return re.sub(r"\\s+", " ", (value or "").strip()).casefold()

def get_field(row, *candidates):
    normalized = {norm(k).replace("_", " "): v for k, v in row.items() if k}
    for candidate in candidates:
        key = norm(candidate).replace("_", " ")
        if key in normalized:
            return normalized[key]
    return ""

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python processamento/auditar_taxonomia.py /caminho/ebird_taxonomy_v2026.csv")
    official_path = Path(sys.argv[1])
    if not official_path.exists():
        raise SystemExit(f"CSV oficial não encontrado: {official_path}")
    with REFERENCE.open(encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))
    official = {}
    with official_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise SystemExit("CSV oficial sem cabeçalho.")
        for row in reader:
            scientific = get_field(row, "Scientific name", "SCI_NAME", "Scientific Name")
            if scientific:
                official[norm(scientific)] = row
    if not official:
        raise SystemExit(f"Não encontrei a coluna de nome científico. Cabeçalhos: {reader.fieldnames}")
    alias = {"columba livia (feral pigeon)": "columba livia"}
    results = []
    errors = []
    for item in expected:
        name = item["scientific_name"].strip()
        key = norm(name)
        matched_by = "exact"
        row = official.get(key)
        if row is None and key in alias:
            row = official.get(alias[key])
            matched_by = "alias documentado"
        if row is None:
            errors.append(f"Táxon ausente no CSV oficial: {name}")
            results.append({"scientific_name":name,"family_expected":item["family_expected"],"family_official":"","order_official":"","category_official":"","matched_by":"não encontrado","status":"AUSENTE"})
            continue
        family = get_field(row, "Family")
        order = get_field(row, "Order")
        category = get_field(row, "Category")
        status = "OK" if norm(family) == norm(item["family_expected"]) else "DIVERGÊNCIA DE FAMÍLIA"
        if status != "OK":
            errors.append(f"{name}: família esperada {item['family_expected']}; oficial {family}")
        results.append({"scientific_name":name,"family_expected":item["family_expected"],"family_official":family,"order_official":order,"category_official":category,"matched_by":matched_by,"status":status})
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["scientific_name","family_expected","family_official","order_official","category_official","matched_by","status"])
        writer.writeheader(); writer.writerows(results)
    counts=Counter(r["status"] for r in results)
    print(json.dumps({"version":"eBird Taxonomy v2026","expected_taxa":len(expected),"matched_taxa":sum(r["status"]!="AUSENTE" for r in results),"statuses":dict(counts),"report":str(REPORT)},ensure_ascii=False,indent=2))
    if errors:
        raise SystemExit("\\n".join(errors))
    print("AUDITORIA TAXONÔMICA APROVADA")

if __name__ == "__main__":
    main()
