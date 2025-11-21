import re
from typing import List, Dict, Any, Optional

import pdfplumber

class COVEDocumentParser:
    """
    Parser completo para documentos COVE basado en coordenadas de pdfplumber.
    Extrae encabezado, datos de empresa, proveedor e items.
    """
    
    def __init__(self):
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
        
        # Rangos de coordenadas Y para items
        self.ITEM_HEADER_TOP = 217.67
        self.ITEM_START_TOP = 237.28
        self.ITEM_END_TOP = 270.0
        
        # Rangos X para campos del lado derecho (estáticos)
        self.RIGHT_COLUMN_X = 442  # Inicio de columna derecha
        self.RIGHT_VALUE_X = 502  # Valores de columna derecha
        
        # Rangos X para columnas de items
        self.ITEM_COLUMNS = {
            'cons': (22, 40),
            'descripcion': (40, 310),
            'cantidad': (310, 350),
            'umc': (350, 395),
            'precio_unit': (395, 450),
            'valor_me': (450, 490),
            'valor_usd': (490, 600),
            'marca': (40, 150),
            'modelo': (150, 400),
            'submodelo': (400, 490),
            'serie': (490, 600)
        }
    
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
            'nombre': None,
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
            'numero': None,
            'fecha': None,
            'subdivision': None,
            'cert_origen': None,
            'num_exportador': None
        }
        
        # Número de factura (top ~175)
        factura_words = [w for w in words 
                        if self.FACTURA_TOP[0] <= w['top'] < self.FACTURA_TOP[1] 
                        and w['x0'] < self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(factura_words):
            if w['text'] == 'Factura/Fecha:' and i + 1 < len(factura_words):
                factura['numero'] = factura_words[i + 1]['text']
        
        # Fecha de factura (top ~185)
        fecha_words = [w for w in words 
                      if self.FACTURA_FECHA_TOP[0] <= w['top'] < self.FACTURA_FECHA_TOP[1] 
                      and w['x0'] < self.RIGHT_COLUMN_X]
        
        for w in fecha_words:
            if '/' in w['text'] and len(w['text']) == 10:
                factura['fecha'] = w['text']
        
        # Campos del lado derecho
        right_factura = [w for w in words 
                        if self.FACTURA_TOP[0] <= w['top'] < 200 
                        and w['x0'] >= self.RIGHT_COLUMN_X]
        
        for i, w in enumerate(right_factura):
            if w['text'] == 'Subdivisión:' and i + 1 < len(right_factura):
                factura['subdivision'] = right_factura[i + 1]['text']
            elif w['text'] == 'Origen:' and i + 1 < len(right_factura):
                factura['cert_origen'] = right_factura[i + 1]['text']
        
        # No. de Exportador (top ~195)
        exp_words = [w for w in words if 194 <= w['top'] < 196]
        for i, w in enumerate(exp_words):
            if w['text'] == 'Exportador:' and i + 1 < len(exp_words):
                # Puede estar vacío
                factura['num_exportador'] = exp_words[i + 1]['text'] if i + 1 < len(exp_words) else None
        
        return factura
    
    def _extract_items(self, words: List[Dict]) -> List[Dict[str, Any]]:
        """Extrae los items del documento."""
        items = []
        
        # Filtrar palabras en el rango de items
        item_words = [w for w in words 
                     if self.ITEM_START_TOP <= w['top'] < self.ITEM_END_TOP]
        
        # Agrupar por líneas
        lines = self._group_by_lines(item_words)
        
        current_item = None
        
        for line_top, line_words in sorted(lines.items()):
            # Verificar si es inicio de nuevo item (consecutivo)
            cons_words = [w for w in line_words 
                         if self.ITEM_COLUMNS['cons'][0] <= w['x0'] < self.ITEM_COLUMNS['cons'][1]]
            
            if cons_words and cons_words[0]['text'].isdigit():
                # Guardar item anterior
                if current_item:
                    current_item['descripcion'] = ' '.join(current_item['descripcion'])
                    items.append(current_item)
                
                # Nuevo item
                current_item = {
                    'consecutivo': cons_words[0]['text'],
                    'descripcion': [],
                    'cantidad': None,
                    'umc': None,
                    'precio_unitario': None,
                    'valor_me': None,
                    'valor_usd': None,
                    'marca': None,
                    'modelo': None,
                    'submodelo': None,
                    'numero_serie': None
                }
                
                # Extraer campos de la primera línea
                desc_words = [w for w in line_words 
                            if self.ITEM_COLUMNS['descripcion'][0] <= w['x0'] < self.ITEM_COLUMNS['descripcion'][1]]
                current_item['descripcion'].extend([w['text'] for w in desc_words])
                
                cant_words = [w for w in line_words 
                            if self.ITEM_COLUMNS['cantidad'][0] <= w['x0'] < self.ITEM_COLUMNS['cantidad'][1]]
                if cant_words:
                    current_item['cantidad'] = cant_words[0]['text']
                
                umc_words = [w for w in line_words 
                           if self.ITEM_COLUMNS['umc'][0] <= w['x0'] < self.ITEM_COLUMNS['umc'][1]]
                if umc_words:
                    current_item['umc'] = umc_words[0]['text']
                
                precio_words = [w for w in line_words 
                              if self.ITEM_COLUMNS['precio_unit'][0] <= w['x0'] < self.ITEM_COLUMNS['precio_unit'][1]]
                if precio_words:
                    current_item['precio_unitario'] = ' '.join([w['text'] for w in precio_words])
                
                valor_me_words = [w for w in line_words 
                                if self.ITEM_COLUMNS['valor_me'][0] <= w['x0'] < self.ITEM_COLUMNS['valor_me'][1]]
                if valor_me_words:
                    current_item['valor_me'] = ' '.join([w['text'] for w in valor_me_words])
                
                valor_usd_words = [w for w in line_words 
                                 if self.ITEM_COLUMNS['valor_usd'][0] <= w['x0'] < self.ITEM_COLUMNS['valor_usd'][1]]
                if valor_usd_words:
                    current_item['valor_usd'] = ' '.join([w['text'] for w in valor_usd_words])
            
            elif current_item:
                # Línea de marca/modelo/serie (top ~256-257)
                if 255 <= line_top <= 258:
                    marca_words = [w for w in line_words 
                                 if self.ITEM_COLUMNS['marca'][0] <= w['x0'] < self.ITEM_COLUMNS['marca'][1]]
                    if marca_words:
                        current_item['marca'] = ' '.join([w['text'] for w in marca_words])
                    
                    modelo_words = [w for w in line_words 
                                  if self.ITEM_COLUMNS['modelo'][0] <= w['x0'] < self.ITEM_COLUMNS['modelo'][1]]
                    if modelo_words:
                        current_item['modelo'] = ' '.join([w['text'] for w in modelo_words])
                    
                    submodelo_words = [w for w in line_words 
                                     if self.ITEM_COLUMNS['submodelo'][0] <= w['x0'] < self.ITEM_COLUMNS['submodelo'][1]]
                    if submodelo_words:
                        current_item['submodelo'] = ' '.join([w['text'] for w in submodelo_words])
                    
                    serie_words = [w for w in line_words 
                                 if self.ITEM_COLUMNS['serie'][0] <= w['x0'] < self.ITEM_COLUMNS['serie'][1]]
                    if serie_words:
                        current_item['numero_serie'] = ' '.join([w['text'] for w in serie_words])
                
                # Continuación de descripción (top ~247-248)
                elif 245 <= line_top <= 250:
                    desc_words = [w for w in line_words 
                                if self.ITEM_COLUMNS['descripcion'][0] <= w['x0'] < self.ITEM_COLUMNS['descripcion'][1]]
                    current_item['descripcion'].extend([w['text'] for w in desc_words])
                
                # Línea de totales (top ~267)
                elif 265 <= line_top <= 270:
                    valor_words = [w for w in line_words 
                                 if w['x0'] >= self.ITEM_COLUMNS['valor_me'][0]]
                    if len(valor_words) >= 2:
                        current_item['valor_me'] = valor_words[0]['text']
                        current_item['valor_usd'] = valor_words[1]['text']
        
        # Guardar último item
        if current_item:
            current_item['descripcion'] = ' '.join(current_item['descripcion'])
            items.append(current_item)
        
        return items
    
    def _group_by_lines(self, words: List[Dict], tolerance: float = 1.0) -> Dict[float, List[Dict]]:
        """Agrupa palabras por líneas basándose en coordenadas Y similares."""
        lines = {}
        for word in words:
            found = False
            for line_top in lines.keys():
                if abs(line_top - word['top']) <= tolerance:
                    lines[line_top].append(word)
                    found = True
                    break
            
            if not found:
                lines[word['top']] = [word]
        
        return lines
    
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
            'items': self._extract_items(words)
        }
    
    # Método auxiliar solo para debugging
    def debug_show_coords(self, pdf_path: str) -> str:
        """Solo para debugging - muestra coordenadas en formato legible."""
        words = self._extract_words_from_pdf(pdf_path)
        lines = [f"{w['text']}: x0={w['x0']:.1f}, top={w['top']:.1f}, page={w['page']}" 
                 for w in words]
        return "\n".join(lines)       

# Ejemplo de uso
if __name__ == "__main__":
    import json
    parser = COVEDocumentParser()
    path = r"pdfs/cove xl.pdf"
    document = parser.parse_pdf(path)
    coors = parser.debug_show_coords(path)
    
    print(json.dumps(document, indent=2, ensure_ascii=False))
    # print(coors)