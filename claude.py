import re
import pdfplumber
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime

class COVEExtractor:
    """
    Extractor de información de pedimentos COVE (Certificado de Origen Verificado Electrónicamente)
    """
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.data = {
            'encabezado': {},
            'operacion': {},
            'proveedor': {},
            'factura': {},
            'items': []
        }
    
    def extraer_todo(self) -> Dict:
        """Extrae toda la información del PDF"""
        with pdfplumber.open(self.pdf_path) as pdf:
            texto_completo = ""
            for page in pdf.pages:
                texto_completo += page.extract_text() + "\n"
            
            self._extraer_encabezado(texto_completo)
            self._extraer_operacion(texto_completo)
            self._extraer_proveedor(texto_completo)
            self._extraer_factura(texto_completo)
            self._extraer_items(texto_completo)
        
        return self.data
    
    def _extraer_encabezado(self, texto: str):
        """Extrae información del encabezado"""
        patterns = {
            'referencia': r'Referencia:\s*([A-Z0-9/]+)',
            'rfc': r'R\.F\.C\.\s*([A-Z0-9]+)',
            'cp': r'C\.P\.\s*(\d+)',
            'importador': r'C\.P\.\s*\d+\s*\n(.+?)(?=\n|Pedimento)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, texto)
            if match:
                self.data['encabezado'][key] = match.group(1).strip()
        
        # Extraer dirección (más complejo)
        direccion_match = re.search(
            r'(AVENIDA|CALLE|PASEO).*?(?=\n[A-Z]{3,}\s+[A-Z])',
            texto,
            re.DOTALL
        )
        if direccion_match:
            self.data['encabezado']['direccion'] = direccion_match.group(0).strip()
    
    def _extraer_operacion(self, texto: str):
        """Extrae información de la operación"""
        patterns = {
            'pedimento': r'Pedimento:\s*(\d+)',
            'tipo_operacion': r'Operación:\s*([A-Z]+)',
            'clave_pedimento': r'Clave Ped\.:\s*([A-Z0-9]+)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, texto)
            if match:
                self.data['operacion'][key] = match.group(1).strip()
    
    def _extraer_proveedor(self, texto: str):
        """Extrae información del proveedor"""
        patterns = {
            'nombre': r'Proveedor / Destinatario\s*\n(.+?)(?=\n)',
            'cp': r'Destinatario\s*\n.+?\nC\.P\.\s*([A-Z0-9/]+)',
            'tax_id': r'TAX ID\s*(\d+)',
            'vinculacion': r'Existe Vinculación:\s*(SI|NO)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, texto)
            if match:
                self.data['proveedor'][key] = match.group(1).strip()
        
        # Extraer dirección del proveedor
        dir_prov = re.search(
            r'(SUSEO|BLDG|NO\. EXT\.).*?(?=USD|Factura)',
            texto,
            re.DOTALL
        )
        if dir_prov:
            self.data['proveedor']['direccion'] = dir_prov.group(0).strip()
    
    def _extraer_factura(self, texto: str):
        """Extrae información de factura y certificados"""
        patterns = {
            'moneda': r'Destinatario.*?\n([A-Z]{3})',
            'numero_factura': r'Factura/Fecha:\s*([A-Z0-9-]+)',
            'fecha_factura': r'Factura/Fecha:.*?(\d{2}/\d{2}/\d{4})',
            'subdivision': r'Subdivisión:\s*\n([A-Z]+)',
            'cert_origen': r'Cert\. de Origen:\s*\n([A-Z]+)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, texto)
            if match:
                valor = match.group(1).strip()
                # Convertir fecha si es necesario
                if 'fecha' in key and '/' in valor:
                    try:
                        self.data['factura'][key] = datetime.strptime(valor, '%d/%m/%Y').date()
                    except:
                        self.data['factura'][key] = valor
                else:
                    self.data['factura'][key] = valor
    
    def _extraer_items(self, texto: str):
        """Extrae items/mercancías de forma dinámica"""
        # Buscar el patrón de items (líneas que empiezan con números)
        # Patrón: Cons | Cantidad | Descripción | Valores
        
        # Encontrar la sección de items
        items_section = re.search(
            r'Valor USD.*?(?=Observaciones|$)',
            texto,
            re.DOTALL
        )
        
        if not items_section:
            return
        
        lineas = items_section.group(0).split('\n')
        item_actual = None
        
        for linea in lineas:
            linea = linea.strip()
            if not linea:
                continue
            
            # Detectar inicio de item (línea con número consecutivo al inicio)
            match_item = re.match(r'^(\d+)\s+(\d+\.?\d*)\s+(\d+)', linea)
            if match_item:
                if item_actual:
                    self.data['items'].append(item_actual)
                
                item_actual = {
                    'consecutivo': match_item.group(1),
                    'cantidad': float(match_item.group(2)),
                    'umc': match_item.group(3),
                    'descripcion': '',
                    'precio_unitario': 0.0,
                    'valor_usd': 0.0,
                    'valor_mex': 0.0,
                    'marca': '',
                    'modelo': ''
                }
            
            # Extraer descripción (líneas de texto largo)
            elif item_actual and re.search(r'[A-Z]{3,}.*[A-Z]', linea):
                if not item_actual['descripcion']:
                    item_actual['descripcion'] = linea
                else:
                    item_actual['descripcion'] += ' ' + linea
            
            # Extraer marca
            elif 'HYOSUNG' in linea or re.match(r'^[A-Z]{3,}$', linea):
                if item_actual and not item_actual['marca']:
                    item_actual['marca'] = linea
            
            # Extraer modelo
            elif 'MONIMAX' in linea or re.search(r'\d{4}', linea):
                if item_actual and not item_actual['modelo']:
                    item_actual['modelo'] = linea
            
            # Extraer valores monetarios
            valores = re.findall(r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', linea)
            if valores and item_actual:
                # Convertir valores a float
                valores_float = [float(v.replace(',', '')) for v in valores]
                if len(valores_float) >= 2:
                    item_actual['precio_unitario'] = valores_float[0]
                    item_actual['valor_usd'] = valores_float[1]
                    if len(valores_float) >= 3:
                        item_actual['valor_mex'] = valores_float[2]
        
        # Agregar último item
        if item_actual:
            self.data['items'].append(item_actual)
    
    def to_dict(self) -> Dict:
        """Retorna los datos como diccionario"""
        return self.data
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convierte los items a DataFrame para análisis"""
        if not self.data['items']:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.data['items'])
        # Agregar información de contexto
        df['pedimento'] = self.data['operacion'].get('pedimento', '')
        df['proveedor'] = self.data['proveedor'].get('nombre', '')
        df['factura'] = self.data['factura'].get('numero_factura', '')
        
        return df
    
    def to_json(self, output_path: Optional[str] = None) -> str:
        """Exporta a JSON"""
        import json
        
        # Convertir fechas a string para JSON
        data_serializable = self.data.copy()
        if 'fecha_factura' in data_serializable['factura']:
            fecha = data_serializable['factura']['fecha_factura']
            if hasattr(fecha, 'isoformat'):
                data_serializable['factura']['fecha_factura'] = fecha.isoformat()
        
        json_str = json.dumps(data_serializable, indent=2, ensure_ascii=False)
        
        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(json_str)
        
        return json_str
    
    def to_excel(self, output_path: str):
        """Exporta a Excel con múltiples hojas"""
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # Hoja de items
            df_items = self.to_dataframe()
            if not df_items.empty:
                df_items.to_excel(writer, sheet_name='Items', index=False)
            
            # Hoja de información general
            info_general = {
                'Campo': [],
                'Valor': []
            }
            
            for seccion, datos in self.data.items():
                if seccion != 'items':
                    for k, v in datos.items():
                        info_general['Campo'].append(f"{seccion}_{k}")
                        info_general['Valor'].append(str(v))
            
            df_info = pd.DataFrame(info_general)
            df_info.to_excel(writer, sheet_name='Información General', index=False)


# Ejemplo de uso
if __name__ == "__main__":
    # Inicializar extractor
    extractor = COVEExtractor(r"pdfs/cove.pdf")
    
    # Extraer datos
    datos = extractor.extraer_todo()
    
    # Mostrar resultados
    print("=" * 50)
    print("INFORMACIÓN EXTRAÍDA")
    print("=" * 50)
    
    print("\n📋 ENCABEZADO:")
    for k, v in datos['encabezado'].items():
        print(f"  {k}: {v}")
    
    print("\n📦 OPERACIÓN:")
    for k, v in datos['operacion'].items():
        print(f"  {k}: {v}")
    
    print("\n🏢 PROVEEDOR:")
    for k, v in datos['proveedor'].items():
        print(f"  {k}: {v}")
    
    print("\n📄 FACTURA:")
    for k, v in datos['factura'].items():
        print(f"  {k}: {v}")
    
    print(f"\n📊 ITEMS ENCONTRADOS: {len(datos['items'])}")
    for i, item in enumerate(datos['items'], 1):
        print(f"\n  Item {i}:")
        for k, v in item.items():
            print(f"    {k}: {v}")
    
    # Exportar a diferentes formatos
    print("\n💾 Exportando datos...")
    
    # JSON
    extractor.to_json("cove_data.json")
    print("  ✓ JSON guardado: cove_data.json")
    
    # Excel
    extractor.to_excel("cove_data.xlsx")
    print("  ✓ Excel guardado: cove_data.xlsx")
    
    # DataFrame
    df = extractor.to_dataframe()
    print(f"\n📊 DataFrame creado con {len(df)} registros")
    print(df.head())
    
# extractor = COVEExtractor(r"pdfs/cove.pdf")
# datos = extractor.extraer_todo()

# # Exportar
# extractor.to_json("salida.json")