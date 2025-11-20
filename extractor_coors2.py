import re
from typing import List, Dict, Any, Optional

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
    
    def parse_document(self, text_data: str) -> Dict[str, Any]:
        """
        Parsea el documento completo y retorna estructura con todos los datos.
        
        Args:
            text_data: String con formato "palabra: x0=X, top=Y"
        
        Returns:
            Diccionario con estructura completa del documento
        """
        # Extraer palabras con coordenadas
        words = self._parse_coordinates(text_data)
        
        # Extraer cada sección
        document = {
            'header': self._extract_header(words),
            'empresa': self._extract_empresa(words),
            'proveedor': self._extract_proveedor(words),
            'factura': self._extract_factura(words),
            'items': self._extract_items(words)
        }
        
        return document
    
    def _parse_coordinates(self, text_data: str) -> List[Dict[str, Any]]:
        """Extrae palabras con sus coordenadas del texto."""
        words = []
        for line in text_data.strip().split('\n'):
            match = re.match(r'(.+?):\s*x0=([\d.]+),\s*top=([\d.]+)', line)
            if match:
                word = match.group(1).strip()
                x0 = float(match.group(2))
                top = float(match.group(3))
                words.append({'text': word, 'x0': x0, 'top': top})
        return words
    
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


# Ejemplo de uso
if __name__ == "__main__":
    import json
    
    # Ejemplo con datos reales
    sample_text = """
    x0=216.4675, top=32.07650000000001
        de: x0=268.2946, top=32.07650000000001
        COVE's: x0=285.5743, top=32.07650000000001
        por: x0=332.3056, top=32.07650000000001
        Glosar: x0=354.8932, top=32.07650000000001
        Pag.: x0=511.8425, top=30.57650000000001
        1: x0=542.5925, top=30.57650000000001
        19/11/2025: x0=522.5925, top=47.91250000000002
        09:32: x0=524.0925, top=59.91250000000002
        a.m.: x0=551.4485, top=59.91250000000002
        Pat:: x0=225.3425, top=66.66250000000002
        3178: x0=246.368, top=66.66250000000002
        Adu:: x0=342.3425, top=66.66250000000002
        160: x0=366.82349999999997, top=66.66250000000002
        CSAAIWIN: x0=28.8425, top=82.51249999999993
        HYOSUNG: x0=23.5925, top=95.99849999999992
        SOLUTIONS: x0=64.7021, top=95.99849999999992
        S.: x0=111.20509999999999, top=95.99849999999992
        DE: x0=120.40319999999998, top=95.99849999999992
        R.L.: x0=133.15329999999997, top=95.99849999999992
        DE: x0=149.07279999999997, top=95.99849999999992
        C.V.: x0=161.82289999999998, top=95.99849999999992
        Referencia:: x0=442.8425, top=95.99849999999992
        M06894/25: x0=502.8425, top=95.99849999999992
        AVENIDA: x0=24.3425, top=105.74849999999992
        PASEO: x0=59.9993, top=105.74849999999992
        DE: x0=88.52589999999998, top=105.74849999999992
        LA: x0=101.22919999999999, top=105.74849999999992
        REFORMA,: x0=112.60450000000002, top=105.74849999999992
        COLONIA: x0=155.1544, top=105.74849999999992
        CUAUHTEMOC,: x0=191.69919999999993, top=105.74849999999992
        NO.: x0=250.94439999999986, top=105.74849999999992
        EXT.: x0=266.5487999999998, top=105.74849999999992
        483,: x0=285.5022999999999, top=105.74849999999992
        NO.: x0=302.23979999999983, top=105.74849999999992
        INT.: x0=317.8441999999999, top=105.74849999999992
        PISO: x0=334.12569999999994, top=105.74849999999992
        24: x0=354.4152, top=105.74849999999992
        2: x0=364.90250000000003, top=105.74849999999992
        ,: x0=371.1527000000001, top=105.74849999999992
        CUAUHTEMOC: x0=375.1789000000001, top=105.74849999999992
        Pedimento:: x0=442.8425, top=104.99849999999992
        5009615: x0=502.8425, top=104.99849999999992
        C.P.: x0=24.3425, top=114.74849999999992
        06500: x0=49.8425, top=114.99849999999992
        R.F.C.: x0=151.0925, top=114.99849999999992
        HSO200602PH2: x0=187.8425, top=114.99849999999992
        Operación:: x0=442.8425, top=113.99849999999992
        IMPORTACIÓN: x0=503.5925, top=113.99849999999992
        Clave: x0=442.8425, top=122.99849999999992
        Ped.:: x0=465.04949999999997, top=122.99849999999992
        A1: x0=502.8425, top=122.99849999999992
        Proveedor: x0=23.5925, top=132.11659999999995
        /: x0=68.43350000000002, top=132.11659999999995
        Destinatario: x0=73.49130000000004, top=132.11659999999995
        HYOSUNG: x0=23.5925, top=139.86659999999995
        TNS: x0=64.1957, top=139.86659999999995
        INC.: x0=81.3853, top=139.86659999999995
        SUSEO: x0=23.5925, top=148.61659999999995
        BLDG,: x0=52.7829, top=148.61659999999995
        NO.: x0=77.9733, top=148.61659999999995
        EXT.: x0=93.72690000000001, top=148.61659999999995
        281,: x0=112.86690000000006, top=148.61659999999995
        NO.: x0=129.7909000000001, top=148.61659999999995
        INT.: x0=145.54450000000014, top=148.61659999999995
        19TH: x0=162.01250000000016, top=148.61659999999995
        FL: x0=182.9285000000002, top=148.61659999999995
        GWANGPYEONG-RO: x0=193.96770000000024, top=148.61659999999995
        GANGNAM-GU,: x0=273.5957000000003, top=148.61659999999995
        SEOUL: x0=331.9605, top=148.61659999999995
        KOR: x0=362.3132999999999, top=148.61659999999995
        C.P.S/N: x0=23.5925, top=157.11659999999995
        TAX: x0=23.5925, top=165.86659999999995
        ID: x0=40.6925, top=165.86659999999995
        1208130675: x0=60.3425, top=165.86659999999995
        Existe: x0=446.5925, top=165.86659999999995
        Vinculación:: x0=471.0107, top=165.86659999999995
        SI: x0=529.8425, top=165.86659999999995
        Factura/Fecha:: x0=25.8425, top=176.4197999999999
        NHMX251024-V-01: x0=84.3425, top=174.9627999999999
        Subdivisión:: x0=499.0925, top=176.4197999999999
        NO: x0=567.3425, top=176.4197999999999
        24/10/2025: x0=237.3425, top=185.4197999999999
        Cert.: x0=499.0925, top=185.4197999999999
        de: x0=518.6854999999999, top=185.4197999999999
        Origen:: x0=529.822, top=185.4197999999999
        NO: x0=567.3425, top=185.4197999999999
        No.: x0=25.8425, top=194.6697999999999
        de: x0=40.5937, top=194.6697999999999
        Exportador:: x0=51.7731, top=194.6697999999999
        Cons: x0=22.0925, top=217.6697999999999
        Descripción: x0=138.3425, top=217.6697999999999
        Cant.: x0=310.8425, top=217.6697999999999
        UMC: x0=330.8185, top=217.6697999999999
        UMC: x0=358.0925, top=217.6697999999999
        Precio: x0=385.0925, top=217.6697999999999
        Unit.: x0=409.4964, top=217.6697999999999
        Valor: x0=451.8425, top=217.6697999999999
        ME: x0=472.25969999999995, top=217.6697999999999
        USD: x0=490.0925, top=217.6697999999999
        Valor: x0=539.5925, top=217.6697999999999
        USD: x0=560.2989, top=217.6697999999999
        Marca: x0=90.3425, top=227.4197999999999
        Modelo: x0=246.8425, top=227.4197999999999
        Submodelo: x0=403.0925, top=227.4197999999999
        No.: x0=491.7175, top=227.4197999999999
        Serie: x0=506.2347, top=227.4197999999999
        /: x0=526.8985, top=227.4197999999999
        No.: x0=531.2691, top=227.4197999999999
        de: x0=545.7863, top=227.4197999999999
        Parte: x0=556.7901999999999, top=227.4197999999999
        1: x0=28.2175, top=237.28199999999993
        CAJEROS: x0=44.5925, top=237.28199999999993
        AUTOMATICOS: x0=82.8117, top=237.28199999999993
        (CON: x0=141.0245, top=237.28199999999993
        SUS: x0=162.57049999999995, top=237.28199999999993
        PARTES: x0=180.34809999999993, top=237.28199999999993
        Y: x0=213.01489999999995, top=237.28199999999993
        ACCESORIOS: x0=220.12769999999995, top=237.28199999999993
        PARA: x0=273.23609999999996, top=237.28199999999993
        38.000: x0=329.0925, top=237.28199999999993
        6: x0=374.3425, top=237.28199999999993
        7,500.00: x0=398.8425, top=237.28199999999993
        285,000.00: x0=479.5925, top=237.28199999999993
        285,000.0000: x0=537.3425, top=237.28199999999993
        SU: x0=44.5925, top=247.78199999999993
        CORRECTO: x0=56.76390000000001, top=247.78199999999993
        Y: x0=101.27010000000001, top=247.78199999999993
        BUEN: x0=108.05370000000002, top=247.78199999999993
        FUNCIONAMIENTO): x0=130.56070000000003, top=247.78199999999993
        HYOSUNG: x0=46.0925, top=256.1339999999999
        MONIMAX: x0=157.0925, top=256.8409999999999
        5700: x0=196.2245, top=256.8409999999999
        EN: x0=480.5925, top=256.8409999999999
        HOJA: x0=493.5211, top=256.8409999999999
        ANEXA: x0=516.4021, top=256.8409999999999
        285,000.00: x0=479.5925, top=267.41189999999995
        285,000.00: x0=548.8425, top=267.41189999999995
        Observaciones: x0=166.9675, top=277.91189999999995
        del: x0=229.68749999999997, top=277.91189999999995
        COVE: x0=244.3675, top=277.91189999999995
        conforme: x0=270.3835, top=277.91189999999995
        a: x0=311.0715, top=277.91189999999995
        la: x0=318.19149999999996, top=277.91189999999995
        regla: x0=327.7594999999999, top=277.91189999999995
        1.9.16: x0=350.4474999999999, top=277.91189999999995
        de: x0=376.4794999999998, top=277.91189999999995
        las: x0=388.7114999999998, top=277.91189999999995
        RCGMCE.: x0=402.95149999999967, top=277.91189999999995
        CASA-CSAAIWIN: x0=505.0925, top=752.4
    """
    
    parser = COVEDocumentParser()
    document = parser.parse_document(sample_text)
    
    print(json.dumps(document, indent=2, ensure_ascii=False))