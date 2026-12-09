"""Catálogo canónico de reglas de hipótesis y evaluación.

Este módulo es la única fuente de definición de las reglas. Los módulos de
formulación y evaluación derivan de aquí las estructuras que necesitan.
"""

VERSION_CATALOGO_TIPOS = "1.6.0"
MARGEN_CRITICO_MEMORIA_MB = 50.0

CATALOGO_REGLAS = {
    "R-0001": {
        "id_regla": "R-0001",
        "id_regla_evaluacion": "ER-0001",
        "version_regla": "1.3.0",
        "version_evaluacion": "1.2.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "PRESION_CAPACIDAD_VRAM",
        "naturaleza": "DIAGNOSTICA",
        "sujeto_evaluado": "VRAM",
        "evidencias_requeridas": ["E-VRAM-USED-P95", "E-VRAM-CAPACITY"],
        "parametros_evaluados": ["VRAM_CAPACITY"],
        "parametros_requeridos": [],
        "umbral": MARGEN_CRITICO_MEMORIA_MB,
        "unidad": "MB",
        "metrica": "el P95 de utilización de VRAM",
        "clave_valor": "utilizacion_p95",
        "modo_evaluacion": "capacidad",
        "criterio": "P95 de VRAM utilizada >= capacidad VRAM resuelta - 50 MB",
        "descripcion": (
            "El percentil 95 de la memoria de vídeo observada alcanza o se aproxima "
            "críticamente a la capacidad de VRAM resuelta. Describe presión repetida "
            "en la parte alta de las muestras, pero no demuestra causalidad."
        ),
    },
    "R-0002": {
        "id_regla": "R-0002",
        "id_regla_evaluacion": "ER-0002",
        "version_regla": "1.3.0",
        "version_evaluacion": "1.2.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "PICO_RAM_CERCANO_CAPACIDAD_OBSERVADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "RAM",
        "evidencias_requeridas": ["E-RAM-USED-MAX", "E-RAM-CAPACITY"],
        "parametros_evaluados": ["RAM_CAPACITY"],
        "parametros_requeridos": [],
        "umbral": MARGEN_CRITICO_MEMORIA_MB,
        "unidad": "MB",
        "metrica": "el máximo observado de RAM utilizada",
        "clave_valor": "utilizacion_maxima",
        "modo_evaluacion": "capacidad",
        "criterio": "Máximo de RAM utilizada >= capacidad RAM resuelta - 50 MB",
        "descripcion": (
            "El máximo de RAM observado se aproximó a la capacidad instalada "
            "resuelta. Es una observación de pico; no demuestra presión física "
            "sostenida, paginación activa ni que la RAM causara episodios de "
            "rendimiento."
        ),
    },
    "R-0003": {
        "id_regla": "R-0003",
        "id_regla_evaluacion": "ER-0003",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "LIMITE_TERMICO_GPU_ALCANZADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "GPU",
        "evidencias_requeridas": [
            ["E-GPU-EDGE-TEMP-MAX", "E-GPU-EDGE-LIMIT"],
            ["E-GPU-HOTSPOT-TEMP-MAX", "E-GPU-HOTSPOT-LIMIT"],
        ],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "modo_evaluacion": "limite_termico_gpu",
        "criterio": (
            "Temperatura máxima Edge >= límite Edge resuelto OR "
            "temperatura máxima Hotspot >= límite Hotspot resuelto"
        ),
        "descripcion": (
            "La temperatura máxima observada en Edge o Hotspot alcanza o "
            "supera su límite térmico de referencia resuelto. Esto no "
            "demuestra por sí solo una avería ni causalidad."
        ),
    },
    "R-0004": {
        "id_regla": "R-0004",
        "id_regla_evaluacion": "ER-0004",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "ALTA_OCUPACION_CPU_OBSERVADA",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "CPU",
        "evidencias_requeridas": ["E-CPU-USAGE-P95"],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 95.0,
        "unidad": "%",
        "metrica": "la ocupación P95 de CPU",
        "clave_valor": "cpu_usage_p95",
        "modo_evaluacion": "ocupacion_p95",
        "criterio": "CPU usage P95 >= 95 %",
        "descripcion": (
            "La ocupación P95 de CPU alcanza o supera el 95 % en el periodo "
            "analizado. Esto describe alta ocupación observada; por sí solo no "
            "demuestra un cuello de botella ni causalidad sobre el rendimiento."
        ),
    },
    "R-0005": {
        "id_regla": "R-0005",
        "id_regla_evaluacion": "ER-0005",
        "version_regla": "1.1.0",
        "version_evaluacion": "1.1.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "LIMITE_TERMICO_CPU_ALCANZADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "CPU_PACKAGE",
        "evidencias_requeridas": [
            "E-CPU-TEMP-MAX",
            "E-CPU-TJUNCTION-LIMIT",
        ],
        "parametros_evaluados": ["CPU_TJUNCTION_LIMIT"],
        "parametros_requeridos": ["CPU_TJUNCTION_LIMIT"],
        "modo_evaluacion": "limite_termico_cpu",
        "criterio": "Temperatura máxima CPU >= CPU_TJUNCTION_LIMIT resuelto",
        "descripcion": (
            "La temperatura máxima observada del CPU alcanza o supera el límite "
            "Tjunction resuelto para el procesador identificado. Esto describe "
            "la llegada al límite observado; no confirma por sí solo la causa."
        ),
    },
    "R-0006": {
        "id_regla": "R-0006",
        "id_regla_evaluacion": "ER-0006",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "ALTA_OCUPACION_GPU_OBSERVADA",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "GPU",
        "evidencias_requeridas": ["E-GPU-USAGE-P95"],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 95.0,
        "unidad": "%",
        "metrica": "la ocupación P95 de GPU",
        "clave_valor": "gpu_usage_p95",
        "modo_evaluacion": "ocupacion_p95",
        "criterio": "GPU usage P95 >= 95 %",
        "descripcion": (
            "La ocupación P95 de GPU alcanza o supera el 95 % en el periodo "
            "analizado. Esto describe alta ocupación observada; por sí solo no "
            "demuestra un cuello de botella ni causalidad sobre el rendimiento."
        ),
    },
    "R-0007": {
        "id_regla": "R-0007",
        "id_regla_evaluacion": "ER-0007",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "CPU",
        "evidencias_requeridas": ["E-CPU-THREAD-USAGE-P95"],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 95.0,
        "unidad": "%",
        "metrica": "la ocupación P95 del subproceso lógico más ocupado",
        "clave_valor": "cpu_thread_usage_p95",
        "modo_evaluacion": "observacion_umbral",
        "criterio": "P95 del máximo uso de subproceso CPU >= 95 %",
        "descripcion": (
            "La ocupación P95 del subproceso lógico más ocupado alcanza o supera "
            "el 95 % del periodo. Esto describe alta ocupación de al menos un "
            "subproceso; por sí sola no demuestra un cuello de botella ni causalidad."
        ),
    },
    "R-0008": {
        "id_regla": "R-0008",
        "id_regla_evaluacion": "ER-0008",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "MEMORIA_COMPROMETIDA",
        "evidencias_requeridas": ["E-MEMORY-COMMIT-PEAK-USAGE-PCT"],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 95.0,
        "unidad": "%",
        "metrica": "el uso máximo de memoria comprometida",
        "clave_valor": "memory_commit_peak_usage_pct",
        "modo_evaluacion": "observacion_umbral",
        "criterio": "Uso máximo del límite de compromiso >= 95 %",
        "descripcion": (
            "El uso máximo de memoria comprometida alcanza o supera el 95 % "
            "del límite de compromiso del sistema. Esto indica poco margen de "
            "compromiso restante, pero no demuestra paginación activa ni presión "
            "de memoria física."
        ),
    },
    "R-0009": {
        "id_regla": "R-0009",
        "id_regla_evaluacion": "ER-0009",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "INDICADOR_PROCHOT_CPU_OBSERVADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "CPU",
        "evidencias_requeridas": ["E-CPU-PROCHOT-ACTIVE-SAMPLES"],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 1.0,
        "unidad": "muestras",
        "metrica": "muestras válidas con el indicador PROCHOT activo",
        "clave_valor": "cpu_prochot_active_samples",
        "modo_evaluacion": "observacion_umbral",
        "criterio": "Muestras válidas con IA: PROCHOT activo >= 1",
        "descripcion": (
            "HWiNFO registró el indicador IA: PROCHOT activo en al menos una "
            "muestra válida. Es una observación del indicador y no identifica "
            "por sí sola la causa térmica ni otros motivos de limitación."
        ),
    },
    "R-0010": {
        "id_regla": "R-0010",
        "id_regla_evaluacion": "ER-0010",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "VRAM",
        "evidencias_requeridas": ["E-VRAM-USED-MAX", "E-VRAM-CAPACITY"],
        "parametros_evaluados": ["VRAM_CAPACITY"],
        "parametros_requeridos": [],
        "umbral": MARGEN_CRITICO_MEMORIA_MB,
        "unidad": "MB",
        "metrica": "el máximo observado de VRAM",
        "clave_valor": "utilizacion_maxima",
        "modo_evaluacion": "capacidad",
        "criterio": "Máximo de VRAM utilizada >= capacidad VRAM resuelta - 50 MB",
        "descripcion": (
            "El máximo de uso de VRAM se aproximó a la capacidad resuelta. "
            "Es una observación de pico y, por sí sola, no demuestra presión "
            "sostenida ni que haya causado episodios de rendimiento."
        ),
    },
    "R-0012": {
        "id_regla": "R-0012",
        "id_regla_evaluacion": "ER-0012",
        "version_regla": "1.0.0",
        "version_evaluacion": "1.0.0",
        "version_catalogo_tipos": VERSION_CATALOGO_TIPOS,
        "tipo_hipotesis": "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS",
        "naturaleza": "OBSERVACIONAL",
        "sujeto_evaluado": "CPU",
        "evidencias_requeridas": [
            "E-CPU-TJUNCTION-PROCHOT-COINCIDENT-SAMPLES"
        ],
        "parametros_evaluados": [],
        "parametros_requeridos": [],
        "umbral": 1.0,
        "unidad": "muestras",
        "metrica": (
            "muestras con temperatura CPU en Tjunction e IA: PROCHOT "
            "activo simultáneamente"
        ),
        "clave_valor": "cpu_tjunction_prochot_coincident_samples",
        "modo_evaluacion": "observacion_umbral",
        "criterio": (
            "Existe al menos una muestra en que CPU temperature >= "
            "Tjunction resuelto y IA: PROCHOT = Yes"
        ),
        "descripcion": (
            "En las mismas muestras, la temperatura CPU alcanzó Tjunction "
            "y HWiNFO registró IA: PROCHOT activo. Es una coincidencia de "
            "señales; PROCHOT no identifica por sí solo si la causa fue "
            "térmica, eléctrica o externa ni confirma pérdida de rendimiento."
        ),
    },
}


def _reglas_para_formulacion():
    """Devuelve las reglas con el contrato que consume hypothesis.py."""
    return {rule_id: dict(rule) for rule_id, rule in CATALOGO_REGLAS.items()}


def _reglas_para_evaluacion():
    """Deriva el contrato de evaluación sin repetir metadatos de reglas."""
    result = {}
    for rule_id, rule in CATALOGO_REGLAS.items():
        result[rule_id] = {
            "id_regla": rule["id_regla_evaluacion"],
            "version_regla": rule["version_evaluacion"],
            "tipo_hipotesis": rule["tipo_hipotesis"],
            "sujeto": rule["sujeto_evaluado"],
            "evidencias_requeridas": rule["evidencias_requeridas"],
            "parametros_requeridos": rule["parametros_requeridos"],
            "criterio": rule["criterio"],
            "modo_evaluacion": rule["modo_evaluacion"],
        }
        for field in (
            "umbral",
            "unidad",
            "metrica",
            "clave_valor",
            "naturaleza",
        ):
            if field in rule:
                result[rule_id][field] = rule[field]
    return result


REGLAS_INFERENCIA = _reglas_para_formulacion()
REGLAS_EVALUACION = _reglas_para_evaluacion()
