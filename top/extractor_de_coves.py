import re
import unicodedata
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import pdfplumber
import difflib

class COVEDocumentParser:
    """
    Parser de secciones estaticas del COVE basado en coordenadas de pdfplumber.
    Extrae encabezado, datos de empresa, proveedor
    """
    
    def __init__(self, pdf_path: str):
        
        self.pdf_path = pdf_path
        self.pdf = pdfplumber.open(pdf_path)
        
        # Rangos de coordenadas Y (top) para secciones de header
        self.FECHA_TOP = (47, 60)  # Fecha y hora
        self.PAT_ADU_TOP = (66, 67)  # Pat y Adu
        self.RAZON_SOCIAL_TOP = (95, 96)  # Razón social
        self.DIRECCION_TOP = (105, 106)  # Dirección
        self.CP_RFC_TOP = (114, 115)  # C.P. y R.F.C.
        self.PROVEEDOR_HEADER_TOP = (132, 133)  # "Proveedor / Destinatario"
        self.PROVEEDOR_NOMBRE_TOP = (139, 140)  # Nombre del proveedor
        self.PROVEEDOR_DIR_TOP = (148, 149)  # Dirección del proveedor
        self.PROVEEDOR_CP_TOP = (157, 158)  # C.P. del proveedor
        self.PROVEEDOR_TAX_TOP = (165, 166)  # TAX ID y Vinculación
        self.FACTURA_TOP = (174, 177)  # Factura y fecha
        self.FACTURA_FECHA_TOP = (185, 186)  # Fecha de factura
        
        # Rangos X para campos del lado derecho (estáticos)
        self.RIGHT_COLUMN_X = 442  # Inicio de columna derecha
    
    #Extrae palabras dentro de un "rectangulo" util en campos que siempre mantienen mismas coors, podria simplificar el codigo, lo descubri tarde
    def get_words_in_region(self, x0: float, top: float, x1: float, bottom: float,
                        page_num: int = 0) -> List[str]:

        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        results = [] 

        for w in words:
            word_center_x = (w['x0'] + w['x1']) / 2
            word_center_y = (w['top'] + w['bottom']) / 2

            if (x0 <= word_center_x <= x1 and top <= word_center_y <= bottom):
                results.append(w['text'])  
        
        return self.join_words(results) 
        
    def join_words(self, valores):
        if not valores:
            return None
        return " ".join(valores)
    
    def _extract_header(self, words: List[Dict]) -> Dict[str, str]:
        """Extrae campos estáticos del encabezado (columna derecha)."""
        header = {
            'fecha': None,
            'hora': None,
            'pat': None,
            'adu': None,
            'referencia': None,
            'pedimento': None,
            'operacion': None,
            'clave_ped': None
        }
        
        # Extraer fecha y hora (top 47-60)
        fecha_words = [w for w in words if self.FECHA_TOP[0] <= w['top'] < self.FECHA_TOP[1]]
        for i, w in enumerate(fecha_words):
            if '/' in w['text'] and len(w['text']) == 10:
                header['fecha'] = w['text']
            elif ':' in w['text']:
                # Buscar hora completa .
                hora_parts = [w['text']]
                if i + 1 < len(fecha_words) and fecha_words[i + 1]['text'] in ['a.m.', 'p.m.']:
                    hora_parts.append(fecha_words[i + 1]['text'])
                header['hora'] = ' '.join(hora_parts)
        
        # Extraer Pat y Adu (top 66)
        pat_adu_words = [w for w in words if self.PAT_ADU_TOP[0] <= w['top'] < self.PAT_ADU_TOP[1]]
        for i, w in enumerate(pat_adu_words):
            if w['text'] == 'Pat:' and i + 1 < len(pat_adu_words):
                header['pat'] = pat_adu_words[i + 1]['text']
            elif w['text'] == 'Adu:' and i + 1 < len(pat_adu_words):
                header['adu'] = pat_adu_words[i + 1]['text']
        
        # Extraer campos de columna derecha (x0 >= 442)
        right_words = [w for w in words if w['x0'] >= self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(right_words):
            if w['text'] == 'Referencia:' and i + 1 < len(right_words):
                header['referencia'] = right_words[i + 1]['text']
            elif w['text'] == 'Pedimento:' and i + 1 < len(right_words):
                header['pedimento'] = right_words[i + 1]['text']
            elif w['text'] == 'Operación:' and i + 1 < len(right_words):
                header['operacion'] = right_words[i + 1]['text']
            elif w['text'] == 'Ped.:' and i + 1 < len(right_words):
                header['clave_ped'] = right_words[i + 1]['text']
        
        return header
    
    def _extract_empresa(self, words: List[Dict]) -> Dict[str, str]:
        """Extrae datos de la empresa (razon social, direccion, RFC)."""
        empresa = {
            'razon_social': None,
            'direccion': None,
            'cp': None,
            'rfc': None
        }
        
        # Razón social (top 96, x0 < 442)
        razon_words = [w for w in words 
                      if self.RAZON_SOCIAL_TOP[0] <= w['top'] < self.RAZON_SOCIAL_TOP[1] 
                      and w['x0'] < self.RIGHT_COLUMN_X]
        empresa['razon_social'] = ' '.join([w['text'] for w in razon_words])
        
        # Dirección (top 105, x0 < 442)
        dir_words = [w for w in words 
                    if self.DIRECCION_TOP[0] <= w['top'] < self.DIRECCION_TOP[1] 
                    and w['x0'] < self.RIGHT_COLUMN_X]
        empresa['direccion'] = ' '.join([w['text'] for w in dir_words])
        
        # C.P. y R.F.C. (top 115)
        cp_rfc_words = [w for w in words 
                       if self.CP_RFC_TOP[0] <= w['top'] < self.CP_RFC_TOP[1] 
                       and w['x0'] < self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(cp_rfc_words):
            if w['text'] == 'C.P.' and i + 1 < len(cp_rfc_words):
                empresa['cp'] = cp_rfc_words[i + 1]['text']
            elif w['text'] == 'R.F.C.' and i + 1 < len(cp_rfc_words):
                empresa['rfc'] = cp_rfc_words[i + 1]['text']
        
        return empresa
    
    def _extract_proveedor(self, words: List[Dict]) -> Dict[str, Any]:
        """Extrae datos del proveedor/destinatario."""
        proveedor = {
            'nombre': None,
            'direccion': None,
            'cp': None,
            'tax_id': None,
            'vinculacion': None
        }
        
        # Nombre (top 140)
        nombre_words = [w for w in words 
                       if self.PROVEEDOR_NOMBRE_TOP[0] <= w['top'] < self.PROVEEDOR_NOMBRE_TOP[1]]
        nombre_provedor = ' '.join([w['text'] for w in nombre_words])
        proveedor['nombre'] = nombre_provedor.replace('No. de Exportador:', '').strip() if nombre_provedor else None
        # proveedor['nombre'] = nombre_provedor

        # Dirección (top 148)
        dir_words = [w for w in words 
                    if self.PROVEEDOR_DIR_TOP[0] <= w['top'] < self.PROVEEDOR_DIR_TOP[1]]
        proveedor['direccion'] = ' '.join([w['text'] for w in dir_words])
        
        # C.P. (top 157)
        cp_words = [w for w in words 
                   if self.PROVEEDOR_CP_TOP[0] <= w['top'] < self.PROVEEDOR_CP_TOP[1]]
        # Filtrar "C.P." del texto
        cp_text = ' '.join([w['text'] for w in cp_words if w['text'] not in ['C.P.', 'C.P.S/N']])
        proveedor['cp'] = cp_text if cp_text else 'S/N'
        
        # TAX ID y Vinculación (top 166)
        tax_words = [w for w in words 
                    if self.PROVEEDOR_TAX_TOP[0] <= w['top'] < self.PROVEEDOR_TAX_TOP[1]]
        
        for i, w in enumerate(tax_words):
            if w['text'] == 'ID' and i + 1 < len(tax_words):
                proveedor['tax_id'] = tax_words[i + 1]['text']
            elif w['text'] == 'Vinculación:' and i + 1 < len(tax_words):
                proveedor['vinculacion'] = tax_words[i + 1]['text']
        
        return proveedor
    
    def _extract_factura(self, words: List[Dict]) -> Dict[str, str]:
        """Extrae datos de factura."""
        factura = {
            'numero_factura': None,
            'fecha_factura': None,
            'op_vucem': None,
            'num_exportador': None,
            'no_cove' : None,
            'fec_de_recepcion' : None,
            'no_certificado': None,            
            'subdivision': None,
            'cert_origen': None,
            'sello': None
        }
        
        # Numero de factura (top 175)
        factura_words = [w for w in words 
                        if self.FACTURA_TOP[0] <= w['top'] < self.FACTURA_TOP[1] 
                        and w['x0'] < self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(factura_words):
            if w['text'] == 'Factura/Fecha:' and i + 1 < len(factura_words):
                factura['numero_factura'] = factura_words[i + 1]['text']
        
        # Fecha de factura (top 185)
        fecha_words = [w for w in words 
                      if self.FACTURA_FECHA_TOP[0] <= w['top'] < self.FACTURA_FECHA_TOP[1] 
                      and w['x0'] < self.RIGHT_COLUMN_X]
        
        for w in fecha_words:
            if '/' in w['text'] and len(w['text']) == 10:
                factura['fecha_factura'] = w['text']
        
        # Campos del lado derecho
        right_factura = [w for w in words 
                        if self.FACTURA_TOP[0] <= w['top'] < 200 
                        and w['x0'] >= self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(right_factura):
            if w['text'] == 'Subdivisión:' and i + 1 < len(right_factura):
                factura['subdivision'] = right_factura[i + 1]['text']
            elif w['text'] == 'Origen:' and i + 1 < len(right_factura):
                factura['cert_origen'] = right_factura[i + 1]['text']
        

        
        #EXTRAER NUEVOS CAMPOS CON EL NUEVO METODO QUE EXTRAE POR REGION
        factura['no_cove'] = self.get_words_in_region(363, 177, 428, 185)
        factura['op_vucem'] = self.get_words_in_region(85, 186, 125, 194)
        factura['num_exportador'] = None
        factura['no_certificado'] = self.get_words_in_region(362, 195, 452, 203)

        sello_text = self.get_words_in_region(20, 201, 581, 212)
        factura['sello'] = sello_text.replace('Sello:', '').strip() if sello_text else None
        
        factura_text = self.get_words_in_region(319.87, 185.42, 403.05, 193.42) 
        factura['fec_de_recepcion'] = factura_text.replace('Recepción:', '').strip() if sello_text else None

        return factura
    
    def parse_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Método principal para producción."""
        words = self._extract_words_from_pdf(pdf_path)
        return self._parse_words(words)
    
    def _extract_words_from_pdf(self, pdf_path: str) -> List[Dict]:
        """Extrae palabras de todas las páginas."""
        with pdfplumber.open(pdf_path) as pdf:
            all_words = []
            for page_num, page in enumerate(pdf.pages):
                words = page.extract_words()
                # Agregar info de página
                for w in words:
                    w['page'] = page_num
                all_words.extend(words)
        return all_words
    
    def _parse_words(self, words: List[Dict]) -> Dict[str, Any]:
        """Parsea palabras a estructura de documento."""
        return {
            'header': self._extract_header(words),
            'empresa': self._extract_empresa(words),
            'proveedor': self._extract_proveedor(words),
            'factura': self._extract_factura(words),
        }
    
    def debug_show_coords(self, pdf_path: str) -> str:
        """muestra coordenadas en formato legible."""
        words = self._extract_words_from_pdf(pdf_path)
        lines = [f"{w['text']}: x0={w['x0']:.1f}, top={w['top']:.1f}, page={w['page']}" 
                 for w in words]
        return "\n".join(lines)  
        

@dataclass
class ItemCOVE:
    """Estructura de un item del documento COVE"""
    consecutivo: Optional[str] = None
    descripcion: Optional[str] = None
    cantidad: Optional[str] = None
    umc: Optional[str] = None
    precio_unitario: Optional[str] = None
    valor_me: Optional[str] = None
    valor_usd: Optional[str] = None
    marca: Optional[str] = None
    modelo: Optional[str] = None
    submodelo: Optional[str] = None
    numero_serie: Optional[str] = None

@dataclass
class ProviderCove:
    """Estructura de la info del proveedor"""
    # nombre: Optional[str] = None
    direccion: Optional[str] = None
    cp: Optional[str] = None
    tax_id: Optional[str] = None
    vinculacion: Optional[str] = None


@dataclass
class InvoiceCove:
    """Estructura de la info de la factura"""
    numero_factura: Optional[str] = None
    fecha_factura: Optional[str] = None
    op_vucem: Optional[str] = None
    num_exportador: Optional[str] = None
    no_cove: Optional[str] = None
    fec_de_recepcion: Optional[str] = None
    no_certificado: Optional[str] = None
    subdivision: Optional[str] = None
    cert_origen: Optional[str] = None
    sello: Optional[str] = None

class COVEItemExtractor:
    """Extractor items de documentos COVE"""
    #--------------------------------------------- METODOS PARA LA EXTRACCION DE FACTURA Y PROOVEDORES ----------------------------------------
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pdf = pdfplumber.open(pdf_path)
        
        # Keywords para delimitar zona de items
        self.START_KEYWORD = "Proveedor"
        self.END_KEYWORD = "RCGMCE"
        
        # Rangos X para columnas principales
        self.COL_CONS_X = (20, 43)
        self.COL_DESC_X = (43, 315)
        self.COL_CANT_X = (310, 358)
        self.COL_UMC_X = (358, 385)
        self.COL_PRECIO_X = (385, 450)
        self.COL_VALOR_ME_X = (450, 530)
        self.COL_VALOR_USD_X = (530, 600)


        
        # Para campos secundarios
        self.COL_MARCA_X = (43.00, 151.67)
        self.COL_MODELO_X = (153.67, 355.67)
        self.COL_SUBMODELO_X = (359.00, 466.33)
        self.COL_SERIE_X = (471.00, 575.00)
        
        # Heights característicos
        self.HEIGHT_MARCA = 7.0
        self.HEIGHT_DESC_MODELO = 8.0
        self.HEIGHT_TOLERANCE = 0.5

    def normalize(self, s: str) -> str:
        """Normaliza texto para comparar sin acentos, mayúsculas ni ruido."""
        
        if not s:      # ← evita explotar cuando s es None o vacío
            return ""
        
        return ''.join(
            c for c in unicodedata.normalize('NFD', s)
            if unicodedata.category(c) != 'Mn'
        ).lower().strip()
    
    def extract_between_words(self, all_words, word_start, word_end):
        # Unir TODO el texto en un solo string
        texto = " ".join(w["text"] for w in all_words)
        texto_norm = self.normalize(texto)
        start_norm = self.normalize(word_start)
        end_norm = self.normalize(word_end)

        patron = rf"{re.escape(start_norm)}\s+(.*?)\s+{re.escape(end_norm)}"
        match = re.search(patron, texto_norm, flags=re.IGNORECASE)

        if match:
            return match.group(1).strip()
        return None
    
    def extract_next_word(self, all_words, target):
        """
        Devuelve la palabra que aparece inmediatamente después de `target`.
        """
        if not target:
            return None
        
        target_norm = self.normalize(target)

        for i, w in enumerate(all_words):
            if self.normalize(w["text"]).lower() == target.lower():
                if i + 1 < len(all_words):
                    return all_words[i + 1]["text"]
                return None
        return None
    
    def extract_previous_word(self, all_words, target):
        """
        Devuelve la palabra que aparece inmediatamente ANTES de `target`.
        """
        if not target:
            return None
        
        target_norm = self.normalize(target)

        for i, w in enumerate(all_words):
            if self.normalize(w["text"]) == target_norm:
                if i - 1 >= 0:
                    return all_words[i - 1]["text"]
                return None  

        return None
    
    def extract_closest_word(self, all_words, target, cutoff=0.6):
        """
        Devuelve la palabra más parecida a `target` usando similitud difusa.
        cutoff = similitud mínima (0 a 1).
        """
        words = [w["text"] for w in all_words]

        matches = difflib.get_close_matches(target, words, n=1, cutoff=cutoff)

        if matches:
            return matches[0]
        return None

    def exists_in_words(self, all_words, text):
        """
        Verifica si 'text' (palabra o frase) aparece en all_words.
        Retorna True / False.
        """
        if not text:
            return False

        target = self.normalize(text)

        for w in all_words:
            if 'text' not in w:
                continue

            if self.normalize(w['text']) == target:
                return True

        return False

    def exists_similar_word(self, all_words, text, threshold):
        """
        Retorna True si existe una palabra parecida a 'text' en all_words.
        threshold controla qué tan estricta es la comparación (0–1).
        """
        if not text:
            return False

        target = self.normalize(text)

        # Normalizamos todas las palabras del PDF
        words_norm = [self.normalize(w['text']) for w in all_words if 'text' in w]

        # Busca coincidencias aproximadas
        matches = difflib.get_close_matches(target, words_norm, n=1, cutoff=threshold)

        return len(matches) > 0

    #-------------------------------------------------------------------------------------------------------------------------------------------

    def _extract_all_words(self) -> List[Dict]:
        """Extrae todas las palabras de todas las páginas del PDF"""
        all_words = []
        cumulative_height = 0
        
        for page_num, page in enumerate(self.pdf.pages):
            words = page.extract_words()
            
            # Ajustar coordenadas Y según la página acumulada
            for word in words:
                adjusted_word = word.copy()
                adjusted_word['top'] = word['top'] + cumulative_height
                adjusted_word['bottom'] = word['bottom'] + cumulative_height
                adjusted_word['page'] = page_num
                all_words.append(adjusted_word)
            
            # Acumular altura de la página
            cumulative_height += page.height
        
        return all_words

    def _find_all_items_boundaries(self, words: List[Dict]) -> List[Tuple[float, float]]:
        """Encuentra todas las coordenadas Y de las tablas (Cons -> RCGMCE)"""
        boundaries = []
        start_top = None
        
        for word in words:
            text = word['text'].strip()
            
            # Buscar inicio (Cons)
            if text == self.START_KEYWORD:
                if start_top is not None:
                    # Si ya había un inicio sin cierre, lo ignoramos
                    pass
                start_top = word['bottom']  # Comenzar después de "Cons"
            
            # Buscar fin (RCGMCE)
            elif self.END_KEYWORD in text and start_top is not None:
                end_top = word['top']  # Terminar antes de "RCGMCE"
                boundaries.append((start_top, end_top))
                start_top = None  # Resetear para buscar la siguiente tabla
        
        return boundaries
    
    #---------------------------------------- METODOS PARA LA EXTRACCION DE ITEMS ------------------------------------------------------------
    def _is_in_range(self, value: float, range_tuple: Tuple[float, float]) -> bool:
        """Verifica si un valor está dentro de un rango"""
        return range_tuple[0] <= value <= range_tuple[1]
    
    def _get_word_height(self, word: Dict) -> float:
        """Calcula y retorna el height de una palabra"""
        return round(word['bottom'] - word['top'], 2)
    
    def _is_marca_height(self, word: Dict) -> bool:
        """Verifica si una palabra tiene el height característico de marca (7)"""
        height = self._get_word_height(word)
        return abs(height - self.HEIGHT_MARCA) <= self.HEIGHT_TOLERANCE
    
    def _is_desc_modelo_height(self, word: Dict) -> bool:
        """Verifica si una palabra tiene el height de descripción/modelo (8)"""
        height = self._get_word_height(word)
        return abs(height - self.HEIGHT_DESC_MODELO) <= self.HEIGHT_TOLERANCE
    
    def _get_words_in_column(self, words: List[Dict], x_range: Tuple[float, float]) -> List[Dict]:
        """Obtiene palabras dentro de un rango X específico"""
        return [w for w in words if self._is_in_range(w['x0'], x_range) or 
                self._is_in_range((w['x0'] + w['x1']) / 2, x_range)]
    
    def _group_words_by_proximity(self, words: List[Dict], y_tolerance: float = 3.0) -> List[List[Dict]]:
        """Agrupa palabras por proximidad vertical"""
        if not words:
            return []
        
        sorted_words = sorted(words, key=lambda w: w['top'])
        groups = []
        current_group = [sorted_words[0]]
        
        for word in sorted_words[1:]:
            if abs(word['top'] - current_group[-1]['top']) <= y_tolerance:
                current_group.append(word)
            else:
                groups.append(current_group)
                current_group = [word]
        
        if current_group:
            groups.append(current_group)
        
        return groups
    
    def _join_words(self, words: List[Dict]) -> str:
        """Une palabras ordenadas por posición horizontal"""
        if not words:
            return ""
        sorted_words = sorted(words, key=lambda w: w['x0'])
        return ' '.join(w['text'].strip() for w in sorted_words if w['text'].strip())
    
    def _detect_item_blocks(self, words: List[Dict], start_top: float, end_top: float) -> List[Dict]:
        """Detecta bloques de items basandose en consecutivos numericos"""
        # Filtrar palabras dentro del rango de items
        item_words = [w for w in words if start_top <= w['top'] < end_top]
        
        # Obtener consecutivos
        consecutivos_words = self._get_words_in_column(item_words, self.COL_CONS_X)
        
        # Validar consecutivos
        valid_consecutivos = []
        for w in consecutivos_words:
            text = w['text'].strip()
            if text.isdigit() and int(text) <= 100:
                valid_consecutivos.append(w)
        
        if not valid_consecutivos:
            return []
        
        valid_consecutivos.sort(key=lambda w: w['top'])
        
        # Crear bloques
        blocks = []
        for i, cons_word in enumerate(valid_consecutivos):
            block = {
                'consecutivo': cons_word['text'].strip(),
                'top_start': cons_word['top'],
                'top_end': valid_consecutivos[i + 1]['top'] if i + 1 < len(valid_consecutivos) 
                           else end_top
            }
            blocks.append(block)
        
        return blocks
    
    def _extract_field_from_block(self, words: List[Dict], block: Dict, 
                                   x_range: Tuple[float, float], 
                                   multi_line: bool = False) -> Optional[str]:
        """Extrae un campo dentro de un bloque de item específico"""
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        column_words = self._get_words_in_column(block_words, x_range)
        
        if not column_words:
            return None
        
        if multi_line:
            groups = self._group_words_by_proximity(column_words)
            lines = [self._join_words(group) for group in groups]
            return ' '.join(lines).strip() if lines else None
        else:
            groups = self._group_words_by_proximity(column_words)
            return self._join_words(groups[0]) if groups else None
    
    def _extract_descripcion_smart(self, words: List[Dict], block: Dict) -> Optional[str]:
        """Extrae descripción usando height como discriminador"""
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        desc_words = self._get_words_in_column(block_words, self.COL_DESC_X)
        
        if not desc_words:
            return None
        
        desc_words.sort(key=lambda w: (w['top'], w['x0']))
        lines_groups = self._group_words_by_proximity(desc_words, y_tolerance=2.0)
        
        descripcion_lines = []
        for group in lines_groups:
            has_marca_height = any(self._is_marca_height(w) for w in group)
            
            if has_marca_height:
                break
            
            line_text = self._join_words(group)
            if line_text:
                descripcion_lines.append(line_text)
        
        return ' '.join(descripcion_lines).strip() if descripcion_lines else None
    
    def _extract_secondary_fields(self, words: List[Dict], block: Dict) -> Dict[str, Optional[str]]:
        """Extrae campos secundarios (marca, modelo, submodelo, serie)"""
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        
        descripcion_end_top = None
        for word in sorted(block_words, key=lambda w: w['top']):
            if self._is_marca_height(word):
                descripcion_end_top = word['top']
                break
        
        if descripcion_end_top is None:
            return {
                'marca': None,
                'modelo': None,
                'submodelo': None,
                'numero_serie': None
            }
        
        secondary_words = [w for w in block_words if w['top'] >= descripcion_end_top]
        
        marca_parts = []
        modelo_parts = []
        submodelo_parts = []
        serie_parts = []
        
        for word in secondary_words:
            x0 = word['x0']
            text = word['text'].strip()
            
            if self._is_in_range(x0, self.COL_MARCA_X) and self._is_marca_height(word):
                marca_parts.append((word['x0'], text))
            elif self._is_in_range(x0, self.COL_MODELO_X) and self._is_desc_modelo_height(word):
                modelo_parts.append((word['x0'], text))
            elif self._is_in_range(x0, self.COL_SUBMODELO_X) and self._is_desc_modelo_height(word):
                submodelo_parts.append((word['x0'], text))
            elif self._is_in_range(x0, self.COL_SERIE_X) and self._is_desc_modelo_height(word):
                serie_parts.append((word['x0'], text))
        
        marca = ' '.join(text for _, text in sorted(marca_parts)) if marca_parts else None
        modelo = ' '.join(text for _, text in sorted(modelo_parts)) if modelo_parts else None
        submodelo = ' '.join(text for _, text in sorted(submodelo_parts)) if submodelo_parts else None
        serie = ' '.join(text for _, text in sorted(serie_parts)) if serie_parts else None
        
        return {
            'marca': marca,
            'modelo': modelo,
            'submodelo': submodelo,
            'numero_serie': serie
        }
    
    def _parse_numeric_value(self, value_str: Optional[str]) -> Optional[float]:
        """Convierte un string con formato numérico a float"""
        if not value_str:
            return None
        
        try:
            clean_value = value_str.replace(',', '')
            return float(clean_value)
        except (ValueError, AttributeError):
            return None
    
    def extract_items(self) -> Dict:
        all_words = self._extract_all_words()
        boundaries = self._find_all_items_boundaries(all_words)

        if not boundaries:
            return {
                "tablas": [],
                "tablas_encontradas": 0,
                "error": "No se encontraron tablas delimitadas por 'Cons' y 'RCGMCE'"
            }

        tablas = []

        # Procesar cada tabla detectada
        for start_top, end_top in boundaries:

            tabla_items = []
            tabla_total_me = 0.0
            tabla_total_usd = 0.0

            blocks = self._detect_item_blocks(all_words, start_top, end_top)

            #---------------------------------- Datos de la factura--------------------------------------------------------
            # Extraer valores que se usan entre si
            numero_factura_val = self.extract_next_word(all_words, 'Factura/Fecha:')
            op_vucem_val = None
            no_cove_val = None
            fec_de_recepcion_val = None
            no_certificado_val = None
            sello_val = None

            if self.exists_similar_word(all_words, 'Op. VUCEM:', 0.7):
                op_vucem_val = self.extract_next_word(all_words, 'VUCEM:')
                fecha_factura_val = self.extract_next_word(all_words, op_vucem_val)

            else: 
                fecha_factura_val = self.extract_previous_word(all_words, 'Cert.')

            if self.exists_similar_word(all_words, 'No. COVE:',0.7):
                no_cove_val = self.extract_between_words(all_words,'COVE:', 'Subdivision:')
            
            if self.exists_similar_word(all_words, 'No. Certificado:',0.8):
                no_certificado_val = self.extract_next_word(all_words, 'Certificado:')
                sello_val = self.extract_between_words(all_words, no_certificado_val,'Cons') 
        

            if self.exists_similar_word(all_words, 'Fec. de Recepción:', 0.5):
                fec_de_recepcion_val = self.extract_closest_word(all_words, 'Recepcion:')

            invoice = InvoiceCove(
                numero_factura   = numero_factura_val,
                fecha_factura    = fecha_factura_val,
                subdivision      = self.extract_next_word(all_words, 'Subdivision:'),
                cert_origen      = self.extract_next_word(all_words, 'Origen:'),

                op_vucem         = op_vucem_val,
                no_cove          = no_cove_val ,
                fec_de_recepcion = fec_de_recepcion_val.replace('Recepción:', '').strip() if fec_de_recepcion_val else None,
                no_certificado   = no_certificado_val,
                sello            = sello_val.replace('sello:', '').strip() if sello_val else None,
            )
            invoice_dict = asdict(invoice)

            # ---------------------------------- Datos del proveedor ------------------------------------------------------
            provider = ProviderCove(
                direccion                  = self.extract_between_words(all_words, 'Destinatario', 'C.P'),
                cp                      = self.extract_previous_word(all_words, 'TAX').replace('C.P.', '').strip(),
                tax_id                  = self.extract_between_words(all_words, 'ID', 'Existe'),
                vinculacion             = self.extract_between_words(all_words, 'Vinculacion:', 'Factura'),
            )
            provider_dict = asdict(provider)

            # ------------------------- Procesar items -------------------------
            for block in blocks:
                item = ItemCOVE()

                item.consecutivo = block['consecutivo']
                item.descripcion = self._extract_descripcion_smart(all_words, block)
                item.cantidad = self._extract_field_from_block(all_words, block, self.COL_CANT_X)
                item.umc = self._extract_field_from_block(all_words, block, self.COL_UMC_X)
                item.precio_unitario = self._extract_field_from_block(all_words, block, self.COL_PRECIO_X)
                item.valor_me = self._extract_field_from_block(all_words, block, self.COL_VALOR_ME_X)
                item.valor_usd = self._extract_field_from_block(all_words, block, self.COL_VALOR_USD_X)

                secondary = self._extract_secondary_fields(all_words, block)
                item.marca = secondary['marca']
                item.modelo = secondary['modelo']
                item.submodelo = secondary['submodelo']
                item.numero_serie = secondary['numero_serie']

                item_dict = asdict(item)
                tabla_items.append(item_dict)

                # Acumular totales
                valor_me_num = self._parse_numeric_value(item.valor_me)
                valor_usd_num = self._parse_numeric_value(item.valor_usd)

                if valor_me_num:
                    tabla_total_me += valor_me_num
                if valor_usd_num:
                    tabla_total_usd += valor_usd_num

            # ---------------------------------------- Unir datoss --------------------------------------
            tablas.append({
                "invoice": invoice_dict,
                "provider": provider_dict,
                "items": tabla_items,
                "total_me": tabla_total_me,
                "total_usd": tabla_total_usd
            })

        return {
            "tablas": tablas,
            "tablas_encontradas": len(tablas)
        }



    def close(self):
        """Cierra el archivo PDF"""
        self.pdf.close()



if __name__ == "__main__":
    import json
    
    path = r"pdfs/cove xl.pdf"
    
    #Extraer el documento de cove sin los items (la parte estatica del archivo), escalable para decidir que extraer por seccion como header, empresa, direccion etc
    parse_cove_withuout_items = COVEDocumentParser(path)
    document = parse_cove_withuout_items.parse_pdf(path)
    print(json.dumps(document, indent=2, ensure_ascii=False))
    
    # Extraer items de la primera página, solo funciona con la primera pag, el resto de paginas al tener su seccion de items en diferentes coors del archivo lo vuelve complicado
    parse_items_cove = COVEItemExtractor(path)    
    items = parse_items_cove.extract_items(0)
    print(json.dumps(items, indent=2, ensure_ascii=False))
    parse_items_cove.close()
    
    
    
    