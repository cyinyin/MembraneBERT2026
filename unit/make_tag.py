import os
import re
from docx import Document


def read_word_file(file_path):
    doc = Document(file_path)
    text = [paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip()]
    return text


def split_text_with_tags(line):
    pattern = r"""
        \d+\.\d+(?:°|◦)                         |  # Numeric value with angle, e.g., 131.7◦
        (?:[A-Za-z]+[·\s/])+[A-Za-z]+(?:[−\-]?\d+|[²³])+(?:[·\s/][A-Za-z]+(?:[−\-]?\d+|[²³])+)* |        \d+\.\d+\s*% 
        \d+\.\d+(?:×10\^[-+]?\d+)?%?        |  # Decimal or scientific notation, with optional percent sign, e.g., 3.14, 3.14×10^-5%
        \d+\.\d+\s*%                                   |  # Integer percent sign, e.g., 98%
        \w+%                                 |  # Word with percent sign, e.g., wt%
        \[.*?\]                        |  # Content inside square brackets as a whole, e.g., [emim] 
        \b(?:\w+(?:[-/]\w+)*)(?:/?)\b        |  # Words connected by hyphens or slashes, e.g., PSF/SAPO-34/
        \w+(?:²|³)?(?:/\w+)*                 |  # Compound units, e.g., cm²/s
        [^\w\s]                              # Punctuation
    """
    words = re.findall(pattern, line, re.VERBOSE)
    return words, ['O'] * len(words)


def write_labeled_to_word(text, tags, output_path):
    doc = Document()
    for i, line in enumerate(text):
        words, _ = split_text_with_tags(line)
        labeled_line = []
        for j, word in enumerate(words):
            labeled_line.append(f"{word}: {tags[i][j]}")  # Add label O after each word
        doc.add_paragraph(' '.join(labeled_line))  # Write the labeled line to a new document
    doc.save(output_path)


# Process all Word files in the directory
def process_all_files(input_dir, output_dir):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    for file_name in os.listdir(input_dir):
        if file_name.endswith(".docx"):
            input_file = os.path.join(input_dir, file_name)
            output_file = os.path.join(output_dir, file_name)

            text = read_word_file(input_file)

            tags = []
            for line in text:
                _, line_tags = split_text_with_tags(line)
                tags.append(line_tags)

            write_labeled_to_word(text, tags, output_file)
            print(f"Processed {file_name}")


input_directory = "E:/remove_gas_article_text"  # Original Word files
output_directory = "E:/remove_gas_article_tag"  # Labeled Word files

process_all_files(input_directory, output_directory)