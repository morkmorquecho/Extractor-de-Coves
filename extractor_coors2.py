import re
from typing import List, Dict, Any, Optional,Tuple
import pdfplumber
from dataclasses import dataclass

class COVEDocumentParser:
    """
    Parser completo para documentos COVE basado en coordenadas de pdfplumber.
    Extrae encabezado, datos de empresa, proveedor e items.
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
        self.RIGHT_VALUE_X = 502  # Valores de columna derecha
    
    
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
        
        # Extraer fecha y hora (top ~47-60)
        fecha_words = [w for w in words if self.FECHA_TOP[0] <= w['top'] < self.FECHA_TOP[1]]
        for i, w in enumerate(fecha_words):
            if '/' in w['text'] and len(w['text']) == 10:
                header['fecha'] = w['text']
            elif ':' in w['text']:
                # Buscar hora completa con a.m./p.m.
                hora_parts = [w['text']]
                if i + 1 < len(fecha_words) and fecha_words[i + 1]['text'] in ['a.m.', 'p.m.']:
                    hora_parts.append(fecha_words[i + 1]['text'])
                header['hora'] = ' '.join(hora_parts)
        
        # Extraer Pat y Adu (top ~66)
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
        """Extrae datos de la empresa (razón social, dirección, RFC)."""
        empresa = {
            'razon_social': None,
            'direccion': None,
            'cp': None,
            'rfc': None
        }
        
        # Razón social (top ~96, x0 < 442)
        razon_words = [w for w in words 
                      if self.RAZON_SOCIAL_TOP[0] <= w['top'] < self.RAZON_SOCIAL_TOP[1] 
                      and w['x0'] < self.RIGHT_COLUMN_X]
        empresa['razon_social'] = ' '.join([w['text'] for w in razon_words])
        
        # Dirección (top ~105, x0 < 442)
        dir_words = [w for w in words 
                    if self.DIRECCION_TOP[0] <= w['top'] < self.DIRECCION_TOP[1] 
                    and w['x0'] < self.RIGHT_COLUMN_X]
        empresa['direccion'] = ' '.join([w['text'] for w in dir_words])
        
        # C.P. y R.F.C. (top ~115)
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
            'nombre': None, #QUITAR NO EXPORTADOR
            'direccion': None,
            'cp': None,
            'tax_id': None,
            'vinculacion': None
        }
        
        # Nombre (top ~140)
        nombre_words = [w for w in words 
                       if self.PROVEEDOR_NOMBRE_TOP[0] <= w['top'] < self.PROVEEDOR_NOMBRE_TOP[1]]
        proveedor['nombre'] = ' '.join([w['text'] for w in nombre_words])
        
        # Dirección (top ~148)
        dir_words = [w for w in words 
                    if self.PROVEEDOR_DIR_TOP[0] <= w['top'] < self.PROVEEDOR_DIR_TOP[1]]
        proveedor['direccion'] = ' '.join([w['text'] for w in dir_words])
        
        # C.P. (top ~157)
        cp_words = [w for w in words 
                   if self.PROVEEDOR_CP_TOP[0] <= w['top'] < self.PROVEEDOR_CP_TOP[1]]
        # Filtrar "C.P." del texto
        cp_text = ' '.join([w['text'] for w in cp_words if w['text'] not in ['C.P.', 'C.P.S/N']])
        proveedor['cp'] = cp_text if cp_text else 'S/N'
        
        # TAX ID y Vinculación (top ~166)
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
        
        # Número de factura (top ~175)
        factura_words = [w for w in words 
                        if self.FACTURA_TOP[0] <= w['top'] < self.FACTURA_TOP[1] 
                        and w['x0'] < self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(factura_words):
            if w['text'] == 'Factura/Fecha:' and i + 1 < len(factura_words):
                factura['numero_factura'] = factura_words[i + 1]['text']
        
        # Fecha de factura (top ~185)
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
    """Estructura de datos para un item del COVE"""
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
class DocumentoCOVE:
    """Estructura completa del documento COVE con items y totales"""
    items: List[ItemCOVE]
    total_valor_me: Optional[float] = None
    total_valor_usd: Optional[float] = None

class COVEItemExtractor:
    """Extractor mejorado de items de documentos COVE con manejo flexible de estructuras"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pdf = pdfplumber.open(pdf_path)
        
        # Coordenadas Y para detección de secciones
        self.ITEM_HEADER_TOP = 217.67
        self.OBSERVACIONES_KEYWORD = "Observaciones"
        self.TOTAL_TOP_MIN = 637  # Línea de totales (inicio) - se ajustará dinámicamente
        
        # Rangos X para columnas principales (ajustados)
        self.COL_CONS_X = (20, 43)
        self.COL_DESC_X = (43, 315)
        self.COL_CANT_X = (310, 358)
        self.COL_UMC_X = (358, 385)
        self.COL_PRECIO_X = (385, 450)
        self.COL_VALOR_ME_X = (450, 530)
        self.COL_VALOR_USD_X = (530, 600)
        
        # Para campos secundarios (marca, modelo, etc.) - Rangos precisos
        self.COL_MARCA_X = (43.00, 151.67)
        self.COL_MODELO_X = (153.67, 355.67)
        self.COL_SUBMODELO_X = (359.00, 466.33)
        self.COL_SERIE_X = (471.00, 575.00)
        
        # Heights característicos
        self.HEIGHT_MARCA = 7.0
        self.HEIGHT_DESC_MODELO = 8.0
        self.HEIGHT_TOLERANCE = 0.5  # Tolerancia para comparación de heights
    
    def _find_observaciones_top(self, words: List[Dict]) -> Optional[float]:
        """
        Encuentra la coordenada Y donde comienza 'Observaciones'.
        Retorna el top de la línea que está 2 palabras antes de 'Observaciones'.
        """
        # Buscar la palabra "Observaciones"
        for i, word in enumerate(words):
            if word['text'].strip().lower() == self.OBSERVACIONES_KEYWORD.lower():
                # Retroceder 2 palabras antes de "Observaciones"
                # Buscar palabras en la misma línea o líneas anteriores
                target_top = word['top']
                
                # Obtener palabras antes de "Observaciones" en la misma región Y
                words_before = [w for w in words[:i] if abs(w['top'] - target_top) <= 15]
                
                if len(words_before) >= 2:
                    # Tomar la segunda palabra antes
                    return words_before[-2]['top']
                elif words_before:
                    # Si hay menos de 2 palabras, tomar la primera disponible
                    return words_before[0]['top']
                else:
                    # Si no hay palabras antes, usar el top de "Observaciones"
                    return target_top
        
        return None
    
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
        """Verifica si una palabra tiene el height característico de descripción/modelo (8)"""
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
    
    def _detect_item_blocks(self, words: List[Dict]) -> List[Dict]:
        """
        Detecta bloques de items basándose en consecutivos numéricos.
        Excluye todo lo que esté después de 2 palabras antes de "Observaciones".
        Retorna lista de diccionarios con info de cada bloque.
        """
        # Encontrar donde empiezan las observaciones
        observaciones_top = self._find_observaciones_top(words)
        if observaciones_top:
            end_limit = observaciones_top
        else:
            end_limit = self.TOTAL_TOP_MIN
        
        # Filtrar palabras después del header y antes de observaciones/totales
        item_words = [w for w in words if w['top'] > self.ITEM_HEADER_TOP and 
                      w['top'] < end_limit]
        
        # Buscar consecutivos (números en la primera columna)
        consecutivos_words = self._get_words_in_column(item_words, self.COL_CONS_X)
        
        # Filtrar solo números válidos como consecutivos
        valid_consecutivos = []
        for w in consecutivos_words:
            text = w['text'].strip()
            if text.isdigit() and int(text) <= 100:  # Filtrar números razonables
                valid_consecutivos.append(w)
        
        if not valid_consecutivos:
            return []
        
        # Ordenar por posición vertical
        valid_consecutivos.sort(key=lambda w: w['top'])
        
        # Crear bloques definiendo inicio y fin de cada item
        blocks = []
        for i, cons_word in enumerate(valid_consecutivos):
            block = {
                'consecutivo': cons_word['text'].strip(),
                'top_start': cons_word['top'],
                'top_end': valid_consecutivos[i + 1]['top'] if i + 1 < len(valid_consecutivos) 
                           else end_limit  # Usar límite dinámico
            }
            blocks.append(block)
        
        return blocks
    
    def _extract_field_from_block(self, words: List[Dict], block: Dict, 
                                   x_range: Tuple[float, float], 
                                   multi_line: bool = False) -> Optional[str]:
        """
        Extrae un campo dentro de un bloque de item específico.
        
        Args:
            words: Todas las palabras del documento
            block: Diccionario con top_start y top_end del bloque
            x_range: Rango X donde buscar el campo
            multi_line: Si True, permite texto en múltiples líneas
        """
        # Filtrar palabras dentro del bloque y columna
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        column_words = self._get_words_in_column(block_words, x_range)
        
        if not column_words:
            return None
        
        if multi_line:
            # Agrupar por líneas y unir todas
            groups = self._group_words_by_proximity(column_words)
            lines = [self._join_words(group) for group in groups]
            return ' '.join(lines).strip() if lines else None
        else:
            # Tomar solo la primera línea
            groups = self._group_words_by_proximity(column_words)
            return self._join_words(groups[0]) if groups else None
    
    def _extract_descripcion_smart(self, words: List[Dict], block: Dict) -> Optional[str]:
        """
        Extrae descripción de forma inteligente usando height como discriminador.
        La descripción termina cuando aparecen palabras con height=7 (marca).
        """
        # Obtener todas las palabras del bloque en la columna de descripción
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        desc_words = self._get_words_in_column(block_words, self.COL_DESC_X)
        
        if not desc_words:
            return None
        
        # Ordenar por top (verticalmente)
        desc_words.sort(key=lambda w: (w['top'], w['x0']))
        
        # Agrupar por líneas
        lines_groups = self._group_words_by_proximity(desc_words, y_tolerance=2.0)
        
        # Extraer descripción hasta encontrar palabras con height=7 (marca)
        descripcion_lines = []
        for group in lines_groups:
            # Verificar si alguna palabra del grupo tiene height de marca
            has_marca_height = any(self._is_marca_height(w) for w in group)
            
            if has_marca_height:
                # Este renglón ya no es descripción, terminar
                break
            
            # Agregar línea a descripción
            line_text = self._join_words(group)
            if line_text:
                descripcion_lines.append(line_text)
        
        return ' '.join(descripcion_lines).strip() if descripcion_lines else None
    
    def _extract_secondary_fields(self, words: List[Dict], block: Dict) -> Dict[str, Optional[str]]:
        """
        Extrae campos secundarios (marca, modelo, submodelo, serie) usando rangos X precisos.
        - Marca tiene height=7
        - Modelo, submodelo y serie tienen height=8
        """
        # Obtener todas las palabras del bloque
        block_words = [w for w in words if block['top_start'] <= w['top'] < block['top_end']]
        
        # Identificar línea donde termina la descripción (primera aparición de height=7)
        descripcion_end_top = None
        for word in sorted(block_words, key=lambda w: w['top']):
            if self._is_marca_height(word):
                descripcion_end_top = word['top']
                break
        
        # Si no hay palabras con height=7, no hay campos secundarios
        if descripcion_end_top is None:
            return {
                'marca': None,
                'modelo': None,
                'submodelo': None,
                'numero_serie': None
            }
        
        # Filtrar palabras después del fin de descripción
        secondary_words = [w for w in block_words if w['top'] >= descripcion_end_top]
        
        # Inicializar campos
        marca_parts = []
        modelo_parts = []
        submodelo_parts = []
        serie_parts = []
        
        # Procesar cada palabra según su rango X y height
        for word in secondary_words:
            x0 = word['x0']
            text = word['text'].strip()
            height = self._get_word_height(word)
            
            # Marca: rango X de marca Y height=7
            if self._is_in_range(x0, self.COL_MARCA_X) and self._is_marca_height(word):
                marca_parts.append((word['x0'], text))
            
            # Modelo: rango X de modelo Y height=8
            elif self._is_in_range(x0, self.COL_MODELO_X) and self._is_desc_modelo_height(word):
                modelo_parts.append((word['x0'], text))
            
            # Submodelo: rango X de submodelo Y height=8
            elif self._is_in_range(x0, self.COL_SUBMODELO_X) and self._is_desc_modelo_height(word):
                submodelo_parts.append((word['x0'], text))
            
            # Serie: rango X de serie Y height=8
            elif self._is_in_range(x0, self.COL_SERIE_X) and self._is_desc_modelo_height(word):
                serie_parts.append((word['x0'], text))
        
        # Ordenar por x0 y unir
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
        """
        Convierte un string con formato numérico a float.
        Maneja formatos como: 1,234.56 o 1234.56
        """
        if not value_str:
            return None
        
        try:
            # Remover comas y convertir a float
            clean_value = value_str.replace(',', '')
            return float(clean_value)
        except (ValueError, AttributeError):
            return None
    
    def extract_items(self, page_num: int = 0) -> DocumentoCOVE:
        """
        Extrae todos los items de una página del documento COVE y calcula totales.
        
        Args:
            page_num: Número de página (0-indexed)
        
        Returns:
            Objeto DocumentoCOVE con lista de items y totales
        """
        page = self.pdf.pages[page_num]
        words = page.extract_words()
        
        # Detectar bloques de items
        blocks = self._detect_item_blocks(words)
        
        if not blocks:
            return DocumentoCOVE(items=[], total_valor_me=None, total_valor_usd=None)
        
        # Extraer información de cada bloque
        items = []
        total_me = 0.0
        total_usd = 0.0
        
        for block in blocks:
            item = ItemCOVE()
            
            # Consecutivo
            item.consecutivo = block['consecutivo']
            
            # Descripción (usando extracción inteligente con height)
            item.descripcion = self._extract_descripcion_smart(words, block)
            
            # Cantidad
            item.cantidad = self._extract_field_from_block(
                words, block, self.COL_CANT_X
            )
            
            # UMC
            item.umc = self._extract_field_from_block(
                words, block, self.COL_UMC_X
            )
            
            # Precio Unitario
            item.precio_unitario = self._extract_field_from_block(
                words, block, self.COL_PRECIO_X
            )
            
            # Valor ME
            item.valor_me = self._extract_field_from_block(
                words, block, self.COL_VALOR_ME_X
            )
            
            # Valor USD
            item.valor_usd = self._extract_field_from_block(
                words, block, self.COL_VALOR_USD_X
            )
            
            # Campos secundarios (marca, modelo, submodelo, serie)
            secondary = self._extract_secondary_fields(words, block)
            item.marca = secondary['marca']
            item.modelo = secondary['modelo']
            item.submodelo = secondary['submodelo']
            item.numero_serie = secondary['numero_serie']
            
            items.append(item)
            
            # Calcular totales
            valor_me_num = self._parse_numeric_value(item.valor_me)
            valor_usd_num = self._parse_numeric_value(item.valor_usd)
            
            if valor_me_num is not None:
                total_me += valor_me_num
            if valor_usd_num is not None:
                total_usd += valor_usd_num
        
        return DocumentoCOVE(
            items=items,
            total_valor_me=total_me if total_me > 0 else None,
            total_valor_usd=total_usd if total_usd > 0 else None
        )
    
    def extract_all_items(self) -> Dict[int, DocumentoCOVE]:
        """
        Extrae items de todas las páginas del documento.
        
        Returns:
            Diccionario con número de página como clave y DocumentoCOVE como valor
        """
        all_items = {}
        for i, page in enumerate(self.pdf.pages):
            doc = self.extract_items(i)
            if doc.items:
                all_items[i] = doc
        return all_items
    
    def close(self):
        """Cierra el archivo PDF"""
        self.pdf.close()



if __name__ == "__main__":
    import json
    path = r"pdfs/cove.pdf"
    parser = COVEDocumentParser(path)
    document = parser.parse_pdf(path)
    # coors = parser.debug_show_coords(path)
    # print(coors)
    
    print(json.dumps(document, indent=2, ensure_ascii=False))
    print("---------------------------------------------------------------")

    extractor = COVEItemExtractor(path)
    
     # Extraer items de la primera página
    documento = extractor.extract_items(0)
    
    # Mostrar resultados
    for item in documento.items :
        print(f"\n{'='*60}")
        print(f"ITEM #{item.consecutivo}")
        print(f"{'='*60}")
        print(f"Descripción: {item.descripcion}")
        print(f"Cantidad: {item.cantidad}")
        print(f"UMC: {item.umc}")
        print(f"Precio Unit: {item.precio_unitario}")
        print(f"Valor ME: {item.valor_me}")
        print(f"Valor USD: {item.valor_usd}")
        print(f"Marca: {item.marca}")
        print(f"Modelo: {item.modelo}")
        print(f"Submodelo: {item.submodelo}")
        print(f"No. Serie: {item.numero_serie}")
    
    
    print(f"\n{'='*60}")
    print(f"TOTALES")
    print(f"{'='*60}")
    print(f"Total Valor ME: {documento .total_valor_me:,.2f}" if documento .total_valor_me else "Total Valor ME: N/A")
    print(f"Total Valor USD: {documento .total_valor_usd:,.2f}" if documento .total_valor_usd else "Total Valor USD: N/A")
    # Cerrar el archivo
    extractor.close()