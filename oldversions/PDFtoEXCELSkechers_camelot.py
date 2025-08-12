import camelot
import pandas as pd
import PyPDF2
import os
import re
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox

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

def detectar_encabezado_tallas(df):
    """
    Detecta la fila que contiene el encabezado de tallas y retorna el mapeo de columnas
    """
    tallas_validas = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', 'XXL', '3XL', 'XXXL']
    
    for row_idx in range(min(10, len(df))):  # Revisar primeras 10 filas
        row = df.iloc[row_idx]
        
        # Convertir toda la fila a string y normalizar
        row_text = ' '.join([str(cell).strip().upper() for cell in row.values])
        print(f"DEBUG: Fila {row_idx}: {row_text}")
        
        # Normalizar XXL -> 2XL y XXXL -> 3XL
        row_text = re.sub(r'\bXXXL\b', '3XL', row_text)
        row_text = re.sub(r'\bXXL\b', '2XL', row_text)
        
        # Contar cuántas tallas válidas hay en esta fila
        tallas_encontradas = []
        for talla in tallas_validas:
            if re.search(rf'\b{talla}\b', row_text):
                tallas_encontradas.append(talla)
        
        print(f"DEBUG: Tallas encontradas en fila {row_idx}: {tallas_encontradas}")
        
        # Si encontramos al menos 3 tallas, consideramos que es el encabezado
        if len(tallas_encontradas) >= 3:
            print(f"DEBUG: Encabezado de tallas detectado en fila {row_idx}")
            
            # Crear mapeo de columnas
            tallas_map = {}
            for col_idx, cell_value in enumerate(row.values):
                cell_str = str(cell_value).strip().upper()
                
                # Normalizar
                if cell_str == 'XXL':
                    cell_str = '2XL'
                elif cell_str == 'XXXL':
                    cell_str = '3XL'
                
                if cell_str in tallas_validas:
                    tallas_map[col_idx] = cell_str
            
            print(f"DEBUG: Mapeo de tallas: {tallas_map}")
            return row_idx, tallas_map
    
    return None, {}

def procesar_tabla_camelot(table, metadatos):
    """
    Procesa una tabla extraída por Camelot
    """
    df = table.df
    print(f"DEBUG: Procesando tabla de {len(df)} filas x {len(df.columns)} columnas")
    print(f"DEBUG: Primeras 5 filas de la tabla:")
    print(df.head())
    
    # Detectar encabezado de tallas
    header_row, tallas_map = detectar_encabezado_tallas(df)
    
    if header_row is None:
        print("DEBUG: No se encontró encabezado de tallas en esta tabla")
        return []
    
    datos_extraidos = []
    columnas_finales = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']
    
    # Procesar filas de datos después del encabezado
    for row_idx in range(header_row + 1, len(df)):
        row = df.iloc[row_idx]
        
        # Buscar fecha en la primera columna
        primera_celda = str(row.iloc[0]).strip()
        patron_fecha = r'^\d{1,4}\/\d{1,2}\/\d{2,4}$'
        
        if not re.match(patron_fecha, primera_celda):
            continue
        
        print(f"DEBUG: Procesando fila {row_idx}: {primera_celda}")
        
        # Procesar fecha
        xf_dt = procesar_fecha(primera_celda)
        
        # Buscar CASEQTY y COLR CODE en las primeras columnas
        caseqty, colr_code = extraer_caseqty_color(row)
        
        # Extraer valores de tallas usando el mapeo
        tallas_dict = {t: 0 for t in columnas_finales}
        
        for col_idx, talla in tallas_map.items():
            if col_idx < len(row):
                try:
                    valor_celda = str(row.iloc[col_idx]).strip()
                    if valor_celda and valor_celda != 'nan' and valor_celda.isdigit():
                        tallas_dict[talla] = int(valor_celda)
                except (ValueError, IndexError):
                    pass
        
        print(f"DEBUG: Valores de tallas extraídos: {tallas_dict}")
        
        # Crear fila de datos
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
        }
        
        datos_extraidos.append(fila)
        print(f"DEBUG: Fila agregada: {fila}")
    
    return datos_extraidos

def procesar_fecha(fecha_str):
    """
    Procesa y normaliza el formato de fecha
    """
    # Limpiar caracteres iniciales si es necesario
    if len(fecha_str) > 8:  # Formato típico: MM/DD/YY = 8 caracteres
        # Buscar el primer '/' para determinar cuántos caracteres eliminar
        primer_slash = fecha_str.find('/')
        if primer_slash > 2:
            chars_a_eliminar = primer_slash - 2
            fecha_str = fecha_str[chars_a_eliminar:]
        elif primer_slash == 3:
            fecha_str = fecha_str[1:]
    
    # Convertir año de YY a 20YY
    partes_fecha = fecha_str.split('/')
    if len(partes_fecha) == 3 and len(partes_fecha[2]) == 2:
        partes_fecha[2] = '20' + partes_fecha[2]
        fecha_str = '/'.join(partes_fecha)
    
    return fecha_str

def extraer_caseqty_color(row):
    """
    Extrae CASEQTY y COLR CODE de una fila
    """
    caseqty = "60 Solid"  # valor por defecto
    colr_code = ""
    
    # Convertir toda la fila a lista de strings
    valores = [str(cell).strip() for cell in row.values if str(cell).strip() and str(cell) != 'nan']
    
    print(f"DEBUG: Valores en fila para extraer CASEQTY/COLOR: {valores}")
    
    # Buscar "Solid" y número antes de él
    for i, valor in enumerate(valores):
        if valor.lower() == "solid":
            if i > 0 and valores[i-1].isdigit():
                caseqty = f"{valores[i-1]} Solid"
            
            # El color debería estar después de "Solid"
            if i + 1 < len(valores):
                siguiente = valores[i + 1]
                if len(siguiente) >= 2 and siguiente.isalpha():
                    colr_code = siguiente
                    break
    
    # Si no encontramos con "Solid", buscar patrón alternativo
    if not colr_code:
        for valor in valores[2:]:  # Saltar fecha y primer valor
            if len(valor) >= 2 and valor.isalpha() and valor.lower() != "solid":
                colr_code = valor
                break
    
    print(f"DEBUG: CASEQTY: {caseqty}, COLR CODE: {colr_code}")
    return caseqty, colr_code

def extraer_tablas_con_camelot(pdf_path):
    """
    Extrae tablas usando Camelot con diferentes configuraciones
    """
    datos_extraidos = []
    
    try:
        print(f"DEBUG: Extrayendo tablas con Camelot de {pdf_path}")
        
        # Intentar primero con lattice (para tablas con bordes)
        try:
            tables = camelot.read_pdf(pdf_path, pages='all', flavor='lattice')
            print(f"DEBUG: Camelot (lattice) encontró {len(tables)} tablas")
        except:
            # Si falla lattice, intentar con stream
            tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')
            print(f"DEBUG: Camelot (stream) encontró {len(tables)} tablas")
        
        # Extraer metadatos con PyPDF2
        metadatos = extraer_metadatos_pypdf2(pdf_path)
        
        # Procesar cada tabla
        for i, table in enumerate(tables):
            print(f"\nDEBUG: === PROCESANDO TABLA {i} ===")
            print(f"DEBUG: Accuracy: {table.accuracy}")
            print(f"DEBUG: Whitespace: {table.whitespace}")
            
            # Solo procesar tablas con cierta precisión
            if table.accuracy > 50:  # Umbral de precisión
                datos_tabla = procesar_tabla_camelot(table, metadatos)
                datos_extraidos.extend(datos_tabla)
            else:
                print(f"DEBUG: Tabla {i} descartada por baja precisión: {table.accuracy}")
        
        return datos_extraidos
        
    except Exception as e:
        print(f"ERROR: Error procesando con Camelot: {e}")
        print("DEBUG: Intentando fallback con método original...")
        
        # Fallback al método original si Camelot falla
        return procesar_con_fallback(pdf_path)

def procesar_con_fallback(pdf_path):
    """
    Método de fallback usando el enfoque original de PyPDF2
    """
    try:
        from PDFtoEXCELSkechers import extraer_texto_pdf_por_pagina, procesar_texto_por_pagina
        
        print("DEBUG: Usando método de fallback...")
        textos_paginas = extraer_texto_pdf_por_pagina(pdf_path)
        datos = procesar_texto_por_pagina(textos_paginas)
        return datos
        
    except Exception as e:
        print(f"ERROR: Fallback también falló: {e}")
        return []

def procesar_pdf_hibrido(pdf_path):
    """
    Función principal que combina Camelot y PyPDF2
    """
    print(f"\n=== PROCESANDO PDF: {os.path.basename(pdf_path)} ===")
    
    # Intentar primero con Camelot
    datos = extraer_tablas_con_camelot(pdf_path)
    
    if not datos:
        print("DEBUG: Camelot no extrajo datos, intentando método alternativo...")
        # Si Camelot no funciona, usar el método original
        datos = procesar_con_fallback(pdf_path)
    
    print(f"DEBUG: Total de filas extraídas: {len(datos)}")
    return datos

def guardar_en_excel(datos, filename):
    """
    Guarda los datos en Excel con formato mejorado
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
    
    # Reordenar columnas
    columnas_orden.append('TT')
    df = df[columnas_orden]
    
    # Crear el archivo Excel con formato
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
        
        # Obtener la hoja de trabajo para ajustar anchos
        worksheet = writer.sheets['Sheet1']
        
        # Ajustar ancho de columnas
        worksheet.column_dimensions['A'].width = 10  # PO No
        worksheet.column_dimensions['B'].width = 12  # Style
        worksheet.column_dimensions['C'].width = 12  # XF DT
        worksheet.column_dimensions['D'].width = 15  # CASEQTY
        worksheet.column_dimensions['E'].width = 12  # COLR CODE
        worksheet.column_dimensions['N'].width = 8   # TT
    
    print(f"DEBUG: Archivo guardado: {filename}")
    
    try:
        os.startfile(filename)
    except Exception as e:
        print(f"No se pudo abrir el archivo automáticamente: {e}")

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
            
            datos = procesar_pdf_hibrido(ruta_pdf)
            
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
            print("\nMuestra de datos extraídos:")
            for i, fila in enumerate(todos_los_datos[:3]):
                print(f"Fila {i+1}: {fila}")
            
            # Guardar en Excel
            carpeta_pdf = os.path.dirname(rutas_pdf[0])
            timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
            ruta_excel = os.path.join(carpeta_pdf, f"Excel_extraido_camelot_{timestamp}.xlsx")
            
            guardar_en_excel(todos_los_datos, ruta_excel)
            
            messagebox.showinfo("Éxito", 
                              f"Procesamiento completado!\n\n"
                              f"PDFs procesados: {len(rutas_pdf)}\n"
                              f"Filas extraídas: {len(todos_los_datos)}\n"
                              f"Archivo guardado: {os.path.basename(ruta_excel)}")
        else:
            messagebox.showerror("Error", 
                               "No se pudieron extraer datos de ningún PDF.\n"
                               "Verifique que los PDFs contengan tablas válidas.")
    
    except Exception as e:
        print(f"ERROR GENERAL: {e}")
        messagebox.showerror("Error", f"Error durante el procesamiento:\n{str(e)}")

# Interfaz gráfica
def main():
    root = tk.Tk()
    root.title("PDFtoExcel SKECHERS - Camelot Version")
    root.geometry("400x150")
    root.resizable(False, False)
    
    # Título
    titulo = tk.Label(root, text="Extractor PDF a Excel - Skechers", 
                     font=("Arial", 12, "bold"))
    titulo.pack(pady=10)
    
    # Subtítulo
    subtitulo = tk.Label(root, text="Versión mejorada con Camelot", 
                        font=("Arial", 9), fg="gray")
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