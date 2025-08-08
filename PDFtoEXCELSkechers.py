import PyPDF2
import pandas as pd
import os
import re
import tkinter as tk
from tkinter import filedialog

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
            # Reemplaza XXL por 2XL para unificar
            linea_normalizada = re.sub(r'\bXXL\b', '2XL', linea)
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
        # Procesar filas debajo del encabezado
        for linea in lineas[idx_encabezado+1:]:
            if not linea.strip():
                continue
            partes = linea.split()
            if re.match(r'\d{1,3}/\d{2}/\d{2}', partes[0]):
                xf_dt_raw = partes[0]
                xf_dt = xf_dt_raw[1:] if len(xf_dt_raw) > 1 else xf_dt_raw
                caseqty = f"{partes[1]} Solid"
                colr_code = partes[3]
                # Los valores de tallas empiezan después de colr_code
                idx_tallas = 4
                valores_tallas = [v for v in partes[idx_tallas:] if v.isdigit()]
                # Mapea valores a tallas según el encabezado detectado
                tallas_dict = {t: 0 for t in columnas_finales}
                for idx, t in enumerate(tallas_en_pagina):
                    if t in columnas_finales and idx < len(valores_tallas):
                        tallas_dict[t] = int(valores_tallas[idx])
                filas.append({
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
                })
    return filas

def guardar_en_excel(datos, filename):
    columnas_orden = [
        'PO No', 'Style', 'XF DT', 'CASEQTY', 'COLR CODE',
        'XXS', 'XS', 'S', 'M', 'L', 'XL', '2XL', '3XL'
    ]
    df = pd.DataFrame(datos)
    # Reordena las columnas según el estándar
    df = df[columnas_orden]
    df.to_excel(filename, index=False)
    try:
        os.startfile(filename)
    except Exception as e:
        print(f"No se pudo abrir el archivo automáticamente: {e}")

def seleccionar_pdf():
    ruta_pdf = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
    if ruta_pdf:
        textos_paginas = extraer_texto_pdf_por_pagina(ruta_pdf)
        print("\n--- TEXTO EXTRAÍDO DEL PDF (primeras 2000 letras de la primera página) ---\n")
        print(textos_paginas[0][:2000])
        datos = procesar_texto_por_pagina(textos_paginas)
        print(f"\n--- FILAS EXTRAÍDAS: {len(datos)} ---\n")
        for fila in datos[:5]:
            print(fila)
        carpeta_pdf = os.path.dirname(ruta_pdf)
        ruta_excel = os.path.join(carpeta_pdf, "Excel_extraido.xlsx")
        guardar_en_excel(datos, ruta_excel)

root = tk.Tk()
root.title("Extraer PDF a Excel")
btn = tk.Button(root, text="Seleccionar PDF", command=seleccionar_pdf)
btn.pack(pady=20)
root.mainloop()
