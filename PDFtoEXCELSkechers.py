import PyPDF2
import pandas as pd
import os
import re
import tkinter as tk
from tkinter import filedialog

def dividir_numero_concatenado(numero_str, num_tallas_esperadas, total_conocido=None):
    """
    Divide un número concatenado en partes individuales basándose en el número de tallas esperadas
    y opcionalmente verificando contra un total conocido.
    """
    print(f"DEBUG: Intentando dividir '{numero_str}' en {num_tallas_esperadas} partes")
    
    # Primero intentar división equitativa por longitud
    longitud_total = len(numero_str)
    
    # Probar diferentes longitudes por dígito (3 o 4 dígitos por número)
    for digitos_por_numero in [4, 3]:
        if longitud_total % digitos_por_numero == 0:
            num_numeros = longitud_total // digitos_por_numero
            
            # Dividir el número
            numeros = []
            for i in range(num_numeros):
                inicio = i * digitos_por_numero
                fin = inicio + digitos_por_numero
                numero = numero_str[inicio:fin]
                numeros.append(numero)
            
            print(f"DEBUG: División con {digitos_por_numero} dígitos: {numeros}")
            
            # Verificar si la suma coincide con el total conocido (si lo tenemos)
            if total_conocido:
                suma_calculada = sum(int(n) for n in numeros)
                if suma_calculada == total_conocido:
                    print(f"DEBUG: ¡División correcta! Suma: {suma_calculada} = Total: {total_conocido}")
                    return numeros
                else:
                    print(f"DEBUG: Suma no coincide: {suma_calculada} != {total_conocido}")
            
            # Si no tenemos total conocido, usar el número esperado de tallas
            elif num_numeros == num_tallas_esperadas:
                print(f"DEBUG: División correcta por número de tallas esperadas")
                return numeros
    
    # Si no pudimos dividir correctamente, intentar división inteligente
    # basada en patrones comunes (ej: números que empiezan con 2, 3, 4 para cantidades típicas)
    numeros = dividir_por_patrones(numero_str, num_tallas_esperadas)
    if numeros:
        return numeros
    
    # Como último recurso, dividir en partes iguales
    print(f"DEBUG: Usando división por defecto")
    longitud_por_parte = longitud_total // num_tallas_esperadas
    numeros = []
    for i in range(num_tallas_esperadas):
        inicio = i * longitud_por_parte
        fin = inicio + longitud_por_parte
        if i == num_tallas_esperadas - 1:  # Última parte toma el resto
            numero = numero_str[inicio:]
        else:
            numero = numero_str[inicio:fin]
        numeros.append(numero)
    
    return numeros

def dividir_por_patrones(numero_str, num_tallas_esperadas):
    """
    Intenta dividir un número concatenado buscando patrones típicos
    """
    print(f"DEBUG: Intentando división por patrones para '{numero_str}'")
    
    # Para el caso específico: números concatenados de 4 dígitos
    if len(numero_str) % 4 == 0:
        num_numeros = len(numero_str) // 4
        numeros = []
        for i in range(num_numeros):
            inicio = i * 4
            fin = inicio + 4
            numero = numero_str[inicio:fin]
            numeros.append(numero)
        
        print(f"DEBUG: División por 4 dígitos: {numeros}")
        return numeros
    
    # Para números concatenados de 3 dígitos
    elif len(numero_str) % 3 == 0:
        num_numeros = len(numero_str) // 3
        numeros = []
        for i in range(num_numeros):
            inicio = i * 3
            fin = inicio + 3
            numero = numero_str[inicio:fin]
            numeros.append(numero)
        
        print(f"DEBUG: División por 3 dígitos: {numeros}")
        return numeros
    
    return None

def extraer_texto_pdf_por_pagina(pdf_path):
    textos_paginas = []
    with open(pdf_path, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            texto = page.extract_text()
            textos_paginas.append(texto)
    return textos_paginas

def procesar_texto_por_pagina(textos_paginas):
    columnas_tallas = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']
    columnas_finales = ['XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']
    filas = []
    
    for texto in textos_paginas:
        # Buscar PO No (ORDER #)
        match_po = re.search(r'ORDER #\s*(\d+)', texto)
        po_no = match_po.group(1) if match_po else ''
        
        # Buscar Style (Style #)
        match_style = re.search(r'Style #\s*([A-Za-z0-9\-]+)', texto)
        style = match_style.group(1) if match_style else ''
        
        # Buscar encabezado de tallas y su orden real
        encabezado_tallas = None
        idx_encabezado = -1
        lineas = texto.splitlines()
        
        # Buscar encabezado de tallas real
        for idx, linea in enumerate(lineas):
            # Reemplaza XXL por 2XL y XXXL por 3XL para unificar
            linea_normalizada = re.sub(r'\bXXXL\b', '3XL', linea)  # Primero XXXL a 3XL
            linea_normalizada = re.sub(r'\bXXL\b', '2XL', linea_normalizada)  # Después XXL a 2XL
            tallas_en_linea = [t for t in columnas_tallas if re.search(rf'\b{t}\b', linea_normalizada)]
            if len(tallas_en_linea) >= 2:
                encabezado_tallas = linea_normalizada
                idx_encabezado = idx
                break
        
        if encabezado_tallas:
            # Extrae el orden real de las tallas del encabezado usando split y filtra solo tallas válidas
            tallas_en_pagina = [t for t in encabezado_tallas.split() if t in columnas_tallas]
        else:
            tallas_en_pagina = ['S', 'M', 'L', 'XL', '2XL', '3XL']  # fallback
        
        print(f"DEBUG: PO {po_no}, Style {style}")
        print(f"DEBUG: Tallas detectadas en encabezado: {tallas_en_pagina}")
        print(f"DEBUG: Procesando desde línea {idx_encabezado + 1}")
        
        # Procesar filas debajo del encabezado
        for i, linea in enumerate(lineas[idx_encabezado+1:], idx_encabezado+1):
            if not linea.strip():
                continue
            
            print(f"DEBUG: Línea {i}: '{linea.strip()}'")
            partes = linea.split()
            
            if len(partes) < 4:  # Necesitamos al menos fecha, algo, algo, color
                print(f"DEBUG: Línea muy corta, saltando: {len(partes)} partes")
                continue
            
            # Patrón más flexible para fechas
            patron_fecha = r'^\d{1,4}\/\d{1,2}\/\d{2,4}$'
            if re.match(patron_fecha, partes[0]):
                print(f"DEBUG: Procesando línea de datos: {partes}")
                
                xf_dt_raw = partes[0]
                # Lógica mejorada para eliminar caracteres iniciales de fechas
                if len(xf_dt_raw) > 1:
                    # Buscar el primer '/' para determinar cuántos caracteres eliminar
                    primer_slash = xf_dt_raw.find('/')
                    if primer_slash > 2:  # Si hay más de 2 dígitos antes del primer '/'
                        # Eliminar caracteres hasta que queden solo 1-2 dígitos antes del '/'
                        chars_a_eliminar = primer_slash - 2
                        xf_dt_temp = xf_dt_raw[chars_a_eliminar:]
                    elif primer_slash == 3:  # Si hay exactamente 3 dígitos antes del '/'
                        # Eliminar 1 carácter (ej: 612/05/25 -> 12/05/25)
                        xf_dt_temp = xf_dt_raw[1:]
                    else:
                        # No eliminar nada si ya tiene formato correcto
                        xf_dt_temp = xf_dt_raw
                else:
                    xf_dt_temp = xf_dt_raw
                
                print(f"DEBUG: Fecha original: {xf_dt_raw} -> Fecha procesada: {xf_dt_temp}")
                
                # Convertir año de XX a 20XX
                partes_fecha = xf_dt_temp.split('/')
                if len(partes_fecha) == 3 and len(partes_fecha[2]) == 2:
                    partes_fecha[2] = '20' + partes_fecha[2]
                    xf_dt = '/'.join(partes_fecha)
                else:
                    xf_dt = xf_dt_temp
                
                # Buscar el índice del color (elemento que NO sea "Solid" y sea alfabético de 3+ caracteres)
                colr_code = ''
                idx_color = -1
                caseqty = "60 Solid"  # valor por defecto
                
                # Primero buscar "Solid" para determinar CASEQTY
                for idx, parte in enumerate(partes[1:], 1):
                    if parte.lower() == "solid":
                        if idx > 1:
                            caseqty = f"{partes[idx-1]} Solid"
                        # El color debería estar después de "Solid"
                        if idx + 1 < len(partes):
                            siguiente = partes[idx + 1]
                            if len(siguiente) >= 3 and siguiente.isalpha() and siguiente.lower() != "solid":
                                colr_code = siguiente
                                idx_color = idx + 1
                        break
                
                # Si no encontramos color después de "Solid", buscar de forma alternativa
                if not colr_code:
                    for idx, parte in enumerate(partes[1:], 1):
                        if (len(parte) >= 3 and parte.isalpha() and 
                            parte.lower() != "solid" and not parte.isdigit()):
                            colr_code = parte
                            idx_color = idx
                            # CASEQTY sería el elemento antes del color
                            if idx > 1:
                                caseqty = f"{partes[idx-1]} Solid"
                            break
                
                if not colr_code:
                    print(f"DEBUG: No se encontró código de color válido en: {partes}")
                    continue
                
                print(f"DEBUG: Color encontrado: {colr_code} en posición {idx_color}")
                print(f"DEBUG: CASEQTY determinado: {caseqty}")
                
                # Los valores de tallas empiezan después del color
                idx_tallas = idx_color + 1
                valores_numericos = []
                
                # Recoger todos los números después del color
                for parte in partes[idx_tallas:]:
                    if parte.isdigit():
                        valores_numericos.append(parte)
                
                print(f"DEBUG: Valores numéricos encontrados: {valores_numericos}")
                print(f"DEBUG: Número de tallas esperadas: {len(tallas_en_pagina)}")
                
                # LÓGICA MEJORADA: Detectar el total verificando suma
                valores_tallas = valores_numericos[:]
                total_detectado = None
                
                # Siempre verificar si el último número podría ser el total
                if len(valores_numericos) >= 2:  # Necesitamos al menos 2 números
                    posible_total = int(valores_numericos[-1])
                    valores_sin_ultimo = [int(v) for v in valores_numericos[:-1]]
                    suma_valores = sum(valores_sin_ultimo)
                    
                    print(f"DEBUG: Verificando si {posible_total} es total de {valores_sin_ultimo} (suma: {suma_valores})")
                    
                    # Si el último número es igual a la suma de los anteriores, es el total
                    if posible_total == suma_valores:
                        print(f"DEBUG: ¡Total detectado! {posible_total} = {suma_valores}")
                        valores_tallas = valores_numericos[:-1]  # Quitar el último (total)
                        total_detectado = posible_total
                    else:
                        print(f"DEBUG: El último valor {posible_total} no es la suma {suma_valores}")
                
                # Manejar números concatenados si aún no coincide el número de valores
                if len(valores_tallas) != len(tallas_en_pagina):
                    print(f"DEBUG: Revisando números concatenados...")
                    
                    valores_procesados = []
                    for parte in valores_tallas:  # Usar valores_tallas (sin el total)
                        if len(parte) > 8:  # Número concatenado
                            print(f"DEBUG: Detectado número concatenado: {parte}")
                            
                            # Intentar dividir el número concatenado
                            numeros_divididos = dividir_numero_concatenado(parte, len(tallas_en_pagina), None)
                            valores_procesados.extend(numeros_divididos)
                        else:
                            valores_procesados.append(parte)
                    
                    valores_tallas = valores_procesados
                
                # Como último recurso, si aún tenemos más valores que tallas, tomar solo los primeros
                if len(valores_tallas) > len(tallas_en_pagina):
                    print(f"DEBUG: Tomando solo los primeros {len(tallas_en_pagina)} valores")
                    valores_tallas = valores_tallas[:len(tallas_en_pagina)]
                
                # Si tenemos menos valores que tallas, completar con ceros
                while len(valores_tallas) < len(tallas_en_pagina):
                    valores_tallas.append('0')
                
                print(f"DEBUG: Valores de tallas finales: {valores_tallas}")
                print(f"DEBUG: Total detectado: {total_detectado}")
                
                # Mapea valores a tallas según el encabezado detectado
                tallas_dict = {t: 0 for t in columnas_finales}
                for idx, t in enumerate(tallas_en_pagina):
                    if t in columnas_finales and idx < len(valores_tallas):
                        tallas_dict[t] = int(valores_tallas[idx])
                
                print(f"DEBUG: Tallas mapeadas: {tallas_dict}")
                
                fila = {
                    'PO No': po_no,
                    'Style': style,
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
                
                filas.append(fila)
                print(f"DEBUG: Fila agregada: {fila}")
            else:
                print(f"DEBUG: Línea no coincide con patrón de fecha: '{partes[0]}'")
    
    return filas

def guardar_en_excel(datos, filename):
    columnas_orden = [
        'PO No', 'Style', 'XF DT', 'CASEQTY', 'COLR CODE',
        'XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL'
    ]
    df = pd.DataFrame(datos)
    
    # Agregar columna TT con la suma de todas las tallas
    df['TT'] = df['XXS'] + df['XS'] + df['S'] + df['M'] + df['L'] + df['XL'] + df['2XL'] + df['3XL']
    
    # Reordena las columnas según el estándar (incluyendo TT al final)
    columnas_orden.append('TT')
    df = df[columnas_orden]
    
    # Crear el archivo Excel con formato
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
        
        # Obtener la hoja de trabajo para ajustar anchos
        worksheet = writer.sheets['Sheet1']
        
        # Ajustar ancho de columnas específicas
        worksheet.column_dimensions['C'].width = 12  # XF DT (reducido de 15 a 12)
        worksheet.column_dimensions['D'].width = 15  # CASEQTY (reducido de 20 a 15)
        worksheet.column_dimensions['E'].width = 12  # COLR CODE (reducido de 15 a 12)
        
        # Opcional: ajustar otras columnas para mejor visualización
        worksheet.column_dimensions['A'].width = 10  # PO No (reducido de 12 a 10)
        worksheet.column_dimensions['B'].width = 12  # Style (reducido de 15 a 12)
        worksheet.column_dimensions['N'].width = 8   # TT (reducido de 10 a 8)
    
    try:
        os.startfile(filename)
    except Exception as e:
        print(f"No se pudo abrir el archivo automáticamente: {e}")

def seleccionar_pdf():
    rutas_pdf = filedialog.askopenfilenames(filetypes=[("PDF Files", "*.pdf")])
    if rutas_pdf:
        todos_los_datos = []
        
        for ruta_pdf in rutas_pdf:
            print(f"\n--- PROCESANDO: {os.path.basename(ruta_pdf)} ---")
            textos_paginas = extraer_texto_pdf_por_pagina(ruta_pdf)
            print(f"--- TEXTO EXTRAÍDO DEL PDF (primeras 2000 letras de la primera página) ---\n")
            print(textos_paginas[0][:2000])
            datos = procesar_texto_por_pagina(textos_paginas)
            print(f"--- FILAS EXTRAÍDAS DE ESTE PDF: {len(datos)} ---")
            
            # Agregar todos los datos de este PDF a la lista principal
            todos_los_datos.extend(datos)
        
        print(f"\n--- TOTAL DE FILAS EXTRAÍDAS DE TODOS LOS PDFs: {len(todos_los_datos)} ---\n")
        for fila in todos_los_datos[:5]:
            print(fila)
        
        # Guardar en la carpeta del primer PDF seleccionado
        carpeta_pdf = os.path.dirname(rutas_pdf[0])
        ruta_excel = os.path.join(carpeta_pdf, "Excel_extraido_multiple.xlsx")
        guardar_en_excel(todos_los_datos, ruta_excel)
        print(f"\nArchivo guardado: {ruta_excel}")

root = tk.Tk()
root.title("PDFtoExcel SKECHERS")
root.geometry("300x120")  # Ancho x Alto en píxeles
root.resizable(False, False)  # Evitar que se redimensione
btn = tk.Button(root, text="Seleccionar PDFs", command=seleccionar_pdf)
btn.pack(pady=20)
root.mainloop()
