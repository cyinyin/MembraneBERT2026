import fitz  # PyMuPDF
import os
import re
from docx import Document
from docx.shared import Pt
from collections import Counter
import threading
from unit.path import Args


# Path configuration
source_folder = Args().pdf_path
output_folder = Args().plain_text_path

# Ensure output folder exists
if not os.path.exists(output_folder):
    os.makedirs(output_folder)

# Get all PDF files
pdf_files = [os.path.join(source_folder, f) for f in os.listdir(source_folder) if f.endswith('.pdf')]


# Timeout exception
class TimeoutException(Exception):
    pass


def timeout_handler():
    raise TimeoutException("File read timeout")


# Extract text from PDF
def extract_text_from_pdf(pdf_path):
    pdf_document = fitz.open(pdf_path)
    text = ""
    for page in pdf_document:
        page_text = page.get_text("text")
        cleaned_text = clean_text(page_text)
        text += cleaned_text + "\n"
    pdf_document.close()
    return text


def clean_scientific_notation(text):
    """
    Fix scientific notation extraction issues, including:
    - Misalignment of standard scientific notation.
    - Missing multiplication signs in consecutive multiplication patterns.
    """
    # Fix standard scientific notation
    pattern_scientific = re.compile(
        r'(\b\d+(\.\d+)?)[\s×x]*(\d+)?[\s×x]*10[\s\^]*([-+]?\d+)', re.IGNORECASE
    )

    def replace_scientific(match):
        """
        Fix scientific notation format.
        """
        base = match.group(1)  # Base part
        multiplier = match.group(3) if match.group(3) else ""  # Possible misaligned part
        exponent = match.group(4)  # Exponent part

        # Fix base and misaligned part
        if multiplier:
            base = f"{base}{multiplier}"

        # Return fixed scientific notation
        return f"{base}×10^{exponent}"

    text = pattern_scientific.sub(replace_scientific, text)

    # Fix multiplication pattern: number space number×10^exponent
    pattern_multiplication = re.compile(
        r'(\b\d+(\.\d+)?)\s+(\d+(\.\d+)?×10\^[-+]?\d+)', re.IGNORECASE
    )

    def replace_multiplication(match):
        """
        Insert missing multiplication sign in consecutive multiplication patterns.
        """
        first_number = match.group(1)  # First number
        second_part = match.group(3)  # Second part (number×10^exponent)
        return f"{first_number}×{second_part}"

    text = pattern_multiplication.sub(replace_multiplication, text)
    return text


def clean_directory_lines(text):
    text = re.sub(r'\.{2,}', '......', text)
    text = re.sub(r'[-–—]{2,}', '......', text)
    text = re.sub(r'\s*\.\s*', '.', text)
    text = re.sub(r'\s*\-\s*', '-', text)
    return text


def normalize_directory_format(text):
    pattern = re.compile(r'(.*?)\s+(\.{3,}|[-—]{3,})\s+(\d+)', re.IGNORECASE)
    return pattern.sub(r'\1 ...... \3', text)


def clean_text(text):
    lines = text.splitlines()
    cleaned_lines = []
    in_table = False
    short_line_count = 0

    for line in lines:
        # Skip empty lines and meaningless separators
        if re.match(r'^\s*[-—+|]*\s*$', line):
            continue
        # Normalize directory line
        line = clean_directory_lines(line)
        line = normalize_directory_format(line)
        # Remove reference format (e.g., [1-3] or (1))
        line = re.sub(r'\[\d+([–-]?\d+)*(\s*,\s*\d+)*\]', '', line)
        line = re.sub(r'\(\d+([–-]?\d+)*\)', '', line)

        # Fix incorrect spaces between numbers
        line = re.sub(r'(\d)\s*\.(\s*\d)', r'\1.\2', line)
        # Fix Celsius format
        line = re.sub(r'1\s*C', '℃', line)
        line = re.sub(r'(\d+)\s*[°]?\s*C', r'\1℃', line)

        # Relax short line handling logic to avoid deleting body text
        if len(line.strip()) < 20:
            short_line_count += 1
        else:
            short_line_count = 0

        if short_line_count >= 3:
            in_table = True

        if in_table and short_line_count == 0:
            in_table = False

        # Only skip actual tables, keep other content
        if not in_table:
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


# Clean headers and footers
def clean_headers_and_footers(text):
    lines = text.splitlines()
    line_counter = Counter(lines)
    cleaned_lines = []
    for line in lines:
        if line_counter[line] > 2 and len(line) < 100:
            continue
        if re.match(r'^\s*(Page\s+\d+|DOI|Copyright|Received|Accepted|Elsevier|Springer)', line, re.IGNORECASE):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


# Clean incompatible characters
def clean_invalid_xml_chars(text):
    return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x84\x86-\x9F]', '', text)


# Set font to Times New Roman
def set_times_new_roman_style(paragraph):
    run = paragraph.add_run()
    font = run.font
    font.name = 'Times New Roman'
    font.size = Pt(12)
    return run


# Split text into paragraphs and add to Word document
def add_text_with_line_breaks(doc, text):
    lines = text.splitlines()
    combined_line = ""
    paragraph = doc.add_paragraph()

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        combined_line += line + " "

        ends_with_punctuation = re.search(r'[.!?]$', line)
        next_line_starts_with_capital = (
            i + 1 < len(lines) and re.match(r'^[A-Z]', lines[i + 1])
        )

        if ends_with_punctuation and next_line_starts_with_capital:
            set_times_new_roman_style(paragraph)
            paragraph.add_run(combined_line.strip())
            paragraph = doc.add_paragraph()
            combined_line = ""

    if combined_line:
        set_times_new_roman_style(paragraph)
        paragraph.add_run(combined_line.strip())


# Remove References section and everything after it
def remove_references(text):
    """
    Remove the References section and all content after it from the text.
    """
    # Match References heading
    ref_pattern = re.compile(r'^\s*References[:\s]*$', re.IGNORECASE)

    # Split text into paragraphs
    paragraphs = text.splitlines()
    remove_from_index = None

    # Search for References backwards
    for i in range(len(paragraphs) - 1, -1, -1):
        if ref_pattern.fullmatch(paragraphs[i].strip()):  # Exact match of References
            remove_from_index = i
            break

    # If References is found, delete from that paragraph to the end
    if remove_from_index is not None:
        print(f"Removing content starting from: {paragraphs[remove_from_index].strip()}")  # Debug info
        return "\n".join(paragraphs[:remove_from_index])

    # If References not found, return original text
    print("No References section found.")  # Debug info
    return text


def remove_acknowledgements(text):
    """
    Remove the Acknowledgements or Acknowledgment section and all content after it from the text.
    """
    # Match Acknowledgements or Acknowledgment heading and following content
    ack_patterns = r'(?i)\bAcknowledgements?\b[:\s]*.*'  # Match heading and following content, case-insensitive

    # Delete from the matched heading to the end of the text
    match = re.search(ack_patterns, text, re.DOTALL)  # Use re.DOTALL to match across newlines

    if match:
        print(f"Removing Acknowledgements starting from: {match.group(0)[:50]}...")
        return text[:match.start()].strip()

    print("No Acknowledgements section found.")
    return text


def remove_contents(text):
    # Pattern 1: Match table of contents entries starting with section numbers, followed by title and page number
    pattern1 = r'(?:\n*\d+\.\s+[^\n]*\s*\.\s*\d+\n?)+'
    # Pattern 2: Match table of contents entries starting with section numbers, followed by title
    pattern2 = r'\n*[^\n]+\.\.\.+(?:\s+\d+\.)?\s*(?:\d+\.)?\n?'
    # Pattern 3: Match a sequence of section numbers, possibly followed by dots and numbers
    pattern3 = r'(?:\d+\.)+(?:\s*\.\s*)+(?:\d+\.)+(?:\s*\d+\.)*'

    # Replace matched table of contents parts using pattern1
    text = re.sub(pattern1, '', text, flags=re.MULTILINE)
    # Replace matched table of contents parts using pattern2
    text = re.sub(pattern2, '', text, flags=re.MULTILINE)
    # Replace matched table of contents parts using pattern3
    text = re.sub(pattern3, '', text, flags=re.MULTILINE)

    return text.strip()


# Remove figure and table captions
def remove_figure_and_table_captions(text):
    text = re.sub(r'^(Figure|Fig\.|Figs\.)\s?\d+.*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'^(Table)\s?\d+.*', '', text, flags=re.IGNORECASE)
    return text


def process_multiple_pdfs(pdf_files, output_folder, timeout_seconds):
    for pdf_file in pdf_files:
        timer = threading.Timer(timeout_seconds, timeout_handler)
        try:
            print(f"Processing: {pdf_file}")
            timer.start()
            text = extract_text_from_pdf(pdf_file)
            if not text.strip():
                print(f"No extractable text found in {pdf_file}")
                continue

            text = clean_headers_and_footers(text)
            text = clean_invalid_xml_chars(text)
            text = clean_scientific_notation(text)
            text = remove_figure_and_table_captions(text)
            text = remove_contents(text)
            text = remove_references(text)
            text = remove_acknowledgements(text)

            doc = Document()
            add_text_with_line_breaks(doc, text)
            output_path = os.path.join(output_folder, os.path.splitext(os.path.basename(pdf_file))[0] + ".docx")
            doc.save(output_path)
            print(f"Saved: {output_path}")

        except TimeoutException:
            print(f"File {pdf_file} read timed out, skipping.")
            continue
        except Exception as e:
            print(f"Error processing file {pdf_file}: {e}")
            continue
        finally:
            timer.cancel()


process_multiple_pdfs(pdf_files, output_folder, timeout_seconds=60)