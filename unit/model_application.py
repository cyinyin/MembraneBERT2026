
import os
import re
import torch
import pandas as pd

from datetime import datetime
from docx import Document

from unit.path import Args

from transformers import (
    AutoTokenizer,
    AutoModelForTokenClassification,
    pipeline
)


# ============================================================
# 1. Configuration
# ============================================================

MODEL_PATH = "ILMembraneBERT/"

MIN_SCORE = 0.3

MAX_LENGTH = 512


# ============================================================
# 2. Excel output columns
# ============================================================

EXCEL_COLUMNS = [

    "File_Name",
    "Paragraph_Index",
    "Text",

    # Membrane information
    "Membrane_Name",
    "Membrane_Materials",
    "Fillers",
    "Fill_Ratio",

    # Separation information
    "Separation_System",
    "Separation_Component",
    "Separation_Technology",

    # Performance indicators
    "Flux",
    "Permeance",
    "Rejection",
    "Separation_Factor",
    "Separation_Efficiency",

    # Operating conditions
    "Temperature",
    "Pressure",
    "pH",
    "Concentration",

    # Extraction information
    "Extraction_Time"

]


# ============================================================
# 3. Basic functions
# ============================================================

def get_current_timestamp():

    return datetime.now().isoformat(
        timespec="seconds"
    )


def extract_paragraphs_from_docx(docx_path):

    """
    Extract non-empty paragraphs from DOCX.
    """

    doc = Document(docx_path)

    paragraphs = [

        p.text.strip()

        for p in doc.paragraphs

        if p.text.strip()

    ]

    return paragraphs


def filter_entities_by_score(
    entities,
    min_score=0.3
):

    """
    Filter entities according to confidence scores.
    """

    return [

        e for e in entities

        if e.get("score", 0) >= min_score

    ]


# ============================================================
# 4. Entity text reconstruction
# ============================================================

def smart_join(tokens):

    """
    Reconstruct entity text from token fragments.

    Examples:
        ['98', '.', '5', '%'] -> '98.5%'
        ['10', 'bar'] -> '10 bar'
        ['m', '/', 'h'] -> 'm/h'
        ['25', '°', 'C'] -> '25 °C'
    """

    if not tokens:

        return ""

    result = ""

    no_space_before = {

        ".", ",", "%", "-", "/", ")", "]",
        ";", ":", "°"

    }

    no_space_after = {

        ".", "-", "/", "(", "["

    }

    for token in tokens:

        token = token.strip()

        if not token:

            continue

        if not result:

            result = token

            continue

        if token in no_space_before:

            result += token

        elif result[-1] in no_space_after:

            result += token

        elif token.isdigit() and result[-1].isdigit():

            result += token

        else:

            result += " " + token

    return result


# ============================================================
# 5. Structured entity extraction
# ============================================================

def structure_entities(entities):

    """
    Convert NER entities into structured membrane data.
    """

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

            "Rejection": "",

            "Separation_Factor": "",

            "Separation_Efficiency": ""

        },

        "Conditions": {

            "Temperature": "",

            "Pressure": "",

            "pH": "",

            "Concentration": ""

        }

    }

    # Temporary buffers
    buffer = {

        "fill_ratio": [],

        "separation_system": [],

        "temperature": [],

        "pressure": [],

        "ph": [],

        "concentration": [],

        "flux": [],

        "permeance": [],

        "rejection": [],

        "separation_factor": [],

        "separation_efficiency": []

    }

    for ent in entities:

        label = ent.get(
            "entity_group", ""
        ).lower().strip()

        word = ent.get(
            "word", ""
        ).strip()

        # Remove WordPiece continuation marker
        word = word.replace("##", "")

        if not word:

            continue

        # ----------------------------------------------------
        # Membrane information
        # ----------------------------------------------------

        if "membrane_name" in label:

            if not data["Membrane_Name"]:

                data["Membrane_Name"] = word

        elif "membrane_material" in label:

            if word not in data["Membrane_Materials"]:

                data["Membrane_Materials"].append(word)

        elif "fill_material" in label:

            if word not in data["Fillers"]:

                data["Fillers"].append(word)

        elif "fill_ratio" in label:

            buffer["fill_ratio"].append(word)

        # ----------------------------------------------------
        # Separation information
        # ----------------------------------------------------

        elif "separation_component" in label:

            if word not in data["Separation_Component"]:

                data["Separation_Component"].append(word)

        elif "separation_technology" in label:

            if not data["Separation_Technology"]:

                data["Separation_Technology"] = word

            else:

                data["Separation_Technology"] += " " + word

        elif "separation_system" in label:

            buffer["separation_system"].append(word)

        # ----------------------------------------------------
        # Operating conditions
        # ----------------------------------------------------

        elif label in {"ph", "b-ph", "i-ph"} or label.endswith("_ph"):

            buffer["ph"].append(word)

        elif "temperature" in label:

            buffer["temperature"].append(word)

        elif "pressure" in label:

            buffer["pressure"].append(word)

        elif "concentration" in label:

            buffer["concentration"].append(word)

        # ----------------------------------------------------
        # Performance indicators
        # ----------------------------------------------------

        elif "separation_efficiency" in label:

            buffer["separation_efficiency"].append(word)

        elif "separation_factor" in label:

            buffer["separation_factor"].append(word)

        elif "rejection" in label:

            buffer["rejection"].append(word)

        elif "permeance" in label:

            buffer["permeance"].append(word)

        elif "flux" in label:

            buffer["flux"].append(word)

    # --------------------------------------------------------
    # Reconstruct multi-token entities
    # --------------------------------------------------------

    data["Fill_Ratio"] = smart_join(
        buffer["fill_ratio"]
    )

    data["Separation_System"] = smart_join(
        buffer["separation_system"]
    )

    data["Conditions"]["Temperature"] = smart_join(
        buffer["temperature"]
    )

    data["Conditions"]["Pressure"] = smart_join(
        buffer["pressure"]
    )

    data["Conditions"]["pH"] = smart_join(
        buffer["ph"]
    )

    data["Conditions"]["Concentration"] = smart_join(
        buffer["concentration"]
    )

    data["Performance"]["Flux"] = smart_join(
        buffer["flux"]
    )

    data["Performance"]["Permeance"] = smart_join(
        buffer["permeance"]
    )

    data["Performance"]["Rejection"] = smart_join(
        buffer["rejection"]
    )

    data["Performance"]["Separation_Factor"] = smart_join(
        buffer["separation_factor"]
    )

    data["Performance"]["Separation_Efficiency"] = smart_join(
        buffer["separation_efficiency"]
    )

    return data


# ============================================================
# 6. Process one paragraph
# ============================================================

def process_paragraph(
    text,
    ner_pipeline,
    idx,
    min_score=0.3
):

    try:

        entities = ner_pipeline(text)

        entities = filter_entities_by_score(
            entities,
            min_score
        )

        structured = structure_entities(
            entities
        )

        return {

            "paragraph_index": idx,

            "text": text,

            "entities": structured

        }

    except Exception as e:

        print(
            f"Paragraph {idx} failed: {e}"
        )

        return {

            "paragraph_index": idx,

            "text": text,

            "entities": {}

        }


# ============================================================
# 7. Convert paragraph results to Excel rows
# ============================================================

def convert_to_excel_row(
    file_name,
    paragraph_result
):

    entities = paragraph_result.get(
        "entities", {}
    )

    performance = entities.get(
        "Performance", {}
    )

    conditions = entities.get(
        "Conditions", {}
    )

    row = {

        "File_Name":
            file_name,

        "Paragraph_Index":
            paragraph_result.get(
                "paragraph_index", ""
            ),

        "Text":
            paragraph_result.get(
                "text", ""
            ),

        # Membrane information
        "Membrane_Name":
            entities.get(
                "Membrane_Name", ""
            ),

        "Membrane_Materials":
            "; ".join(
                entities.get(
                    "Membrane_Materials", []
                )
            ),

        "Fillers":
            "; ".join(
                entities.get(
                    "Fillers", []
                )
            ),

        "Fill_Ratio":
            entities.get(
                "Fill_Ratio", ""
            ),

        # Separation information
        "Separation_System":
            entities.get(
                "Separation_System", ""
            ),

        "Separation_Component":
            "; ".join(
                entities.get(
                    "Separation_Component", []
                )
            ),

        "Separation_Technology":
            entities.get(
                "Separation_Technology", ""
            ),

        # Performance
        "Flux":
            performance.get(
                "Flux", ""
            ),

        "Permeance":
            performance.get(
                "Permeance", ""
            ),

        "Rejection":
            performance.get(
                "Rejection", ""
            ),

        "Separation_Factor":
            performance.get(
                "Separation_Factor", ""
            ),

        "Separation_Efficiency":
            performance.get(
                "Separation_Efficiency", ""
            ),

        # Operating conditions
        "Temperature":
            conditions.get(
                "Temperature", ""
            ),

        "Pressure":
            conditions.get(
                "Pressure", ""
            ),

        "pH":
            conditions.get(
                "pH", ""
            ),

        "Concentration":
            conditions.get(
                "Concentration", ""
            ),

        # Extraction information
        "Extraction_Time":
            get_current_timestamp()

    }

    return row


# ============================================================
# 8. Process one DOCX file
# ============================================================

def process_single_file(
    docx_path,
    ner_pipeline,
    min_score=0.3
):

    paragraphs = extract_paragraphs_from_docx(
        docx_path
    )

    results = []

    file_name = os.path.basename(
        docx_path
    )

    for idx, para in enumerate(paragraphs):

        paragraph_result = process_paragraph(

            para,

            ner_pipeline,

            idx,

            min_score

        )

        row = convert_to_excel_row(

            file_name,

            paragraph_result

        )

        results.append(row)

    return results


# ============================================================
# 9. Batch processing and Excel export
# ============================================================

def batch_process(
    input_dir,
    output_excel,
    model_path,
    min_score=0.3
):

    if not os.path.isdir(input_dir):

        raise FileNotFoundError(
            f"Input directory does not exist: {input_dir}"
        )

    if not os.path.isdir(model_path):

        raise FileNotFoundError(
            f"Model directory does not exist: {model_path}"
        )

    # --------------------------------------------------------
    # Device configuration
    # --------------------------------------------------------

    device = (
        "cuda"
        if torch.cuda.is_available()
        else "cpu"
    )

    device_id = (
        0
        if torch.cuda.is_available()
        else -1
    )

    print("=" * 60)

    print("MembraneBERT Batch Extraction")

    print(f"Device: {device}")

    print(f"Model: {model_path}")

    print(f"Confidence threshold: {min_score}")

    print("=" * 60)

    # --------------------------------------------------------
    # Load tokenizer
    # --------------------------------------------------------

    tokenizer = AutoTokenizer.from_pretrained(

        model_path,

        model_max_length=MAX_LENGTH

    )

    # --------------------------------------------------------
    # Load model
    # --------------------------------------------------------

    model = AutoModelForTokenClassification.from_pretrained(
        model_path
    ).to(device)

    model.eval()

    # --------------------------------------------------------
    # Initialize NER pipeline once
    # --------------------------------------------------------

    ner_pipeline_obj = pipeline(

        "ner",

        model=model,

        tokenizer=tokenizer,

        aggregation_strategy="simple",

        device=device_id

    )

    # --------------------------------------------------------
    # Find DOCX files
    # --------------------------------------------------------

    files = sorted([

        f for f in os.listdir(input_dir)

        if f.lower().endswith(".docx")

        and not f.startswith("~$")

    ])

    if not files:

        print("No DOCX files found.")

        return

    all_rows = []

    success_count = 0

    failed_count = 0

    # --------------------------------------------------------
    # Process documents
    # --------------------------------------------------------

    for i, fname in enumerate(files, 1):

        print(
            f"\n[{i}/{len(files)}] Processing: {fname}"
        )

        docx_path = os.path.join(
            input_dir,
            fname
        )

        try:

            rows = process_single_file(

                docx_path,

                ner_pipeline_obj,

                min_score

            )

            all_rows.extend(rows)

            success_count += 1

            print(
                f"Extracted paragraphs: {len(rows)}"
            )

        except Exception as e:

            print(
                f"Failed to process {fname}: {e}"
            )

            failed_count += 1

    # --------------------------------------------------------
    # Export Excel
    # --------------------------------------------------------

    df = pd.DataFrame(

        all_rows,

        columns=EXCEL_COLUMNS

    )

    output_excel = os.path.abspath(
        output_excel
    )

    output_dir = os.path.dirname(
        output_excel
    )

    os.makedirs(
        output_dir,
        exist_ok=True
    )

    df.to_excel(

        output_excel,

        index=False,

        engine="openpyxl"

    )

    # --------------------------------------------------------
    # Final statistics
    # --------------------------------------------------------

    print("\n" + "=" * 60)

    print("Batch processing completed.")

    print(f"Total DOCX files: {len(files)}")

    print(f"Successfully processed: {success_count}")

    print(f"Failed files: {failed_count}")

    print(f"Total paragraphs: {len(df)}")

    print(f"Excel output: {output_excel}")

    print("=" * 60)


# ============================================================
# 10. Main
# ============================================================

if __name__ == "__main__":

    plain_text = Args().plain_text_path

    result_dir = Args().result_json_path

    config = {

        "input_dir": plain_text,

        "output_excel": os.path.join(
            result_dir,
            "Membrane_Extraction_Results.xlsx"
        ),

        "model_path": MODEL_PATH,

        "min_score": MIN_SCORE

    }

    batch_process(**config)
