import os
import re
import random
from collections import defaultdict
from itertools import chain
from transformers import DataCollatorForTokenClassification
from transformers import EarlyStoppingCallback
from collections import defaultdict, Counter
from datasets import Dataset
from seqeval.metrics import classification_report
from sklearn.metrics import precision_score, recall_score, f1_score
import numpy as np
from transformers import AutoTokenizer, AutoModelForTokenClassification, AdamW
from transformers import Trainer, TrainingArguments
from datasets import load_dataset
from torch import nn
import torch
from unit.path import Args

# Set parameters
number_of_labels = 25

directory = Args().dataset_path
# Iterate over all json files in the source folder
data_files_path = [os.path.join(directory, f) for f in os.listdir(directory) if f.endswith('.json')]
dataset = load_dataset('json', data_files=data_files_path)

label_list = [
    'O',
    'B-membrane_name',
    'I-membrane_name',
    'B-membrane_material',
    'I-membrane_material',
    'B-fill_material',
    'I-fill_material',
    'B-fill_ratio',
    'B-separation_component',
    'I-separation_component',
    'B-separation_technology',
    'B-separation_efficiency',
    'B-separation_factor',
    'B-temperature',
    'I-temperature',
    'B-pressure',
    'I-pressure',
    'B-permeance',
    'B-permeance_unit',
    'B-rejection',
    'B-flux',
    'B-flux_unit',
    'B-ph',
    'B-separation_system',
    'B-concentration',
]

label_map = {
    'O': 0,
    'B-membrane_name': 1,
    'I-membrane_name': 2,
    'B-membrane_material': 3,
    'I-membrane_material': 4,
    'B-fill_material': 5,
    'I-fill_material': 6,
    'B-fill_ratio': 7,
    'B-separation_component': 8,
    'I-separation_component': 9,
    'B-separation_technology': 10,
    'B-separation_efficiency': 11,
    'B-separation_factor': 12,
    'B-temperature': 13,
    'I-temperature': 14,
    'B-pressure': 15,
    'I-pressure': 16,
    'B-permeance': 17,
    'B-permeance_unit': 18,
    'B-rejection': 19,
    'B-flux': 20,
    'B-flux_unit': 21,
    'B-ph': 22,
    'B-separation_system': 23,
    'B-concentration': 24,

}
id_to_label = {v: k for k, v in label_map.items()}
label2id = label_map
id2label = {v: k for k, v in label2id.items()}


def extract_membrane_names(dataset):
    def add_name_to_set(name_list, name_set):
        """Add the concatenated membrane name to the set and clear the temporary list"""
        if name_list:
            full_name = " ".join(name_list).strip()
            # If the name contains a soft hyphen, skip it
            if '­' in full_name:
                name_list.clear()
                return
            # Ensure the name is not a single special character
            if not re.fullmatch(r'[%\.,@()/\[\]\-]', full_name):
                name_set.add(full_name)
            name_list.clear()

    membrane_names = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []  # Temporary list for storing the membrane name parts
            for token, label in zip(tokens, labels):
                if label == "B-membrane_name":
                    add_name_to_set(current_name, membrane_names)  # Save the previous membrane name
                    current_name.append(token)
                elif label == "I-membrane_name":
                    current_name.append(token)
                else:
                    add_name_to_set(current_name, membrane_names)  # Save the current membrane name
            add_name_to_set(current_name, membrane_names)  # Save the last membrane name
    return sorted(membrane_names)


# Extract membrane names
membrane_names = extract_membrane_names(dataset)


def save_membrane_names_to_file(membrane_names, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:  # Use utf-8 encoding
        for name in membrane_names:
            file.write(name + "\n")


# Save membrane names to file
membrane_names_filepath = "../data/membrane_names.txt"
save_membrane_names_to_file(membrane_names, membrane_names_filepath)


def extract_Fill_Name(dataset):
    def add_name_to_set(name_list, name_set):
        """Add the concatenated filler material name to the set and clear the temporary list"""
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    membrane_Fill_Name = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []  # Temporary list for storing filler name parts
            for token, label in zip(tokens, labels):
                if label == "B-fill_material":
                    add_name_to_set(current_name, membrane_Fill_Name)  # Save the previous filler name
                    current_name.append(token)
                elif label == "I-fill_material":
                    current_name.append(token)
                else:
                    add_name_to_set(current_name, membrane_Fill_Name)  # Save the current filler name
            add_name_to_set(current_name, membrane_Fill_Name)  # Save the last filler name
    return sorted(membrane_Fill_Name)


Fill_Name = extract_Fill_Name(dataset)


def save_membrane_Fill_Name_to_file(Fill_Name, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:  # Use utf-8 encoding
        for name in Fill_Name:
            file.write(name + "\n")


# Save filler names to file
membrane_Fill_Name_filepath = "../data/membrane_fill_name.txt"
save_membrane_Fill_Name_to_file(Fill_Name, membrane_Fill_Name_filepath)


def extract_Membrane_Material(dataset):
    def add_name_to_set(name_list, name_set):
        """Add the concatenated membrane material name to the set and clear the temporary list"""
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    Membrane_Material = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-membrane_material":
                    add_name_to_set(current_name, Membrane_Material)
                    current_name.append(token)
                elif label == "I-membrane_material":
                    current_name.append(token)
                else:
                    add_name_to_set(current_name, Membrane_Material)
            add_name_to_set(current_name, Membrane_Material)
    return sorted(Membrane_Material)


Membrane_Material = extract_Membrane_Material(dataset)


def save_Membrane_Material_to_file(Membrane_Material, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in Membrane_Material:
            file.write(name + "\n")


Membrane_Material_filepath = "../data/membrane_material.txt"
save_Membrane_Material_to_file(Membrane_Material, Membrane_Material_filepath)


def extract_permeance(dataset):
    def add_name_to_set(name_list, name_set):
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    permeance = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-permeance":
                    add_name_to_set(current_name, permeance)
                    current_name.append(token)

                else:
                    add_name_to_set(current_name, permeance)
            add_name_to_set(current_name, permeance)
    return sorted(permeance)


permeance = extract_permeance(dataset)


def save_permeance_to_file(permeance, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in permeance:
            file.write(name + "\n")


permeance_filepath = "../data/permeance.txt"
save_permeance_to_file(permeance, permeance_filepath)


def extract_fill_ratio(dataset):
    def add_name_to_set(name_list, name_set):
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    fill_ratio = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-fill_ratio":
                    add_name_to_set(current_name, fill_ratio)
                    current_name.append(token)
                else:
                    add_name_to_set(current_name, fill_ratio)
            add_name_to_set(current_name, fill_ratio)
    return sorted(fill_ratio)


fill_ratio = extract_fill_ratio(dataset)


def save_fill_ratio_to_file(fill_ratio, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in fill_ratio:
            file.write(name + "\n")


fill_ratio_filepath = "../data/fill_ratio.txt"
save_fill_ratio_to_file(fill_ratio, fill_ratio_filepath)


def extract_ph(dataset):
    def add_name_to_set(name_list, name_set):
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    ph = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-ph":
                    add_name_to_set(current_name, ph)
                    current_name.append(token)
                else:
                    add_name_to_set(current_name, ph)
            add_name_to_set(current_name, ph)
    return sorted(ph)


ph = extract_ph(dataset)


def save_ph_to_file(ph, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in ph:
            file.write(name + "\n")


ph_filepath = "../data/ph.txt"
save_ph_to_file(ph, ph_filepath)


def extract_pressure(dataset):
    def add_name_to_set(name_list, name_set):
        """Add the concatenated membrane material name to the set and clear the temporary list"""
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    pressure = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-pressure":
                    add_name_to_set(current_name, pressure)
                    current_name.append(token)
                # elif label == "I-pressure":
                #     current_name.append(token)
                else:
                    add_name_to_set(current_name, pressure)
            add_name_to_set(current_name, pressure)
    return sorted(pressure)


pressure = extract_pressure(dataset)


def save_pressure_to_file(pressure, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in pressure:
            file.write(name + "\n")


pressure_filepath = "../data/pressure.txt"
save_pressure_to_file(pressure, pressure_filepath)


def extract_separation_efficiency(dataset):
    def add_name_to_set(name_list, name_set):
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    separation_efficiency = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-separation_efficiency":
                    add_name_to_set(current_name, separation_efficiency)
                    current_name.append(token)
                # elif label == "I-separation_technology":
                #     current_name.append(token)
                else:
                    add_name_to_set(current_name, separation_efficiency)
            add_name_to_set(current_name, separation_efficiency)
    return sorted(separation_efficiency)


separation_efficiency = extract_separation_efficiency(dataset)


def save_separation_efficiency_to_file(separation_efficiency, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in separation_efficiency:
            file.write(name + "\n")


separation_efficiency_filepath = "../data/separation_efficiency.txt"
save_separation_efficiency_to_file(separation_efficiency, separation_efficiency_filepath)


def extract_separation_technology(dataset):
    def add_name_to_set(name_list, name_set):
        if name_list:
            name_set.add(" ".join(name_list))
            name_list.clear()

    membrane_Fill_Name = set()
    for split in ['train', 'test']:
        for example in dataset.get(split, []):
            tokens = example['tokens']
            labels = example['labels']
            current_name = []
            for token, label in zip(tokens, labels):
                if label == "B-separation_technology":
                    add_name_to_set(current_name, membrane_Fill_Name)
                    current_name.append(token)
                # elif label == "I-separation_technology":
                #     current_name.append(token)
                else:
                    add_name_to_set(current_name, membrane_Fill_Name)
            add_name_to_set(current_name, membrane_Fill_Name)
    return sorted(membrane_Fill_Name)


separation_technology = extract_separation_technology(dataset)


def save_separation_technology_to_file(separation_technology, filepath):
    with open(filepath, 'w', encoding='utf-8') as file:
        for name in separation_technology:
            file.write(name + "\n")


separation_technology_filepath = "../data/separation_technology.txt"
save_separation_technology_to_file(separation_technology, separation_technology_filepath)

def load_token_library_from_files(name_file, fill_file, material_file, ph_file, fill_ratio_file, permeance_file, separation_file,
                                  pressure_file):
    """Read Membrane_Name and Fill_Name from files to build token_library"""
    token_library = {
        "membrane_name": [],
        "fill_material": [],
        "membrane_material": [],
        "fill_ratio": [],
        "permeance": [],
        "ph": [],
        "separation_efficiency": [],
        "pressure": [],

    }
    with open(name_file, "r", encoding="utf-8") as f:
        token_library["membrane_Name"] = [line.strip() for line in f if line.strip()]
    with open(fill_file, "r", encoding="utf-8") as f:
        token_library["fill_material"] = [line.strip() for line in f if line.strip()]
    with open(material_file, "r", encoding="utf-8") as f:
        token_library["membrane_material"] = [line.strip() for line in f if line.strip()]
    with open(fill_ratio_file, "r", encoding="utf-8") as f:
        token_library["fill_ratio"] = [line.strip() for line in f if line.strip()]
    with open(permeance_file, "r", encoding="utf-8") as f:
        token_library["permeance"] = [line.strip() for line in f if line.strip()]

    with open(ph_file, "r", encoding="utf-8") as f:
        token_library["ph"] = [line.strip() for line in f if line.strip()]
    with open(separation_file, "r", encoding="utf-8") as f:
        token_library["separation_efficiency"] = [line.strip() for line in f if line.strip()]
    with open(pressure_file, "r", encoding="utf-8") as f:
        token_library["pressure"] = [line.strip() for line in f if line.strip()]
    return token_library


def extract_entities(tokens, labels):
    """Extract entity spans with BIO labels, returning [(start_idx, end_idx, label_type)]"""
    spans = []
    i = 0
    while i < len(labels):
        if labels[i].startswith("B-"):
            label_type = labels[i][2:]
            start = i
            i += 1
            while i < len(labels) and labels[i] == f"I-{label_type}":
                i += 1
            spans.append((start, i, label_type))
        else:
            i += 1
    return spans


def span_replace_augment(tokens, labels, token_library, disturb_labels, replace_labels, symbols,
                         augmentation_ratio=0.3):
    """Entity replacement + symbol perturbation"""
    spans = []
    i = 0
    while i < len(labels):
        if labels[i].startswith("B-"):
            j = i + 1
            while j < len(labels) and labels[j].startswith("I-"):
                j += 1
            spans.append((i, j, labels[i][2:]))
            i = j
        else:
            i += 1

    new_tokens = tokens[:]
    new_labels = labels[:]
    offset = 0

    for start, end, label_type in spans:
        real_start = start + offset
        real_end = end + offset

        if "B-" + label_type in replace_labels and random.random() < augmentation_ratio:
            choices = token_library.get(label_type, [])
            if not choices:
                continue

            replacement = random.choice(choices)
            replacement_tokens = replacement.split() if isinstance(replacement, str) else list(replacement)

            if label_type in ["permeance", "pressure", "flux"] and len(replacement_tokens) > 1:
                replacement_tokens = replacement_tokens[:1]

            new_tokens[real_start:real_end] = replacement_tokens

            new_labels[real_start:real_end] = ["B-" + label_type] + ["I-" + label_type] * (len(replacement_tokens) - 1)
            offset += len(replacement_tokens) - (end - start)

    return new_tokens, new_labels


def augment_data(
        dataset,
        token_library,
        target_labels_to_augment=("B-ph", "B-fill_ratio", "B-permeance", "B-pressure", "B-separation_efficiency"),
        disturb_labels=(
        "B-membrane_name", "I-membrane_name", "B-fill_material", "I-fill_material", "B-membrane_material",
        "I-membrane_material"),
        symbols=None,
        seed=42
):
    if symbols is None:
        symbols = ["-", "/", "@", "(", ")", "[", "]"]
    random.seed(seed)

    aug_tokens, aug_labels = [], []

    from collections import Counter
    label_counts = Counter()
    for example in dataset:
        label_counts.update(example["labels"])

    for example in dataset:
        tokens = example["tokens"]
        labels = example["labels"]

        aug_tokens.append(tokens)
        aug_labels.append(labels)

        sample_label_set = set(labels)
        has_target = any(label in target_labels_to_augment for label in sample_label_set)

        if has_target:
            max_target_count = 400
            copy_times = 1

            for lbl in target_labels_to_augment:
                if lbl in sample_label_set:
                    current_count = label_counts[lbl]
                    dynamic_times = max(1, min(50, int(max_target_count / (current_count + 1e-5))))
                    copy_times = max(copy_times, dynamic_times)

            for _ in range(copy_times):
                new_tokens, new_labels = span_replace_augment(
                    tokens=tokens,
                    labels=labels,
                    token_library=token_library,
                    disturb_labels=disturb_labels,
                    replace_labels=target_labels_to_augment,
                    symbols=symbols,
                    augmentation_ratio=0.8
                )
                aug_tokens.append(new_tokens)
                aug_labels.append(new_labels)

    return Dataset.from_dict({"tokens": aug_tokens, "labels": aug_labels})


b_to_i_map = {}
for lab, idx in label_map.items():
    if lab.startswith("B-"):
        i_lab = "I-" + lab[2:]
        if i_lab in label_map:
            b_to_i_map[idx] = label_map[i_lab]


def tokenize_and_align_labels(examples):
    tokenized_inputs = tokenizer(
        examples["tokens"],
        truncation=True,
        padding=True,
        is_split_into_words=True,
        max_length=512
    )

    all_labels = []

    for i, labels in enumerate(examples["labels"]):
        word_ids = tokenized_inputs.word_ids(batch_index=i)

        numeric_labels = [label_map.get(lab, -100) for lab in labels]

        aligned = []
        prev_word_id = None

        for word_id in word_ids:
            if word_id is None:
                aligned.append(-100)
                continue

            if word_id != prev_word_id:
                # Main token: directly take the corresponding label
                lab_id = numeric_labels[word_id]
                aligned.append(lab_id)

            else:
                # Subtoken: automatically B -> I
                lab_id = numeric_labels[word_id]
                if lab_id in b_to_i_map:
                    aligned.append(b_to_i_map[lab_id])
                else:
                    aligned.append(lab_id)

            prev_word_id = word_id

        all_labels.append(aligned)

    tokenized_inputs["labels"] = all_labels
    return tokenized_inputs


def enforce_bio_constraints(tokens, labels):
    corrected_labels = []
    prev_label = "O"
    for token, label in zip(tokens, labels):
        if label.startswith("I-") and not (prev_label.startswith("B-") or prev_label.startswith("I-")):
            corrected_labels.append(label.replace("I-", "B-"))
        else:
            corrected_labels.append(label)
        prev_label = corrected_labels[-1]
    return corrected_labels


def make_model_contiguous(model):
    for param in model.parameters():
        if not param.is_contiguous():
            param.data = param.data.contiguous()


def compute_metrics(p):
    predictions, labels = p
    predictions = predictions.argmax(-1)

    true_preds = []
    true_labels = []

    for pred, label in zip(predictions, labels):
        for p_i, l_i in zip(pred, label):
            if l_i != -100:
                true_preds.append(p_i)
                true_labels.append(l_i)

    return {
        "eval_f1": f1_score(true_labels, true_preds, average="macro"),
        "eval_precision": precision_score(true_labels, true_preds, average="macro"),
        "eval_recall": recall_score(true_labels, true_preds, average="macro")
    }


# Load model and tokenizer
model_name = "../matscibert"

tokenizer = AutoTokenizer.from_pretrained(model_name)

# # # Add membrane domain vocabulary to BERT tokenizer
tokenizer.add_tokens(membrane_names)
tokenizer.add_tokens(Fill_Name)
tokenizer.add_tokens(Membrane_Material)
tokenizer.add_tokens(separation_technology)
##########################
extra_tokens = [
    "l/m2hbar", "lm−2h−1bar−1", "lm-2h-1bar-1", "lm2h1bar1",
    "l·m-2·h-1·bar-1", "l∙m-2∙h-1∙bar−1", "l.m-2.h-1.mpa-1",
    "l/m2·h·bar", "lm−2h−1bar−1", "lm-2h-1bar−1", "lh-1m-2bar-1",
    "mol/(m2·s·pa)", "lm2h1bar1", "l/m2.h.bar",
    "lm-1h-1bar-1", "lm-1h-1bar-1", "kg/m2hmpa", "mpa1",
    "atm-1", "bar-1", "bar1", "wt_percent", "mol_percent", "%", "mass_percent", "vol_percent"
]

tokenizer.add_tokens(extra_tokens)


class CustomTrainerWithMixedLoss(Trainer):
    def __init__(
            self,
            *args,
            class_weights=None,
            gamma=2.0,
            loss_alpha=None,
            mix_ratio=0.5,
            **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.class_weights = class_weights
        self.gamma = gamma
        self.loss_alpha = loss_alpha if loss_alpha is not None else class_weights
        self.mix_ratio = mix_ratio

    def focal_loss(self, logits, labels):
        device = logits.device
        num_labels = logits.size(-1)

        logits_flat = logits.view(-1, num_labels)
        labels_flat = labels.view(-1)

        labels_flat_masked = labels_flat.clone()
        labels_flat_masked[labels_flat_masked == -100] = 0

        log_probs = nn.functional.log_softmax(logits_flat, dim=-1)
        probs = torch.exp(log_probs)

        labels_one_hot = torch.zeros_like(log_probs).to(device)
        labels_one_hot.scatter_(1, labels_flat_masked.unsqueeze(1), 1)

        pt = (probs * labels_one_hot).sum(dim=1)
        log_pt = (log_probs * labels_one_hot).sum(dim=1)

        if self.loss_alpha is not None:
            alpha = self.loss_alpha.to(device)
            at = (alpha * labels_one_hot).sum(dim=1)
        else:
            at = torch.ones_like(pt)

        loss = -at * ((1 - pt) ** self.gamma) * log_pt

        ignore_mask = labels_flat == -100
        loss = loss.masked_fill(ignore_mask, 0.0)

        valid_count = (~ignore_mask).sum()
        return loss.sum() / valid_count.clamp(min=1)

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        logits = outputs.logits

        # Standard cross-entropy loss
        ce_loss_fct = nn.CrossEntropyLoss(weight=self.class_weights, ignore_index=-100)
        ce_loss = ce_loss_fct(logits.view(-1, self.model.config.num_labels), labels.view(-1))

        # Focal Loss
        focal_loss = self.focal_loss(logits, labels)

        # Weighted combination
        total_loss = self.mix_ratio * focal_loss + (1 - self.mix_ratio) * ce_loss

        return (total_loss, outputs) if return_outputs else total_loss


def train_model(tokenized_dataset, model, tokenizer, fold, class_weights):
    from transformers import Trainer, TrainingArguments

    training_args = TrainingArguments(
        output_dir=f"MembraneBERT/fold_{fold}",
        num_train_epochs=5,
        per_device_train_batch_size=8,
        per_device_eval_batch_size=8,
        weight_decay=0.05,
        logging_dir=f"./logs/fold_{fold}",

        # Training loss: log every 10 steps
        logging_strategy="steps",
        logging_steps=10,

        # Evaluation loss: compute each epoch
        evaluation_strategy="epoch",
        report_to="none",
        save_strategy="epoch",
        save_total_limit=1,
        label_smoothing_factor=0.05,
        learning_rate=3e-5,
        # Learning rate decay
        lr_scheduler_type="cosine",
        warmup_ratio=0.1,
        load_best_model_at_end=True,
        metric_for_best_model="eval_f1",
        greater_is_better=True,
    )

    data_collator = DataCollatorForTokenClassification(tokenizer)
    # Initialize Trainer
    trainer = CustomTrainerWithMixedLoss(
        model=model,
        args=training_args,
        train_dataset=tokenized_dataset['train'],
        eval_dataset=tokenized_dataset['test'],
        data_collator=data_collator,
        tokenizer=tokenizer,
        class_weights=class_weights,
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
        gamma=2.0,
        loss_alpha=class_weights,
        mix_ratio=0.5
    )

    # Train model
    trainer.train()
    trainer.save_model(f"./ILMembraneBERT/")
    predictions, labels, metrics = trainer.predict(tokenized_dataset['test'])
    true_labels_list = []
    pred_labels_list = []
    token_list = []

    predictions = np.argmax(predictions, axis=2)

    for i in range(len(predictions)):
        input_tokens = tokenized_dataset['test'][i]['tokens']

        true_labels = [id_to_label[label] for label in labels[i] if label != -100]
        raw_pred_labels = [id_to_label[pred] for pred, label in zip(predictions[i], labels[i]) if label != -100]
        masked_tokens = [token for token, label in zip(input_tokens, labels[i]) if label != -100]

        if len(true_labels) == len(raw_pred_labels) and len(true_labels) > 0:
            true_labels_list.append(true_labels)
            pred_labels_list.append(raw_pred_labels)
            token_list.append(masked_tokens)

    if true_labels_list and pred_labels_list:
        print(classification_report(true_labels_list, pred_labels_list))
    test_report = classification_report(true_labels_list, pred_labels_list, output_dict=True)
    f1_val = test_report['micro avg']['f1-score'] if 'micro avg' in test_report else 0.0

    print("f1_val")
    print(f1_val)
    return f1_val


def split_dataset(
        dataset,
        label_list,
        ph_label="B-ph",
        val_ratio=0.2,
        ph_in_val=10,
        seed=42
):
    """
    dataset: HuggingFace Dataset or list, each sample contains "labels"
    label_list: all label list (for coverage check)
    """

    random.seed(seed)
    total_size = len(dataset)
    val_size = int(total_size * val_ratio)  # Target validation set size

    label_to_samples = defaultdict(set)

    for idx, sample in enumerate(dataset):
        for lbl in set(sample["labels"]):  # Count after deduplication
            if lbl in label_list:
                label_to_samples[lbl].add(idx)

    # Ensure each label has at least one sample
    for lbl in label_list:
        if len(label_to_samples[lbl]) == 0:
            raise ValueError(f"Label {lbl} has no samples in the dataset, coverage cannot be guaranteed.")

    val_indices = set()

    for lbl in label_list:
        candidates = list(label_to_samples[lbl])
        chosen = random.choice(candidates)
        val_indices.add(chosen)

    ph_samples = list(label_to_samples[ph_label])
    random.shuffle(ph_samples)

    already_ph = len([i for i in val_indices if i in ph_samples])
    need_more = ph_in_val - already_ph

    if need_more < 0:
        need_more = 0

    if len(ph_samples) < ph_in_val:
        raise ValueError(f"The dataset only has {len(ph_samples)} ph label samples, less than 10")

    for idx in ph_samples:
        if need_more == 0:
            break
        if idx not in val_indices:
            val_indices.add(idx)
            need_more -= 1

    all_indices = set(range(total_size))
    remaining_pool = list(all_indices - val_indices)
    random.shuffle(remaining_pool)

    still_need = val_size - len(val_indices)

    if still_need > 0:
        val_indices.update(remaining_pool[:still_need])

    train_indices = sorted(list(all_indices - val_indices))
    val_indices = sorted(list(val_indices))
    assert len(set(train_indices) & set(val_indices)) == 0, "Training and validation sets overlap!"
    assert len(val_indices) <= val_size + 1, "Validation set size exceeds expectation too much"
    assert len([i for i in val_indices if i in ph_samples]) >= ph_in_val, \
        "Number of ph samples in validation set is not 10"

    for lbl in label_list:
        appear = False
        for idx in val_indices:
            if lbl in dataset[idx]["labels"]:
                appear = True
                break
        assert appear, f"Validation set does not contain label {lbl}"

    return train_indices, val_indices


if 'train' in dataset:
    all_data = dataset['train']
    if isinstance(all_data, list):
        train_data = Dataset.from_dict(all_data)

    all_labels = list(chain.from_iterable(example['labels'] for example in all_data))
    unique_labels = sorted(set(label for label in all_labels if label != -100))

    label2id = label_map
    id2label = {v: k for k, v in label2id.items()}
    number_of_labels = len(label2id)


    train_idx, val_idx = split_dataset(
        all_data,
        label_list=label_list,
        ph_label="B-ph",
        val_ratio=0.2,
        ph_in_val=10,
        seed=42
    )

    train_fold = all_data.select(train_idx)
    val_fold = all_data.select(val_idx)

    # Data augmentation
    token_library = load_token_library_from_files("../data/membrane_names.txt",
                                                  "../data/membrane_fill_name.txt",
                                                  "../data/membrane_material.txt", "../data/ph.txt",
                                                  "../data/fill_ratio.txt",
                                                  "../data/permeance.txt",
                                                  "../data/separation_efficiency.txt",
                                                  "../data/pressure.txt")

    tokenized_train = augment_data(
        dataset=train_fold,
        token_library=token_library,
        target_labels_to_augment=("B-ph", "B-fill_ratio", "B-permeance", "B-pressure", "B-separation_efficiency", "B-separation_technology"),
        disturb_labels=("B-membrane_name", "B-fill_material", "B-membrane_material")
    )
    tokenized_test = val_fold
    tokenized_train = tokenized_train.map(tokenize_and_align_labels, batched=True)
    tokenized_test = tokenized_test.map(tokenize_and_align_labels, batched=True)

    tokenized_dataset = {
        'train': tokenized_train,
        'test': tokenized_test
    }

    ignore_index = -100
    min_weight = 0.2
    max_weight = 3.0
    o_weight = 0.1  # Weight for O class

    all_labels = []
    for example in tokenized_dataset["train"]:
        labels = example["labels"]
        all_labels.extend([label for label in labels if label != ignore_index])

    label_counts = Counter(all_labels)

    label_count_list = [label_counts.get(i, 1) for i in range(len(label2id))]
    counts_tensor = torch.tensor(label_count_list, dtype=torch.float)

    weights = 1.0 / counts_tensor
    weights = weights / weights.sum() * len(weights)
    weights = torch.clamp(weights, min=min_weight, max=max_weight)
    boost_factor = 1.5

    for label_name in ['B-membrane_name', 'I-membrane_name']:
        idx = label2id.get(label_name)
        if idx is not None:
            weights[idx] = min(weights[idx] * boost_factor, max_weight)
    for label_name in ['B-fill_ratio']:
        idx = label2id.get(label_name)
        if idx is not None:
            weights[idx] = min(weights[idx] * boost_factor, max_weight)
    o_index = label2id.get('O', None)
    if o_index is not None:
        weights[o_index] = o_weight
    for label_name in ['B-membrane_material', 'I-membrane_material']:
        idx = label2id.get(label_name)
        if idx is not None:
            weights[idx] = min(weights[idx] * boost_factor, max_weight)
    for label_name in ['B-fill_material', 'I-fill_material']:
        idx = label2id.get(label_name)
        if idx is not None:
            weights[idx] = min(weights[idx] * boost_factor, max_weight)
    for label_name in ['B-separation_efficiency']:
        idx = label2id.get(label_name)
        if idx is not None:
            weights[idx] = min(weights[idx] * boost_factor, max_weight)
    class_weights = weights

    model = AutoModelForTokenClassification.from_pretrained(
        model_name,
        num_labels=len(label2id),
        id2label=id2label,
        label2id=label2id
    )
    old_vocab_size = model.get_input_embeddings().weight.shape[0]
    model.config.label2id = label2id
    model.config.id2label = id2label
    model.config.num_labels = len(label2id)
    model.resize_token_embeddings(len(tokenizer))

    train_model(tokenized_dataset, model, tokenizer, fold=0, class_weights=class_weights)

else:
    raise ValueError("Training dataset not found!")