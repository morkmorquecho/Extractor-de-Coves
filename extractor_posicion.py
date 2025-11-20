import re
import pdfplumber


def get_words():
    pdf_path = r"pdfs/cove.pdf" 
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        return page.extract_words() 

def filter_by_y(words, y_min, y_max):
    return [w for w in words if y_min <= w["top"] <= y_max]

SECTORES = {
    "header":      (0, 75),
    "importador":  (75, 150),
    "proveedor":   (150, 190),
    "factura":     (170, 210),
    "items":       (210, 350),
}


def get_patente_aduana(words):
    text = " ".join(w["text"] for w in words)
    m = re.search(r"Pat:\s*(\d+)\s*Adu:\s*(\d+)", text)
    return m.groups() if m else (None, None)

def get_referencia(words):
    text = " ".join(w["text"] for w in words)
    m = re.search(r"\b([A-Z0-9/]+)\b\s*Referencia", text)
    return m.group(1) if m else None

def get_factura(words):
    text = " ".join(w["text"] for w in words)
    m = re.search(r"[A-Z]{2,}[A-Z0-9]*\d{6}[-A-Z0-9]*", text)
    return m.group(0) if m else None

def get_items(words):
    lines = {}
    for w in words:
        y = round(w["top"], -1)   # agrupa por Y cercano
        lines.setdefault(y, []).append(w["text"])

    items = []
    for y in sorted(lines.keys()):
        line = " ".join(lines[y])
        if re.match(r"^\d+\s", line):
            items.append(line)

    return items


def parse_cove_positional():
    words = get_words()

    data = {}

    # sectores
    header      = filter_by_y(words, *SECTORES["header"])
    importador  = filter_by_y(words, *SECTORES["importador"])
    proveedor   = filter_by_y(words, *SECTORES["proveedor"])
    factura_sec = filter_by_y(words, *SECTORES["factura"])
    items_sec   = filter_by_y(words, *SECTORES["items"])



    # extractores
    data["patente"], data["aduana"] = get_patente_aduana(header)
    data["referencia"] = get_referencia(importador)
    data["factura"] = get_factura(factura_sec)
    data["items"] = get_items(items_sec)

    print(data)
    return data

def show_coords(path):
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        words = page.extract_words()   # cada palabra con coords
        
        for w in words:
            print(f"{w['text']}: x0={w['x0']}, top={w['top']}")


if __name__ == "__main__":
    result = parse_cove_positional()
    # print("Estos son los resultados: ")
    # print(result)
    show_coords(r"pdfs/cove.pdf")


