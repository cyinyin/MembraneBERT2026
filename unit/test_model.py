from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline
import json
import os
from datetime import datetime


def get_current_timestamp():
    return datetime.now().isoformat()


def structure_entities(entities):
    """Organize the entity list output by the NER model into a structured dictionary"""
    data = {}

    for ent in entities:
        ent_type = ent["entity_group"]
        value = ent["word"].replace("##", "").replace(" ", "")

        # Skip non-entity tokens
        if ent_type == "O" or ent_type == "LABEL_0":
            continue

        # Remove B- or I- prefix to get the base entity type
        if ent_type.startswith("B-"):
            base_type = ent_type[2:]
        elif ent_type.startswith("I-"):
            base_type = ent_type[2:]
        else:
            base_type = ent_type

        if base_type not in data:
            data[base_type] = value
        else:
            data[base_type] += f" {value}"

    return data


def generate_full_record(text, structured_data, model_path):
    return {
        "metadata": {
            "timestamp": get_current_timestamp(),
            "model": os.path.basename(model_path),
            "source": "MembraneBERT"
        },
        "original_text": text.strip(),
        "extracted_data": structured_data
    }


model_path = "ILMembraneBERT"
tokenizer = AutoTokenizer.from_pretrained(model_path)
model = AutoModelForTokenClassification.from_pretrained(model_path)
ner_pipeline = pipeline("ner", model=model, tokenizer=tokenizer, aggregation_strategy="simple")

text = """
The TFN membrane was prepared by blending 0.5 wt% graphene oxide into polyamide. 
The membrane exhibited a water flux of 45 L/m2·h and a salt rejection of 98.2% at 25°C and 6 bar. 
The feed solution contained 1000 ppm NaCl, pH 7.0. The separation component was NaCl/water.
"""

# Execute entity recognition
entities = ner_pipeline(text)

# Extract structured information
structured_data = structure_entities(entities)

# Generate full record
full_record = generate_full_record(text, structured_data, model_path)

# Print result
print(json.dumps(full_record, indent=2, ensure_ascii=False))

# Save to file
with open("liquid_separation_record.json", "w", encoding="utf-8") as f:
    json.dump(full_record, f, indent=2, ensure_ascii=False)