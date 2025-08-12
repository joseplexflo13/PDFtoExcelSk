import camelot
import pandas as pd
import PyPDF2
import os
import re
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox
from tabulate import tabulate

def procesar_fecha(fecha_str):
    """
    Procesa una fecha y la convierte al formato adecuado
    """
    try:
        # Limpiar la fecha
        fecha_limpia = fecha_str.strip()
        
        # Manejar diferentes formatos de fecha
        if '/' in fecha_limpia:
            partes = fecha_limpia.split('/')
            if len(partes) == 3:
                mes, dia, año = partes
                
                # Normalizar año (agregar 20 si es de 2 dígitos)
                if len(año) == 2:
                    año = '20' + año
                
                # Crear fecha en formato MM/DD/YYYY
                fecha_formateada = f"{mes.zfill(2)}/{dia.zfill(2)}/{año}"
                return fecha_formateada
        
        # Si no se puede procesar, devolver la fecha original
        return fecha_limpia
        
    except Exception as e:
        print(f"DEBUG: Error procesando fecha '{fecha_str}': {e}")
        return fecha_str

def extraer_caseqty_color_desde_celda(celda_completa):
    """
    Extrae CASEQTY y COLR CODE desde una celda que contiene fecha y otros datos
    """
    caseqty = ""
    colr_code = ""
    
    if not celda_completa:
        return caseqty, colr_code
    
    texto = str(celda_completa).strip()
    print(f"DEBUG: Analizando celda para CASEQTY y COLOR: '{texto}'")
    
    # Buscar CASEQTY - número que sigue a patrones como "CTN", "CASE", "QTY", o número standalone
    patterns_caseqty = [
        r'CTN[:\s]*(\d+)',
        r'CASE[:\s]*(\d+)',
        r'QTY[:\s]*(\d+)',
        r'CASEQTY[:\s]*(\d+)',
        r'\b(\d{1,3})\b(?!\d)'  # Números de 1-3 dígitos standalone
    ]
    
    for pattern in patterns_caseqty:
        match = re.search(pattern, texto, re.IGNORECASE)
        if match:
            caseqty = match.group(1)
            print(f"DEBUG: CASEQTY encontrado: {caseqty}")
            break
    
    # Buscar COLR CODE - patrones alfanuméricos típicos de códigos de color
    patterns_color = [
        r'COLR[:\s]*([A-Z0-9]+)',
        r'COLOR[:\s]*([A-Z0-9]+)',
        r'\b([A-Z]{2,4}\d{0,3})\b',  # Código como BLK, WHT, BLU123, etc.
        r'\b([A-Z]+)\b(?=\s|$)',     # Palabras en mayúsculas al final
    ]
    
    for pattern in patterns_color:
        matches = re.findall(pattern, texto, re.IGNORECASE)
        for match in matches:
            # Filtrar códigos que no sean fechas ni números puros
            if not re.match(r'^\d+$', match) and not re.match(r'^\d{1,2}/\d{1,2}/\d{2,4}$', match):
                colr_code = match.upper()
                print(f"DEBUG: COLOR CODE encontrado: {colr_code}")
                break
        if colr_code:
            break
    
    # Si no encontramos color, buscar palabras al final de la celda
    if not colr_code:
        words = texto.split()
        for word in reversed(words):  # Buscar desde el final
            word_clean = re.sub(r'[^\w]', '', word).upper()
            if len(word_clean) >= 2 and not word_clean.isdigit():
                colr_code = word_clean
                print(f"DEBUG: COLOR CODE (fallback): {colr_code}")
                break
    
    return caseqty, colr_code

def extraer_metadatos_pypdf2(pdf_path):
    """
    Extrae metadatos (PO No, Style) usando PyPDF2
    """
    try:
        with open(pdf_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            texto_completo = ""
            for page in reader.pages:
                texto_completo += page.extract_text()
        
        # Extraer PO No (ORDER #)
        match_po = re.search(r'ORDER #\s*(\d+)', texto_completo)
        po_no = match_po.group(1) if match_po else ''
        
        # Extraer Style (Style #)
        match_style = re.search(r'Style #\s*([A-Za-z0-9\-]+)', texto_completo)
        style = match_style.group(1) if match_style else ''
        
        # Extraer fecha del documento si está disponible
        match_fecha = re.search(r'Order Date:\s*(\d{2}/\d{2}/\d{4})', texto_completo)
        fecha_orden = match_fecha.group(1) if match_fecha else ''
        
        print(f"DEBUG: Metadatos extraídos - PO: {po_no}, Style: {style}, Fecha: {fecha_orden}")
        
        return {
            'po_no': po_no,
            'style': style,
            'fecha_orden': fecha_orden,
            'texto_completo': texto_completo
        }
        
    except Exception as e:
        print(f"Error extrayendo metadatos: {e}")
        return {'po_no': '', 'style': '', 'fecha_orden': '', 'texto_completo': ''}

def detectar_encabezado_desde_texto(texto_completo):
    """
    Detecta el encabezado de tallas desde el texto completo del PDF
    """
    print("DEBUG: Buscando encabezado de tallas en el texto del PDF...")
    
    lineas = texto_completo.splitlines()
    tallas_validas = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', 'XXL', '3XL', 'XXXL']
    
    for idx, linea in enumerate(lineas):
        # Normalizar XXL -> 2XL y XXXL -> 3XL
        linea_normalizada = re.sub(r'\bXXXL\b', '3XL', linea)
        linea_normalizada = re.sub(r'\bXXL\b', '2XL', linea_normalizada)
        
        # Buscar líneas que contengan múltiples tallas
        tallas_encontradas = []
        for talla in tallas_validas:
            if re.search(rf'\b{talla}\b', linea_normalizada):
                tallas_encontradas.append(talla)
        
        # Si encontramos al menos 3 tallas en una línea, es probable que sea el encabezado
        if len(tallas_encontradas) >= 3:
            print(f"DEBUG: Encabezado encontrado en línea {idx}: '{linea.strip()}'")
            print(f"DEBUG: Tallas detectadas: {tallas_encontradas}")
            
            # Extraer el orden exacto de las tallas en la línea
            tallas_ordenadas = []
            posiciones = []
            
            for talla in ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']:
                match = re.search(rf'\b{talla}\b', linea_normalizada)
                if match:
                    posiciones.append((talla, match.start()))
            
            # Ordenar por posición en la línea
            posiciones.sort(key=lambda x: x[1])
            tallas_ordenadas = [t[0] for t in posiciones]
            
            print(f"DEBUG: Orden de tallas: {tallas_ordenadas}")
            return tallas_ordenadas
    
    print("DEBUG: No se encontró encabezado de tallas en el texto")
    return ['S', 'M', 'L', 'XL', '2XL', '3XL']  # Fallback

def mapear_columnas_por_contenido(df, tallas_esperadas):
    """
    Mapea las columnas de la tabla basándose en posiciones fijas
    Col4=XXS, Col5=XS, Col6=S, Col7=M, Col8=L, Col9=XL, Col10=2XL, Col11=3XL
    """
    print("DEBUG: Mapeando columnas por posición fija...")
    
    # Mapeo fijo basado en posiciones de columnas
    tallas_map = {
        4: 'XXS',   # col4
        5: 'XS',    # col5  
        6: 'S',     # col6
        7: 'M',     # col7
        8: 'L',     # col8
        9: 'XL',    # col9
        10: '2XL',  # col10 (XXL)
        11: '3XL'   # col11 (XXXL)
    }
    
    # Verificar que las columnas existen en el DataFrame
    columnas_disponibles = len(df.columns)
    tallas_map_filtrado = {}
    
    for col_idx, talla in tallas_map.items():
        if col_idx < columnas_disponibles:
            tallas_map_filtrado[col_idx] = talla
        else:
            print(f"DEBUG: Columna {col_idx} ({talla}) no existe en la tabla (solo hay {columnas_disponibles} columnas)")
    
    print(f"DEBUG: Mapeo fijo de columnas a tallas: {tallas_map_filtrado}")
    return tallas_map_filtrado

def extraer_po_style_desde_fila(row, fecha_completa):
    """
    Extrae PO No y Style dinámicamente desde la fila actual
    """
    po_no = ""
    style = ""
    
    # Convertir toda la fila a lista de strings para análisis
    valores_fila = []
    for cell in row.values:
        val_str = str(cell).strip()
        if val_str and val_str != 'nan':
            valores_fila.append(val_str)
    
    # También analizar la celda completa que contiene la fecha
    if fecha_completa:
        valores_fila.append(fecha_completa)
    
    print(f"DEBUG: Analizando fila para PO/Style: {valores_fila}")
    
    # Buscar patrones de PO No (números de orden de 7-8 dígitos)
    for valor in valores_fila:
        match_po = re.search(r'\b(\d{7,8})\b', valor)
        if match_po:
            po_no = match_po.group(1)
            print(f"DEBUG: PO No encontrado: {po_no}")
            break
    
    # Buscar patrones de Style (códigos que empiecen con TP)
    for valor in valores_fila:
        match_style = re.search(r'\b(TP\d+[A-Z]*)\b', valor)
        if match_style:
            style = match_style.group(1)
            print(f"DEBUG: Style encontrado: {style}")
            break
    
    return po_no, style

def extraer_po_style_desde_tabla(table_df):
    """
    Extrae PO No y Style dinámicamente desde la tabla actual de Camelot
    """
    po_no = ""
    style = ""
    
    print(f"DEBUG: Buscando PO No y Style en tabla de {len(table_df)} filas")
    
    # Analizar todas las celdas de la tabla
    for row_idx in range(len(table_df)):
        for col_idx in range(len(table_df.columns)):
            try:
                cell_value = str(table_df.iloc[row_idx, col_idx]).strip()
                
                if cell_value and cell_value != 'nan':
                    # Buscar ORDER # o PO No
                    if not po_no:
                        match_order = re.search(r'ORDER\s*#?\s*(\d{7,8})', cell_value, re.IGNORECASE)
                        if match_order:
                            po_no = match_order.group(1)
                            print(f"DEBUG: PO No encontrado en tabla fila {row_idx}, col {col_idx}: {po_no}")
                        else:
                            # Buscar solo números de 7-8 dígitos como PO
                            match_po = re.search(r'\b(\d{7,8})\b', cell_value)
                            if match_po:
                                po_no = match_po.group(1)
                                print(f"DEBUG: PO No (número) encontrado en tabla fila {row_idx}, col {col_idx}: {po_no}")
                    
                    # Buscar Style #
                    if not style:
                        match_style_hash = re.search(r'Style\s*#?\s*([A-Za-z0-9\-]+)', cell_value, re.IGNORECASE)
                        if match_style_hash:
                            style = match_style_hash.group(1)
                            print(f"DEBUG: Style encontrado en tabla fila {row_idx}, col {col_idx}: {style}")
                        else:
                            # Buscar patrones de Style (códigos que empiecen con TP)
                            match_style_tp = re.search(r'\b(TP\d+[A-Z]*)\b', cell_value)
                            if match_style_tp:
                                style = match_style_tp.group(1)
                                print(f"DEBUG: Style (TP pattern) encontrado en tabla fila {row_idx}, col {col_idx}: {style}")
                
                # Si ya encontramos ambos, podemos parar
                if po_no and style:
                    break
            except Exception as e:
                continue
        
        if po_no and style:
            break
    
    print(f"DEBUG: Metadatos extraídos de tabla - PO: {po_no}, Style: {style}")
    return po_no, style

def extraer_metadatos_por_pagina_pypdf2(pdf_path):
    """
    Extrae metadatos (PO No, Style) de cada página usando PyPDF2
    """
    metadatos_por_pagina = []
    
    try:
        with open(pdf_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            
            print(f"DEBUG: PDF tiene {len(reader.pages)} páginas")
            
            for page_num, page in enumerate(reader.pages):
                texto_pagina = page.extract_text()
                
                # Extraer PO No (ORDER #)
                match_po = re.search(r'ORDER\s*#?\s*(\d{7,9})', texto_pagina, re.IGNORECASE)
                po_no = match_po.group(1) if match_po else ''
                
                # Extraer Style (Style #)
                match_style = re.search(r'Style\s*#?\s*([A-Za-z0-9\-]+)', texto_pagina, re.IGNORECASE)
                style = match_style.group(1) if match_style else ''
                
                # Si no encuentra con "Style #", buscar patrones TP
                if not style:
                    match_style_tp = re.search(r'\b(TP\d+[A-Z]*)\b', texto_pagina)
                    style = match_style_tp.group(1) if match_style_tp else ''
                
                # Extraer fecha del documento si está disponible
                match_fecha = re.search(r'Order Date:\s*(\d{1,2}/\d{1,2}/\d{2,4})', texto_pagina)
                fecha_orden = match_fecha.group(1) if match_fecha else ''
                
                metadatos_pagina = {
                    'pagina': page_num + 1,
                    'po_no': po_no,
                    'style': style,
                    'fecha_orden': fecha_orden,
                    'texto_pagina': texto_pagina
                }
                
                metadatos_por_pagina.append(metadatos_pagina)
                print(f"DEBUG: Página {page_num + 1} - PO: '{po_no}', Style: '{style}'")
            
            # Obtener también el texto completo para detectar tallas
            texto_completo = ""
            for page in reader.pages:
                texto_completo += page.extract_text() + "\n"
                
        return {
            'metadatos_por_pagina': metadatos_por_pagina,
            'texto_completo': texto_completo
        }
        
    except Exception as e:
        print(f"ERROR: Error extrayendo metadatos por página: {e}")
        return {
            'metadatos_por_pagina': [],
            'texto_completo': ''
        }

def mapear_tablas_a_paginas_y_metadatos(tables, metadatos_por_pagina):
    """
    Mapea cada tabla de Camelot con los metadatos de su página correspondiente
    """
    mapeo_tabla_metadatos = {}
    
    for i, table in enumerate(tables):
        pagina_tabla = table.page
        
        # Buscar los metadatos de esta página
        metadatos_tabla = None
        for meta in metadatos_por_pagina:
            if meta['pagina'] == pagina_tabla:
                metadatos_tabla = meta
                break
        
        # Si no encontramos metadatos específicos, usar fallback
        if not metadatos_tabla:
            if metadatos_por_pagina:
                # Usar la página más cercana anterior
                metadatos_tabla = metadatos_por_pagina[min(pagina_tabla - 1, len(metadatos_por_pagina) - 1)]
                print(f"DEBUG: Tabla {i} en página {pagina_tabla} - usando metadatos de página {metadatos_tabla['pagina']} como fallback")
            else:
                metadatos_tabla = {
                    'pagina': pagina_tabla,
                    'po_no': '',
                    'style': '',
                    'fecha_orden': ''
                }
                print(f"DEBUG: Tabla {i} en página {pagina_tabla} - sin metadatos disponibles")
        
        mapeo_tabla_metadatos[i] = {
            'table': table,
            'metadatos': metadatos_tabla,
            'pagina_tabla': pagina_tabla
        }
        
        print(f"DEBUG: Tabla {i} mapeada - Página: {pagina_tabla}, PO: '{metadatos_tabla['po_no']}', Style: '{metadatos_tabla['style']}'")
    
    return mapeo_tabla_metadatos

def procesar_tabla_con_metadatos_asignados(table, metadatos, tallas_orden, pdf_path):
    """
    Procesa una tabla de Camelot usando metadatos específicos asignados
    """
    df = table.df
    print(f"\nDEBUG: === PROCESANDO TABLA CON METADATOS ASIGNADOS ===")
    print(f"DEBUG: Tabla de {len(df)} filas x {len(df.columns)} columnas")
    print(f"DEBUG: Metadatos asignados - Página: {metadatos['pagina']}, PO: '{metadatos['po_no']}', Style: '{metadatos['style']}'")
    
    # Mapear columnas basándose en posiciones fijas
    tallas_map = mapear_columnas_por_contenido(df, tallas_orden)
    
    if not tallas_map:
        print("DEBUG: No se pudo mapear columnas de tallas")
        return []
    
    datos_extraidos = []
    columnas_finales = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']
    
    # Procesar todas las filas como datos
    for row_idx in range(len(df)):
        row = df.iloc[row_idx]
        
        # Extraer fecha desde col2
        fecha_encontrada = None
        fecha_completa = None
        
        if len(row) > 2:
            valor_col2 = str(row.iloc[2]).strip()
            # Buscar patrón de fecha en col2
            match_fecha = re.search(r'(\d{1,4}\/\d{1,2}\/\d{2,4})', valor_col2)
            if match_fecha:
                fecha_encontrada = match_fecha.group(1)
                fecha_completa = valor_col2
                print(f"DEBUG: Fila {row_idx} - Fecha encontrada: '{fecha_encontrada}'")
        
        if not fecha_encontrada:
            print(f"DEBUG: Fila {row_idx} no contiene fecha válida en col2, saltando")
            continue
        
        # Procesar fecha
        xf_dt = procesar_fecha(fecha_encontrada)
        
        # Extraer CASEQTY y COLR CODE desde col2
        caseqty, colr_code = extraer_caseqty_color_desde_celda(fecha_completa)
        
        if not colr_code:
            print(f"DEBUG: Fila {row_idx} - No se encontró código de color, saltando")
            continue
        
        # Extraer valores de tallas usando el mapeo fijo
        tallas_dict = {t: 0 for t in columnas_finales}
        
        for col_idx, talla in tallas_map.items():
            if col_idx < len(row):
                try:
                    valor_celda = str(row.iloc[col_idx]).strip()
                    if valor_celda and valor_celda != 'nan' and valor_celda.isdigit():
                        tallas_dict[talla] = int(valor_celda)
                        print(f"DEBUG: Fila {row_idx} - Col{col_idx} ({talla}): {valor_celda}")
                except (ValueError, IndexError):
                    pass
        
        # Crear fila de datos usando los metadatos asignados
        fila = {
            'PO No': metadatos['po_no'],
            'Style': metadatos['style'],
            'XF DT': xf_dt,
            'CASEQTY': caseqty,
            'COLR CODE': colr_code,
            'XXS': tallas_dict['XXS'],
            'XS': tallas_dict['XS'],
            'S': tallas_dict['S'],
            'M': tallas_dict['M'],
            'L': tallas_dict['L'],
            'XL': tallas_dict['XL'],
            '2XL': tallas_dict['2XL'],
            '3XL': tallas_dict['3XL'],
            'URL PDF': pdf_path
        }
        
        datos_extraidos.append(fila)
        print(f"DEBUG: Fila {row_idx} agregada - PO: '{metadatos['po_no']}', Style: '{metadatos['style']}', Color: '{colr_code}'")
    
    print(f"DEBUG: Tabla procesada - {len(datos_extraidos)} filas extraídas")
    return datos_extraidos

def extraer_tablas_con_mapeo_pagina_metadatos(pdf_path):
    """
    Función principal que combina PyPDF2 (metadatos por página) + Camelot (tablas)
    """
    datos_extraidos = []
    
    try:
        print(f"\nDEBUG: === INICIANDO EXTRACCIÓN HÍBRIDA ===")
        print(f"DEBUG: Archivo: {os.path.basename(pdf_path)}")
        
        # PASO 1: Extraer metadatos por página con PyPDF2
        print(f"\nDEBUG: PASO 1 - Extrayendo metadatos por página con PyPDF2...")
        resultado_pypdf2 = extraer_metadatos_por_pagina_pypdf2(pdf_path)
        metadatos_por_pagina = resultado_pypdf2['metadatos_por_pagina']
        texto_completo = resultado_pypdf2['texto_completo']
        
        if not metadatos_por_pagina:
            print("ERROR: No se pudieron extraer metadatos por página")
            return []
        
        # PASO 2: Detectar orden de tallas
        print(f"\nDEBUG: PASO 2 - Detectando orden de tallas...")
        tallas_orden = detectar_encabezado_desde_texto(texto_completo)
        
        # PASO 3: Extraer tablas con Camelot
        print(f"\nDEBUG: PASO 3 - Extrayendo tablas con Camelot...")
        try:
            tables = camelot.read_pdf(pdf_path, pages='all', flavor='lattice')
            print(f"DEBUG: Camelot (lattice) encontró {len(tables)} tablas")
        except:
            try:
                tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')
                print(f"DEBUG: Camelot (stream) encontró {len(tables)} tablas")
            except Exception as e:
                print(f"ERROR: No se pudieron extraer tablas con Camelot: {e}")
                return []
        
        if not tables:
            print("ERROR: No se encontraron tablas en el PDF")
            return []
        
        # PASO 4: Mapear tablas a metadatos de página
        print(f"\nDEBUG: PASO 4 - Mapeando tablas a metadatos de página...")
        mapeo_tabla_metadatos = mapear_tablas_a_paginas_y_metadatos(tables, metadatos_por_pagina)
        
        # PASO 5: Mostrar todas las tablas extraídas
        print(f"\n{'#'*80}")
        print(f"VISUALIZACIÓN DE TABLAS EXTRAÍDAS")
        print(f"{'#'*80}")
        
        for i, tabla_info in mapeo_tabla_metadatos.items():
            table = tabla_info['table']
            metadatos = tabla_info['metadatos']
            print(f"\nTabla {i} - Página {tabla_info['pagina_tabla']} - PO: '{metadatos['po_no']}' - Style: '{metadatos['style']}'")
            mostrar_tabla_en_terminal(table, i)
        
        print(f"\n{'#'*80}")
        print(f"FIN DE VISUALIZACIÓN")
        print(f"{'#'*80}")
        
        # PASO 6: Procesar cada tabla con sus metadatos asignados
        print(f"\nDEBUG: PASO 6 - Procesando tablas con metadatos asignados...")
        
        for i, tabla_info in mapeo_tabla_metadatos.items():
            table = tabla_info['table']
            metadatos = tabla_info['metadatos']
            
            print(f"\nDEBUG: === PROCESANDO TABLA {i} ===")
            print(f"DEBUG: Accuracy: {table.accuracy}")
            
            # Procesar tabla con umbral mínimo
            if table.accuracy > 30:
                datos_tabla = procesar_tabla_con_metadatos_asignados(
                    table, metadatos, tallas_orden, pdf_path
                )
                if datos_tabla:
                    datos_extraidos.extend(datos_tabla)
                    print(f"DEBUG: ✓ Tabla {i} procesada: {len(datos_tabla)} filas con PO='{metadatos['po_no']}', Style='{metadatos['style']}'")
                else:
                    print(f"DEBUG: ⚠ Tabla {i} no generó datos válidos")
            else:
                print(f"DEBUG: ✗ Tabla {i} descartada por baja precisión: {table.accuracy}")
        
        print(f"\nDEBUG: === RESUMEN FINAL ===")
        print(f"DEBUG: Total tablas procesadas: {len(mapeo_tabla_metadatos)}")
        print(f"DEBUG: Total filas extraídas: {len(datos_extraidos)}")
        
        return datos_extraidos
        
    except Exception as e:
        print(f"ERROR: Error en extracción híbrida: {e}")
        import traceback
        traceback.print_exc()
        return []

def mostrar_tabla_en_terminal(table, indice):
    """
    Muestra una tabla en la terminal de forma legible
    """
    print(f"\n--- TABLA {indice} (Página {table.page}, Accuracy: {table.accuracy:.2f}) ---")
    df = table.df
    
    # Mostrar solo las primeras 5 filas para no saturar la terminal
    filas_mostrar = min(5, len(df))
    
    if len(df) > 0:
        # Usar tabulate para mostrar la tabla de forma legible
        try:
            tabla_str = tabulate(df.head(filas_mostrar), headers=df.columns, tablefmt='grid', showindex=True)
            print(tabla_str)
        except:
            # Fallback si tabulate falla
            print(df.head(filas_mostrar).to_string())
        
        if len(df) > filas_mostrar:
            print(f"... (mostrando {filas_mostrar} de {len(df)} filas)")
    else:
        print("Tabla vacía")
    
    print("-" * 80)

def guardar_en_excel(datos, filename):
    """
    Guarda los datos en Excel con formato mejorado y hipervínculo al PDF
    """
    if not datos:
        messagebox.showwarning("Advertencia", "No se encontraron datos para guardar")
        return
    
    columnas_orden = [
        'PO No', 'Style', 'XF DT', 'CASEQTY', 'COLR CODE',
        'XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL'
    ]
    
    df = pd.DataFrame(datos)
    
    # Agregar columna TT con la suma de todas las tallas
    df['TT'] = df['XXS'] + df['XS'] + df['S'] + df['M'] + df['L'] + df['XL'] + df['2XL'] + df['3XL']
    
    # Reordenar columnas incluyendo URL PDF al final
    columnas_orden.extend(['TT', 'URL PDF'])
    
    # Solo incluir columnas que existen en el DataFrame
    columnas_finales = [col for col in columnas_orden if col in df.columns]
    df = df[columnas_finales]
    
    # Crear el archivo Excel con formato
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
        
        # Obtener la hoja de trabajo para ajustar anchos y agregar hipervínculos
        worksheet = writer.sheets['Sheet1']
        
        # Ajustar ancho de columnas
        worksheet.column_dimensions['A'].width = 10  # PO No
        worksheet.column_dimensions['B'].width = 12  # Style
        worksheet.column_dimensions['C'].width = 12  # XF DT
        worksheet.column_dimensions['D'].width = 15  # CASEQTY
        worksheet.column_dimensions['E'].width = 12  # COLR CODE
        # Columnas de tallas F-M (width 8)
        for col in ['F', 'G', 'H', 'I', 'J', 'K', 'L', 'M']:
            worksheet.column_dimensions[col].width = 8
        worksheet.column_dimensions['N'].width = 8   # TT
        worksheet.column_dimensions['O'].width = 40  # URL PDF
        
        # Agregar hipervínculos para cada celda de URL PDF
        if 'URL PDF' in df.columns:
            url_col_index = df.columns.get_loc('URL PDF') + 1  # +1 porque Excel es 1-indexado
            
            for row_num in range(2, len(df) + 2):  # Empezar desde fila 2 (después del encabezado)
                pdf_path = df.iloc[row_num - 2]['URL PDF']  # Obtener la ruta del PDF
                pdf_filename = os.path.basename(pdf_path)   # Solo el nombre del archivo
                
                # Crear hipervínculo
                cell = worksheet.cell(row=row_num, column=url_col_index)
                cell.value = pdf_filename
                cell.hyperlink = pdf_path
                cell.style = "Hyperlink"
    
    print(f"DEBUG: Archivo guardado con hipervínculos: {filename}")
    
    try:
        os.startfile(filename)
    except Exception as e:
        print(f"No se pudo abrir el archivo automáticamente: {e}")

def procesar_tabla_camelot_mejorada(table, metadatos_globales, tallas_orden, pdf_path):
    """
    Procesa una tabla extraída por Camelot con extracción dinámica de metadatos por tabla
    """
    df = table.df
    print(f"DEBUG: Procesando tabla de {len(df)} filas x {len(df.columns)} columnas")
    
    # EXTRAER METADATOS ESPECÍFICOS DE ESTA TABLA
    po_no_tabla, style_tabla = extraer_po_style_desde_tabla(df)
    
    # Usar metadatos de la tabla si se encontraron, sino usar los globales como fallback
    po_no_final = po_no_tabla if po_no_tabla else metadatos_globales['po_no']
    style_final = style_tabla if style_tabla else metadatos_globales['style']
    
    print(f"DEBUG: Metadatos finales para esta tabla - PO: {po_no_final}, Style: {style_final}")
    
    # Mapear columnas basándose en posiciones fijas
    tallas_map = mapear_columnas_por_contenido(df, tallas_orden)
    
    if not tallas_map:
        print("DEBUG: No se pudo mapear columnas de tallas")
        return []
    
    datos_extraidos = []
    columnas_finales = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']
    
    # Procesar todas las filas como datos
    for row_idx in range(len(df)):
        row = df.iloc[row_idx]
        
        # Extraer fecha desde col2
        fecha_encontrada = None
        fecha_completa = None
        
        if len(row) > 2:
            valor_col2 = str(row.iloc[2]).strip()
            # Buscar patrón de fecha en col2
            match_fecha = re.search(r'(\d{1,4}\/\d{1,2}\/\d{2,4})', valor_col2)
            if match_fecha:
                fecha_encontrada = match_fecha.group(1)
                fecha_completa = valor_col2
        
        if not fecha_encontrada:
            continue
        
        # Procesar fecha
        xf_dt = procesar_fecha(fecha_encontrada)
        
        # Extraer CASEQTY y COLR CODE desde col2
        caseqty, colr_code = extraer_caseqty_color_desde_celda(fecha_completa)
        
        if not colr_code:
            continue
        
        # Extraer valores de tallas usando el mapeo fijo
        tallas_dict = {t: 0 for t in columnas_finales}
        
        for col_idx, talla in tallas_map.items():
            if col_idx < len(row):
                try:
                    valor_celda = str(row.iloc[col_idx]).strip()
                    if valor_celda and valor_celda != 'nan' and valor_celda.isdigit():
                        tallas_dict[talla] = int(valor_celda)
                except (ValueError, IndexError):
                    pass
        
        # Crear fila de datos con metadatos de la tabla actual
        fila = {
            'PO No': po_no_final,
            'Style': style_final,
            'XF DT': xf_dt,
            'CASEQTY': caseqty,
            'COLR CODE': colr_code,
            'XXS': tallas_dict['XXS'],
            'XS': tallas_dict['XS'],
            'S': tallas_dict['S'],
            'M': tallas_dict['M'],
            'L': tallas_dict['L'],
            'XL': tallas_dict['XL'],
            '2XL': tallas_dict['2XL'],
            '3XL': tallas_dict['3XL'],
            'URL PDF': pdf_path
        }
        
        datos_extraidos.append(fila)
    
    return datos_extraidos

def procesar_con_metodo_original(pdf_path):
    """
    Método original de fallback usando solo Camelot con metadatos globales
    """
    print(f"DEBUG: Ejecutando método original para {os.path.basename(pdf_path)}")
    datos_extraidos = []
    
    try:
        # Extraer metadatos globales con PyPDF2
        metadatos_globales = extraer_metadatos_pypdf2(pdf_path)
        texto_completo = metadatos_globales['texto_completo']
        
        # Detectar orden de tallas
        tallas_orden = detectar_encabezado_desde_texto(texto_completo)
        
        # Extraer tablas con Camelot
        try:
            tables = camelot.read_pdf(pdf_path, pages='all', flavor='lattice')
            print(f"DEBUG: Método original - Camelot (lattice) encontró {len(tables)} tablas")
        except:
            try:
                tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')
                print(f"DEBUG: Método original - Camelot (stream) encontró {len(tables)} tablas")
            except Exception as e:
                print(f"ERROR: Método original - No se pudieron extraer tablas: {e}")
                return []
        
        if not tables:
            print("ERROR: Método original - No se encontraron tablas")
            return []
        
        # Procesar cada tabla con metadatos globales
        for i, table in enumerate(tables):
            print(f"DEBUG: Procesando tabla {i} con método original")
            if table.accuracy > 30:
                datos_tabla = procesar_tabla_camelot_mejorada(
                    table, metadatos_globales, tallas_orden, pdf_path
                )
                if datos_tabla:
                    datos_extraidos.extend(datos_tabla)
                    print(f"DEBUG: ✓ Tabla {i} procesada (método original): {len(datos_tabla)} filas")
                else:
                    print(f"DEBUG: ⚠ Tabla {i} no generó datos (método original)")
            else:
                print(f"DEBUG: ✗ Tabla {i} descartada por baja precisión (método original): {table.accuracy}")
        
        return datos_extraidos
        
    except Exception as e:
        print(f"ERROR: Error en método original: {e}")
        return []

def procesar_pdf_hibrido_mejorado(pdf_path):
    """
    Función principal que usa el nuevo método de mapeo página-metadatos
    """
    print(f"\n{'='*60}")
    print(f"PROCESANDO PDF: {os.path.basename(pdf_path)}")
    print(f"{'='*60}")
    
    # MÉTODO 1: Usar el nuevo método híbrido
    print(f"DEBUG: Intentando método híbrido (PyPDF2 + Camelot)...")
    datos = extraer_tablas_con_mapeo_pagina_metadatos(pdf_path)
    
    if datos:
        print(f"DEBUG: ✓ Método híbrido exitoso: {len(datos)} filas extraídas")
        return datos
    
    # MÉTODO 2: Fallback al método original
    print(f"DEBUG: Método híbrido falló, intentando método original...")
    datos = procesar_con_metodo_original(pdf_path)
    
    if datos:
        print(f"DEBUG: ✓ Método original exitoso: {len(datos)} filas extraídas")
        return datos
    
    print(f"DEBUG: ⚠ No se pudieron extraer datos válidos de {os.path.basename(pdf_path)}")
    return []

def seleccionar_pdf():
    """
    Función principal para seleccionar y procesar PDFs
    """
    rutas_pdf = filedialog.askopenfilenames(filetypes=[("PDF Files", "*.pdf")])
    if not rutas_pdf:
        return
    
    todos_los_datos = []
    
    try:
        for ruta_pdf in rutas_pdf:
            print(f"\n{'='*50}")
            print(f"PROCESANDO: {os.path.basename(ruta_pdf)}")
            print(f"{'='*50}")
            
            datos = procesar_pdf_hibrido_mejorado(ruta_pdf)
            
            if datos:
                todos_los_datos.extend(datos)
                print(f"✓ Extraídas {len(datos)} filas de {os.path.basename(ruta_pdf)}")
            else:
                print(f"⚠ No se pudieron extraer datos de {os.path.basename(ruta_pdf)}")
        
        print(f"\n{'='*50}")
        print(f"RESUMEN FINAL")
        print(f"{'='*50}")
        print(f"Total de PDFs procesados: {len(rutas_pdf)}")
        print(f"Total de filas extraídas: {len(todos_los_datos)}")
        
        if todos_los_datos:
            # Mostrar muestra de datos
            print(f"\nMuestra de datos extraídos:")
            for i, fila in enumerate(todos_los_datos[:3]):
                print(f"  Fila {i+1}: PO='{fila['PO No']}', Style='{fila['Style']}', Color='{fila['COLR CODE']}'")
            
            # Guardar en Excel
            carpeta_pdf = os.path.dirname(rutas_pdf[0])
            timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
            ruta_excel = os.path.join(carpeta_pdf, f"Excel_extraido_camelot_v2_{timestamp}.xlsx")
            
            guardar_en_excel(todos_los_datos, ruta_excel)
            
            messagebox.showinfo("Éxito", 
                              f"Procesamiento completado!\n\n"
                              f"PDFs procesados: {len(rutas_pdf)}\n"
                              f"Filas extraídas: {len(todos_los_datos)}\n"
                              f"Archivo guardado: {os.path.basename(ruta_excel)}")
        else:
            messagebox.showwarning("Sin datos", 
                               "No se pudieron extraer datos válidos.\n\n"
                               "Revise la consola para ver información detallada.")
    
    except Exception as e:
        print(f"ERROR GENERAL: {e}")
        import traceback
        traceback.print_exc()
        messagebox.showerror("Error", f"Error durante el procesamiento:\n{str(e)}")

# Interfaz gráfica
def main():
    root = tk.Tk()
    root.title("PDFtoExcel SKECHERS - Camelot V2")
    root.geometry("400x150")
    root.resizable(False, False)
    
    # Título
    titulo = tk.Label(root, text="Extractor PDF a Excel - Skechers", 
                     font=("Arial", 12, "bold"))
    titulo.pack(pady=10)
    
    # Subtítulo
    subtitulo = tk.Label(root, text="Versión Camelot V2 - Mejorada", 
                        font=("Arial", 9), fg="blue")
    subtitulo.pack()
    
    # Botón principal
    btn = tk.Button(root, text="Seleccionar PDFs", command=seleccionar_pdf,
                   font=("Arial", 10), bg="#4CAF50", fg="white",
                   padx=20, pady=10)
    btn.pack(pady=20)
    
    # Información
    info = tk.Label(root, text="Seleccione uno o múltiples archivos PDF para procesar", 
                   font=("Arial", 8), fg="gray")
    info.pack()
    
    root.mainloop()

if __name__ == "__main__":
    main()