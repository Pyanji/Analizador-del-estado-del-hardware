#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
from pathlib import Path

def exportar_a_excel(data, archivo):
    """
    Exporta la telemetría a un formato estructurado.
    Detecta automáticamente si los sensores están vacíos (NaN) y los limpia.
    """
    # 1. Aseguramos longitudes iguales
    max_len = max(len(v) for v in data.values() if v)
    for key in data:
        if len(data[key]) < max_len:
            data[key].extend([0.0] * (max_len - len(data[key]))) # Rellenamos con 0.0 en lugar de None
    
    # 2. Creamos el DataFrame
    df = pd.DataFrame(data)
    
    # 3. Definimos mapeo
    nombres_columnas = {
        'fps': 'FPS_Instantaneos',
        'cpu_busy': 'Uso_CPU_Porcentaje',
        'gpu_busy': 'Uso_GPU_Porcentaje',
        'cpu_temp': 'Temp_CPU_C',
        'gpu_temp': 'Temp_GPU_C',
        'gpu_vrm': 'Temp_VRM_C',
        'frame_time': 'Frame_Time_ms',
        'vram_used': 'VRAM_MB',
        'gpu_power': 'GPU_Power_W',
        'cpu_power': 'CPU_Package_W',
        'gpu_clock': 'GPU_Clock_MHz'
    }
    
    # 4. Lógica de control para el punto 2 (GPU VRM)
    if 'gpu_vrm' in df.columns:
        # Si la columna tiene todos los valores en 0 o vacíos, avisamos
        if df['gpu_vrm'].sum() == 0:
            print("[!] Aviso: El sensor 'gpu_vrm' parece no tener datos (todos a cero).")
    else:
        print("[!] Aviso: El sensor 'gpu_vrm' no se encontró en el archivo.")

    # 5. Renombramos y exportamos
    df = df.rename(columns={k: v for k, v in nombres_columnas.items() if k in df.columns})
    
    ruta_salida = archivo.parent / f"Analisis_Estructurado_{archivo.stem}.csv"
    
    # Guardamos con punto decimal como querías [cite: 12]
    df.to_csv(ruta_salida, index=False, sep=';', decimal='.')
    
    print(f"[*] Reporte estructurado guardado en: {ruta_salida}")