# Glosario del analizador

## Métricas y datos

- **Muestra válida:** valor numérico finito disponible para un sensor en una
  fila del periodo analizado.
- **Cobertura:** relación entre muestras válidas y muestras totales de una
  serie en el periodo. Se informa como recuento y porcentaje; no es una medida
  de carga ni de duración.
- **P05 / P95 / P99:** percentiles entre muestras de una serie. P05 describe
  la zona baja; P95 y P99 describen la zona alta. No son percentiles de cada
  fotograma individual cuando la fuente es una muestra agregada de HWiNFO.
- **Frame Time Presented (avg):** valor medio de Frame Time comunicado por
  HWiNFO para una muestra de telemetría; no es la secuencia de tiempos de cada
  fotograma.
- **Frame Time Presented (99%):** canal de percentil 99 comunicado por HWiNFO
  por muestra. El detector temporal lo usa cuando está disponible y utiliza
  (avg) como alternativa si falta.
- **Episodio temporal:** agrupación de muestras HWiNFO contiguas que cumplen
  Frame Time > 100 ms. No equivale a una secuencia de fotogramas ni identifica
  por sí sola una causa.

## Memoria

- **Pico de RAM cercano a capacidad:** muestra máxima de RAM utilizada a 50 MB
  o menos de la capacidad instalada. R-0002 es observacional; no demuestra que
  la condición sea sostenida ni que Windows esté paginando.
- **Presión física sostenida de RAM:** condición que requeriría poco margen de
  RAM física durante una parte significativa del periodo y corroboración
  temporal. No hay una regla de inferencia calibrada que la diagnostique.
- **Memoria comprometida (commit):** memoria virtual comprometida por Windows
  respecto del límite de compromiso. Un margen bajo es distinto de poca RAM
  física libre y no demuestra actividad de paginación.
- **VRAM P95:** percentil 95 de VRAM usada; R-0001 lo usa para representar
  proximidad repetida a la capacidad.
- **Pico de VRAM cercano a capacidad:** máximo de VRAM a 50 MB o menos de la
  capacidad resuelta; R-0010 lo informa como observación puntual.

## Razonamiento

- **Hipótesis observacional:** proposición respaldada que describe un hecho
  medido, como un pico de memoria, ocupación alta o alcanzar un límite térmico.
  No atribuye una causa ni se convierte automáticamente en diagnóstico.
- **Límite térmico alcanzado:** comparación entre temperatura observada y
  referencia resuelta. No equivale a throttling.
- **Throttling:** limitación efectiva de rendimiento por señal térmica o de
  potencia. No se considera confirmado sin indicadores validados y correlación
  temporal con pérdida de rendimiento.
- **NO_EVALUABLE:** estado cuando la evidencia o su cobertura no permiten
  decidir válidamente si una regla se cumple o se contradice.
- **Observación respaldada:** resultado que confirma que una señal descrita
  por una regla estuvo presente; no afirma por sí mismo una avería, causa o
  cuello de botella.

## Distribución para Windows

- **Instalador portable:** `dist/Instalador_Hardware_Health_Analyzer.exe`.
  Despliega los archivos en el perfil del usuario y prepara Python 3.14,
  NumPy y pandas.
- **BAT de análisis:** `Analizar_CSV_Hardware.bat` en el escritorio. Al
  arrastrarle un CSV de HWiNFO, ejecuta el analizador y guarda los informes
  junto al CSV.
