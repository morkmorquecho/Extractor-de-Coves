import pdfplumber
import json
from typing import List, Dict, Optional

class PDFCoordinateFinder:
    """
    Herramienta para explorar coordenadas de texto en PDFs.
    Útil para configurar nuevos campos en parsers basados en coordenadas.
    """
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pdf = pdfplumber.open(pdf_path)
    
    def show_all_words_with_coords(self, page_num: int = 0) -> str:
        """Muestra todas las palabras con sus coordenadas."""
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        output = [f"=== Página {page_num + 1} ===\n"]
        output.append(f"{'Texto':<40} {'X0':<8} {'Top':<8} {'X1':<8} {'Bottom':<8}\n")
        output.append("-" * 80 + "\n")
        
        for w in words:
            output.append(
                f"{w['text']:<40} "
                f"{w['x0']:<8.2f} {w['top']:<8.2f} "
                f"{w['x1']:<8.2f} {w['bottom']:<8.2f}\n"
            )
        
        return "".join(output)
    
    def find_text_coords(self, search_text: str, page_num: int = 0, 
                        case_sensitive: bool = False) -> List[Dict]:
        """
        Busca un texto específico y devuelve sus coordenadas.
        
        Args:
            search_text: Texto a buscar
            page_num: Número de página (0-indexed)
            case_sensitive: Si la búsqueda es sensible a mayúsculas
        """
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        results = []
        for w in words:
            text = w['text'] if case_sensitive else w['text'].lower()
            search = search_text if case_sensitive else search_text.lower()
            
            if search in text:
                results.append({
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2),
                    'x1': round(w['x1'], 2),
                    'bottom': round(w['bottom'], 2),
                    'width': round(w['x1'] - w['x0'], 2),
                    'height': round(w['bottom'] - w['top'], 2)
                })
        
        return results
    
    def get_words_in_region(self, x0: float, top: float, x1: float, bottom: float,
                           page_num: int = 0) -> List[Dict]:
        """
        Obtiene todas las palabras dentro de una región rectangular.
        
        Args:
            x0: Coordenada X izquierda
            top: Coordenada Y superior
            x1: Coordenada X derecha
            bottom: Coordenada Y inferior
        """
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        results = []
        for w in words:
            # Verificar si el centro de la palabra está en la región
            word_center_x = (w['x0'] + w['x1']) / 2
            word_center_y = (w['top'] + w['bottom']) / 2
            
            if (x0 <= word_center_x <= x1 and top <= word_center_y <= bottom):
                results.append({
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2),
                    'x1': round(w['x1'], 2),
                    'bottom': round(w['bottom'], 2)
                })
        
        return results
    
    def get_words_by_top_range(self, top_min: float, top_max: float,
                              page_num: int = 0) -> List[Dict]:
        """Obtiene palabras en un rango vertical (útil para líneas horizontales)."""
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        results = []
        for w in words:
            if top_min <= w['top'] <= top_max:
                results.append({
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2)
                })
        
        # Ordenar por x0 (izquierda a derecha)
        results.sort(key=lambda x: x['x0'])
        return results
    
    def get_words_by_x_range(self, x0_min: float, x0_max: float,
                            page_num: int = 0) -> List[Dict]:
        """Obtiene palabras en un rango horizontal (útil para columnas)."""
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        results = []
        for w in words:
            if x0_min <= w['x0'] <= x0_max:
                results.append({
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2)
                })
        
        # Ordenar por top (arriba a abajo)
        results.sort(key=lambda x: x['top'])
        return results
    
    def export_coords_to_json(self, output_file: str, page_num: int = 0):
        """Exporta todas las coordenadas a un archivo JSON."""
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        data = {
            'page': page_num,
            'page_width': page.width,
            'page_height': page.height,
            'words': [
                {
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2),
                    'x1': round(w['x1'], 2),
                    'bottom': round(w['bottom'], 2)
                }
                for w in words
            ]
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def analyze_field_pattern(self, label_text: str, page_num: int = 0) -> Dict:
        """
        Analiza el patrón de un campo específico (ej: "Factura:", "RFC:")
        Útil para determinar rangos de coordenadas.
        """
        label_coords = self.find_text_coords(label_text, page_num)
        
        if not label_coords:
            return {'error': f'No se encontró "{label_text}"'}
        
        label = label_coords[0]
        
        # Buscar valor después del label (mismo top, x0 mayor)
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        values = []
        for w in words:
            # Mismo nivel vertical (tolerancia de 2 puntos)
            if abs(w['top'] - label['top']) <= 2 and w['x0'] > label['x1']:
                values.append({
                    'text': w['text'],
                    'x0': round(w['x0'], 2),
                    'top': round(w['top'], 2)
                })
        
        return {
            'label': label,
            'suggested_top_range': (label['top'] - 1, label['top'] + 1),
            'label_x_end': label['x1'],
            'possible_values': values[:3]  # Primeros 3 valores
        }
    
    # 7. PROBAR TU FILTRO ESPECÍFICO
    def filtro_personalizado(self, page_num: int = 0):
        print("\n=== Probando filtro personalizado ===")
        CAMPO_TOP = (170.67, 182.00)
        CAMPO_X_RANGE = (283.00, 327.00)
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        campo_words = [w for w in words 
                    if CAMPO_TOP[0] <= w['top'] <= CAMPO_TOP[1]
                    and CAMPO_X_RANGE[0] <= w['x0'] <= CAMPO_X_RANGE[1]]
        
        print(f"Palabras encontradas: {len(campo_words)}")
        for w in campo_words:
            print(f"  - {w['text']} (x0={w['x0']:.2f}, top={w['top']:.2f})")
        
        campo_valor = ' '.join([w['text'] for w in campo_words])
        print(f"\nValor extraído: '{campo_valor}'")
    
    def close(self):
        """Cierra el archivo PDF."""
        self.pdf.close()


# ============= EJEMPLO DE USO =============
if __name__ == "__main__":
    # Inicializar con tu PDF
    finder = PDFCoordinateFinder("../pdfs/cove grande.pdf")
    
    # # 1. Ver todas las palabras con coordenadas
    print(finder.show_all_words_with_coords(page_num=0))
    
    # 2. Buscar un texto específico
    # print("\n=== Buscando 'R.F.C' ===")
    # rfc_coords = finder.find_text_coords("D25Y0144")
    # print(json.dumps(rfc_coords, indent=2))
    
    # # 3. Palabras en un rango vertical (línea horizontal)
    # print("\n=== Palabras entre top 95-96 ===")
    # words_line = finder.get_words_by_top_range(95, 96)
    # print(json.dumps(words_line, indent=2))
    
    # # 4. Analizar patrón de un campo
    # print("\n=== Analizando campo 'Factura/Fecha:' ===")
    # pattern = finder.analyze_field_pattern("Factura/Fecha:")
    # print(json.dumps(pattern, indent=2))
    
    # 5. Palabras en una región rectangular
    # print("\n=== Palabras en región (440-600, 65-70) ===")
    # region_words = finder.get_words_in_region(25, 201, 581, 212)
    # print(json.dumps(region_words, indent=2))
    
    # # 6. Exportar todo a JSON para análisis externo
    # finder.export_coords_to_json("coordenadas_pdf.json")
    
    # finder.filtro_personalizado()

    
    finder.close()