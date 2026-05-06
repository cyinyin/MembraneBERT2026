import os
import json
import torch
from unit.path import Args
from datetime import datetime
from docx import Document
from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline


def get_current_timestamp():
    return datetime.now().isoformat()


def extract_paragraphs_from_docx(docx_path):
    doc = Document(docx_path)
    return [p.text.strip() for p in doc.paragraphs if p.text.strip()]


def filter_entities_by_score(entities, min_score=0.3):
    return [e for e in entities if e.get("score", 0) >= min_score]


def smart_join(tokens):
    result = ""
    for tok in tokens:
        if not result:
            result = tok
            continue

        if tok in {".", "%", "-", "/"}:
            result += tok
        elif result[-1] in {".", "-", "/"}:
            result += tok
        elif tok.isdigit() and result[-1].isdigit():
            result += tok
        else:
            result += " " + tok

    return result


def structure_entities(entities):
    data = {
        "Membrane_Name": "",
        "Membrane_Materials": [],
        "Fillers": [],
        "Fill_Ratio": "",
        "Separation_System": "",
        "Separation_Component": [],
        "Separation_Technology": "",
        "Performance": {
            "Flux": "",
            "Permeance": "",
            "Selectivity": ""
        },
        "Conditions": {
            "Temperature": "",
            "Pressure": "",
            "pH": "",
            "Concentration": ""
        }
    }

    buffer = {
        "temperature": [],
        "pressure": [],
        "flux": [],
        "permeance": [],
        "concentration": [],
        "selectivity": []
    }

    for ent in entities:
        label = ent["entity_group"].lower()
        word = ent["word"].replace("##", "").strip()
        if not word:
            continue

        if "membrane_name" in label and not data["Membrane_Name"]:
            data["Membrane_Name"] = word

        elif "membrane_material" in label:
            if word not in data["Membrane_Materials"]:
                data["Membrane_Materials"].append(word)

        elif "fill_material" in label:
            if word not in data["Fillers"]:
                data["Fillers"].append(word)

        elif "fill_ratio" in label:
            data["Fill_Ratio"] += word

        elif "separation_component" in label:
            if word not in data["Separation_Component"]:
                data["Separation_Component"].append(word)

        elif "separation_technology" in label:
            data["Separation_Technology"] = word

        elif "separation_system" in label:
            data["Separation_System"] += word

        elif label.endswith("ph"):
            data["Conditions"]["pH"] = word

        elif "temperature" in label:
            buffer["temperature"].append(word)

        elif "pressure" in label:
            buffer["pressure"].append(word)

        elif "flux" in label:
            buffer["flux"].append(word)

        elif "permeance" in label:
            buffer["permeance"].append(word)

        elif "concentration" in label:
            buffer["concentration"].append(word)

        elif "selectivity" in label:
            buffer["selectivity"].append(word)

    data["Conditions"]["Temperature"] = smart_join(buffer["temperature"])
    data["Conditions"]["Pressure"] = smart_join(buffer["pressure"])
    data["Conditions"]["Concentration"] = smart_join(buffer["concentration"])

    data["Performance"]["Flux"] = smart_join(buffer["flux"])
    data["Performance"]["Permeance"] = smart_join(buffer["permeance"])
    data["Performance"]["Selectivity"] = smart_join(buffer["selectivity"])

    return data


def process_paragraph(text, ner_pipeline, idx, min_score=0.3):
    try:
        entities = ner_pipeline(text)
        entities = filter_entities_by_score(entities, min_score)

        structured = structure_entities(entities)

        return {
            "paragraph_index": idx,
            "text": text,
            "entities": structured
        }
    except Exception as e:
        print(f"Paragraph {idx} failed: {e}")
        return {
            "paragraph_index": idx,
            "text": text,
            "entities": {}
        }


def process_single_file(docx_path, model, tokenizer, output_dir, min_score):
    paragraphs = extract_paragraphs_from_docx(docx_path)

    ner_pipeline_obj = pipeline(
        "ner",
        model=model,
        tokenizer=tokenizer,
        aggregation_strategy="simple",
        device=0 if torch.cuda.is_available() else -1
    )

    results = []
    for idx, para in enumerate(paragraphs):
        results.append(
            process_paragraph(para, ner_pipeline_obj, idx, min_score)
        )

    record = {
        "file_name": os.path.basename(docx_path),
        "timestamp": get_current_timestamp(),
        "content": results
    }

    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(
        output_dir,
        os.path.splitext(os.path.basename(docx_path))[0] + ".json"
    )

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)

    print(f"Saved successfully: {out_path}")


# Batch processing
def batch_process(input_dir, output_dir, model_path, min_score=0.3):
    device = "cuda" if torch.cuda.is_available() else "cpu"

    tokenizer = AutoTokenizer.from_pretrained(
        model_path,
        model_max_length=512,
        truncation=True
    )

    model = AutoModelForTokenClassification.from_pretrained(model_path).to(device)
    model.eval()

    files = [f for f in os.listdir(input_dir) if f.endswith(".docx")]

    for i, fname in enumerate(files, 1):
        print(f"\n[{i}/{len(files)}] Processing: {fname}")
        process_single_file(
            os.path.join(input_dir, fname),
            model,
            tokenizer,
            output_dir,
            min_score
        )


if __name__ == "__main__":
    plain_text = Args().plain_text_path
    result_json = Args().result_json_path
    config = {
        "input_dir": plain_text,
        "output_dir": result_json,
        "model_path": "ILMembraneBERT/",
        "min_score": 0.3
    }

    batch_process(**config)