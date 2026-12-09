#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import matplotlib.pyplot as plt
from pathlib import Path

def generar_reporte_visual(data: dict, ruta_original: Path):
    try:
        fps = data.get("fps", [])
        cpu = data.get("cpu_busy", [])
        tiempo = data.get("segundo", range(len(fps)))
        
        fig, ax1 = plt.subplots(figsize=(10, 5))
        
        ax1.set_xlabel('Tiempo (s)')
        ax1.set_ylabel('FPS', color='tab:blue')
        ax1.plot(tiempo, fps, color='tab:blue', label='FPS')
        
        ax2 = ax1.twinx()
        ax2.set_ylabel('CPU Busy [%]', color='tab:red')
        ax2.plot(tiempo, cpu, color='tab:red', label='CPU Carga', alpha=0.6)
        
        ruta_imagen = ruta_original.parent / f"Reporte_{ruta_original.stem}.png"
        plt.savefig(ruta_imagen)
        plt.close(fig) # Liberar memoria
        print(f"[*] Reporte visual guardado en: {ruta_imagen}")
        
    except Exception as e:
        print(f"[!] Error dentro de visual_exporter: {e}")
        raise # Relanzar para que el main lo capture