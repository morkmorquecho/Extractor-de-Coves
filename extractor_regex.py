import pprint
import pdfplumber
import os
import re

# def extract_text_lines():
#     all_lines = []
#     pdf_path = r"pdfs/cove.pdf"  # ← Cambié a minúsculas
    
#     try:
#         with pdfplumber.open(pdf_path) as pdf:
#             for page in pdf.pages:
#                 text = page.extract_text()

#                 if not text:
#                     print("No se extrajo texto")
#                     continue

#                 lines = text.split("\n")
#                 all_lines.extend(lines)  # ← Cambié a extend en lugar de append
#                 print(all_lines)
            
#         print(f"Se extrajeron {len(all_lines)} líneas en total")
#         return all_lines
        
#     except FileNotFoundError:
#         print(f"Error: No se encuentra el archivo {pdf_path}")
#         return []
#     except Exception as e:
#         print(f"Error inesperado: {e}")
#         return []
    

def extract_lines(path):
    lines = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                for line in t.split("\n"):
                    clean = line.strip()
                    if clean:
                        lines.append(clean)
    return lines

def preprocess(lines):
    fixed = []
    for line in lines:
        line = re.sub(r"([A-Za-z0-9/])Referencia:", r"\1 Referencia:", line)
        line = re.sub(r"R\.F\.C\.", "R.F.C. ", line)
        fixed.append(line)
    return fixed



def find_first_date(lines):
    for line in lines:
        m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", line)
        if m:
            return m.group(1)
        
def find_time(lines):
    for line in lines:
        m = re.search(r"(\d{1,2}:\d{2}\s*(?:a\.m\.|p\.m\.))", line)
        if m:
            return m.group(1)
        
def find_pat_adu(lines):
    for line in lines:
        m = re.search(r"Pat:\s*(\d+)\s*Adu:\s*(\d+)", line)
        if m:
            return m.group(1), m.group(2)
        
def find_referencia(lines):
    for line in lines:
        m = re.search(r"\b([A-Z0-9/]+)\b\s*Referencia", line)
        if m:
            return m.group(1)

def find_rfc(lines):
    for line in lines:
        m = re.search(r"\b([A-Z]{3,4}\d{6}[A-Z0-9]{2,3})\b", line)
        if m:
            return m.group(1)

def find_pedimento(lines):
    for line in lines:
        m = re.search(r"Pedimento:\s*(\d+)", line)
        if m:
            return m.group(1)
        
def find_operacion(lines):
    for line in lines:
        if "Operación" in line:
            return "IMPORTACIÓN"  # siempre es esa palabra

def find_clave_ped(lines):
    for line in lines:
        m = re.search(r"Clave Ped\.\s*:\s*([A-Z0-9]+)", line)
        if m:
            return m.group(1)

def find_tax_id(lines):
    for line in lines:
        m = re.search(r"TAX ID\s*(\d+)", line)
        if m:
            return m.group(1)

def find_proveedor(lines):
    for i, line in enumerate(lines):
        if "Proveedor / Destinatario" in line:
            return lines[i+1]

def find_factura(lines):
    for i, line in enumerate(lines):
        if "Factura/Fecha" in line:
            # siguiente línea tiene la factura
            return lines[i+1].strip()



def find_factura_fecha(lines):
    dates = []
    for line in lines:
        m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", line)
        if m:
            dates.append(m.group(1))
    return dates[1] if len(dates) > 1 else None

def extract_items(lines):
    items = []
    current = None

    for line in lines:
        if re.match(r"^\d+\s", line):   # línea de item
            if current:
                items.append(current.strip())
            current = line
        else:
            if current:
                current += " " + line

    if current:
        items.append(current.strip())

    return items

def parse_cove():
    pdf_path = r"pdfs/cove.pdf" 
    raw = extract_lines(pdf_path)
    lines = preprocess(raw)

    return {
        "fecha_reporte": find_first_date(lines),
        "hora": find_time(lines),
        "patente": find_pat_adu(lines)[0],
        "aduana": find_pat_adu(lines)[1],
        "referencia": find_referencia(lines),
        "rfc": find_rfc(lines),
        "pedimento": find_pedimento(lines),
        "operacion": find_operacion(lines),
        "clave_pedimento": find_clave_ped(lines),
        "proveedor": find_proveedor(lines),
        "tax_id": find_tax_id(lines),
        "factura": find_factura(lines),
        "factura_fecha": find_factura_fecha(lines),
        "items": extract_items(lines),
    }


# Para probarlo
if __name__ == "__main__":
    result = parse_cove()
    print("Estos son los resultados: ")
    print(result)
