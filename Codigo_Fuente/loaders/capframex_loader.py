import pandas as pd
import os

def load_capframex_data(file_path):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"No se encontró el archivo de CapFrameX en: {file_path}")
    try:
        df = pd.read_csv(file_path, sep=None, engine='python')
    except Exception as e:
        # CORRECCIÓN 2: Lanza un error real en lugar de devolver texto
        raise ValueError(f"Error al leer el archivo CSV: {e}") from e
    
    possible_columns = ['Frametime', 'MsBetweenPresents', 'Frame Time (ms)']
    frametime_col = None
    for col in df.columns:
        if any(p_col.lower() in col.lower() for p_col in possible_columns):
            frametime_col = col
            break
            
    if frametime_col is None:
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            frametime_col = numeric_cols[0]
        else:
            raise ValueError("No se encontró una columna válida de Frametimes.")
            
    df = df.dropna(subset=[frametime_col])
    df = df.rename(columns={frametime_col: 'frame_time_ms'})
    
    # CORRECCIÓN 1: Soporte dinámico para columnas de tiempo existentes
    if 'elapsed_time_sec' not in df.columns:
        time_col = next((c for c in ('Time', 'Timestamp') if c in df.columns), None)
        if time_col is None:
            df['elapsed_time_sec'] = df['frame_time_ms'].cumsum() / 1000.0
        else:
            df['elapsed_time_sec'] = pd.to_datetime(df[time_col]).sub(
                pd.to_datetime(df[time_col]).iloc[0]
            ).dt.total_seconds()
        
    return df[['elapsed_time_sec', 'frame_time_ms']]
