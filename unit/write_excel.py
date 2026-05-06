import os
import json
import pandas as pd
from unit.path import Args

result_json = Args().result_json_path
separation_membrane = Args().separation_membrane
JSON_DIR = result_json
OUTPUT_EXCEL = separation_membrane


def list_to_str(x):
    if isinstance(x, list):
        return ", ".join([i for i in x if i])
    return x if x else ""

def safe_get(d, key):
    """Safely get value from dict"""
    if isinstance(d, dict):
        return d.get(key, "")
    return ""


def parse_json(json_path):
    rows = []

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    file_name = data.get("file_name", "")

    for item in data.get("content", []):
        ent = item.get("entities", {})
        perf = ent.get("Performance", {})
        cond = ent.get("Conditions", {})

        row = {
            "file_name": file_name,
            "paragraph_index": item.get("paragraph_index", ""),
            "Membrane_Name": ent.get("Membrane_Name", ""),
            "Membrane_Materials": list_to_str(ent.get("Membrane_Materials", [])),
            "Fillers": list_to_str(ent.get("Fillers", [])),
            "Fill_Ratio": ent.get("Fill_Ratio", ""),
            "Separation_System": ent.get("Separation_System", ""),
            "Separation_Component": list_to_str(ent.get("Separation_Component", [])),
            "Separation_Technology": ent.get("Separation_Technology", ""),
            "Permeance": safe_get(perf, "Permeance"),
            "Flux": safe_get(perf, "Flux"),
            "Selectivity": safe_get(perf, "Selectivity"),
            "Temperature": safe_get(cond, "Temperature"),
            "Pressure": safe_get(cond, "Pressure"),
            "pH": safe_get(cond, "pH"),
            "Concentration": safe_get(cond, "Concentration"),
            "text": item.get("text", ""),
        }

        rows.append(row)

    return rows


def json_to_excel():
    all_rows = []

    for file in os.listdir(JSON_DIR):
        if file.endswith(".json") and file != "processing_summary.json":
            print(f"Processing {file}")
            all_rows.extend(parse_json(os.path.join(JSON_DIR, file)))

    df = pd.DataFrame(all_rows)

    # Sorting
    df = df.sort_values(by=["file_name", "paragraph_index"])

    df.to_excel(OUTPUT_EXCEL, index=False)


if __name__ == "__main__":
    json_to_excel()