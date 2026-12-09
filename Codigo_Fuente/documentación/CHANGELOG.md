## 2026-12-08 — Validación R-0011 con estancias de mapa

- Contrastada la firma R-0011 con dos capturas anotadas: 13/13 clics C.T. tuvieron un episodio compatible y no hubo coincidencias R-0011 dentro de 7 estancias S.T. Cuatro episodios adicionales con la firma no tenían marca C.T. y quedan sin atribución.
- Se conserva la firma y sus umbrales; se actualiza R-0011 a 2.1.0 y se explicita en la salida técnica que una coincidencia no confirma la acción de usuario.

## 2026-11-21 — Alineación de documentación

- Actualizados README y guía rápida del portable para reflejar el instalador, la preparación automática y el uso de arrastrar CSV al BAT desde cualquier ubicación, con informes junto al CSV.
- Sincronizados SPEC-0002–SPEC-0008, la matriz y el glosario con las métricas, cobertura, diez reglas activas, separación de observaciones/diagnósticos, recomendaciones vigentes e informes temporales.
- Corregidos DEC-0004 y el axioma sobre Hipótesis para admitir proposiciones observacionales no causales. Reescrito DT-0004 según la firma R-0011 v2.0.0 vigente; se retiró la descripción previa basada en SSD y reloj efectivo.
- Documentada la paridad observada de resultados entre proyecto y portable sin afirmar identidad textual de los informes.
## 2026-11-21 — Cobertura, observaciones de memoria y distribución portable

- Centralizadas diez reglas activas de formulación/evaluación en `metrics/rule_catalog.py`; versión del catálogo de tipos: 1.6.0.
- R-0001 usa VRAM P95 para distinguir presión repetida; R-0010 conserva por separado el pico máximo como observación. R-0002 ahora clasifica un pico de RAM próximo a capacidad como `PICO_RAM_CERCANO_CAPACIDAD_OBSERVADO`; no afirma presión sostenida ni activa una recomendación de falta de RAM.
- Añadidos P05, recuentos de muestras válidas/totales y porcentaje de cobertura a las estadísticas. Las reglas que dependen de series de estadísticas completas quedan `NO_EVALUABLE` si falta cobertura verificable o la serie es parcial; no se introdujo un porcentaje mínimo general.
- Los límites térmicos CPU/GPU son observaciones, no diagnósticos de throttling. Las recomendaciones térmicas solo se activan ante una hipótesis diagnóstica respaldada; con las reglas vigentes, alcanzar el límite por sí solo no las activa.
- Ampliado el informe con cobertura, contexto RAM/compromiso, frecuencia y muestras afectadas por episodios, invalidación de muestras, contexto temporal y recuento de muestras de VRAM a 50 MB o menos de capacidad.
- El detector temporal usa Frame Time Presented (99%) si está disponible y recurre a (avg) si no; R-0011 conserva la firma experimental de la versión 2.0.0. Se alinearon la selección P99 y las señales R-0011 del portable con el proyecto principal.
- Comparación del análisis de `nueva.CSV`: ambos pipelines dieron los mismos 6055 registros analizados, métricas comparadas, 29 episodios (23 solapados), clasificación R-0011 (10/2/11), hipótesis, estado diagnóstico y recomendaciones. El texto de los informes no es idéntico porque el portable añade cobertura y campos informativos.
- Comprobaciones dirigidas: serie parcial -> `NO_EVALUABLE`; R-0002 dentro del margen -> observación de pico. Sintaxis revisada en los módulos Python y scripts PowerShell modificados.
- Creado `dist/Instalador_Hardware_Health_Analyzer.exe` con fuentes en `installer/`. El instalador despliega el portable en `%LOCALAPPDATA%`, prepara Python 3.14 y NumPy/pandas y crea `Analizar_CSV_Hardware.bat` en el escritorio. La instalación inicial requiere Internet si debe descargar Python o dependencias.

## 2026-11-17 — Retirada de percentiles FPS por muestra

- Eliminados del cálculo activo, las Evidencias y el informe los percentiles P1/P0.1 de las lecturas FPS de HWiNFO, porque no representan percentiles de fotogramas individuales ni participan en reglas, diagnóstico o recomendaciones.
- Se conserva el FPS medio de HWiNFO y el análisis temporal de Frame Time.

## 2026-11-17 — Cierre de cobertura de hipótesis y validación

- Añadida `MATRIZ_COBERTURA_ANALITICA.md`, que separa métricas, evidencias, seis reglas activas, cuatro recomendaciones y señales solo descriptivas.
- La memoria comprometida permanece como contexto; no se añadió un diagnóstico porque aún no hay una condición validada que la distinga de la presión de RAM física.
- Ampliadas las pruebas de reglas de 14 a 26 casos; las 26 pasan. Las capturas de referencia BF6 y A tope también pasan la regresión de selección de sensores con referencias separadas por CSV.
- Ejecutado el flujo completo con `A tope.CSV` y `BF6.CSV`; ambos informes de diagnóstico y trazabilidad se generaron y sus resultados esperados se verificaron.
- Sustituida una flecha Unicode por `->` en la salida de `main.py`, porque una consola Windows CP1252 impedía terminar el proceso. La ejecución completa volvió a pasar sin forzar UTF-8.

## 2026-11-16 — Robustez de la actualización automática del inventario

- Corregido el recuento de controladores de vídeo en `tools/Obtener_hardware.ps1` cuando Windows devuelve una sola GPU.
- `main.py` rechaza y revierte inventarios nuevos sin registros de CPU, GPU o memoria, aunque el recolector termine con código 0.

## 2026-11-16 — Renovación periódica del inventario de hardware

- `main.py` comprueba `collected_at` antes de resolver el hardware. Si el inventario tiene 30 días o más, o carece de fecha válida, intenta ejecutar el recolector local `tools/Obtener_hardware.ps1`.
- El mensaje de inicio distingue la primera recogida de la renovación de un inventario antiguo o sin fecha válida.
- El informe de trazabilidad presenta la fecha de recogida como `HH:MM DD/MM/AAAA`, en hora local.

## 2026-11-16 — Paquete portátil para Windows

- Preparada una copia mínima del analizador para pendrive, con un script de PowerShell que crea un entorno Python aislado e instala las dependencias si faltan.
- Si la renovación falla, vence el tiempo de espera o el resultado no contiene un inventario nuevo y válido, se restaura el archivo anterior y el análisis continúa con un aviso.
- El informe de origen muestra la fecha UTC de recogida para facilitar su revisión.

## 2026-11-16 — Simplificación de hipótesis y recomendaciones

- El informe textual muestra solo tipo y proposición para hipótesis respaldadas; elimina numeración, regla, estado y detalles internos de evaluación.
- Diagnóstico y recomendaciones se expresan en lenguaje directo, sin repetir estado ni metadatos de activación.

## 2026-11-15 — Cierre de reglas observacionales y calidad de datos

- Añadida R-0006/ER-0006 para ocupación P95 de GPU igual o superior al 95 %, clasificada como observación de telemetría; no implica cuello de botella, causalidad ni recomendación automática.
- Las estadísticas de sensores sin muestras finitas quedan como no disponibles y no generan Evidencias ni hipótesis. La detección del perfil de carga también ignora muestras no finitas.
- Actualizado el catálogo de tipos de hipótesis a la versión 1.2.0 en SPEC-0004, SPEC-0005 y SPEC-0006.
- Añadida `tools/test_hypothesis_rules.py` con catorce comprobaciones sintéticas de reglas, límites, datos ausentes, combinación de hipótesis y recomendaciones. Las catorce comprobaciones se ejecutaron correctamente en Python 3.14 con NumPy y pandas instalados.
- La validación con capturas reales sigue pendiente para ocupación GPU P95 >= 95 % y sensores clave ausentes; los CSV disponibles no contienen esos casos.

## 2026-10-29 — Recomendación para anomalía térmica CPU

- Implementada `REC-CPU-001`, activada sólo cuando `R-0005` (`ANOMALIA_TERMICA`) está respaldada.
- Añadida a SPEC-0008 la condición de aplicación y el límite de interpretación de la recomendación.
- La observación de ocupación CPU alta (`R-0004`) no activa esta recomendación.

## 2026-10-28 — Regla térmica CPU y reconciliación normativa

- Añadidas R-0005/ER-0005 para comparar la temperatura máxima CPU con `CPU_TJUNCTION_LIMIT` resuelto, sin renumerar R-0001 a R-0004.
- Actualizadas las secciones de implementación vigente de SPEC-0004 y SPEC-0006 para describir las reglas y evidencias actuales; ajustada la referencia de tipos en SPEC-0005.
- Ampliado el catálogo cerrado de tipos de hipótesis en SPEC-0004 a la versión 1.1.0 para incluir los tipos utilizados por R-0001 a R-0004; la versión del catálogo se conserva en el contexto de formulación.
- No se modificaron los criterios de R-0011.

## 2026-10-28 — Limpieza del módulo de diagnóstico

- Eliminadas de `metrics/diagnosis.py` una segunda clasificación duplicada de hipótesis y una devolución inalcanzable.
- Sin cambios en los criterios de R-0011 ni en los umbrales de las reglas existentes.

## 2026-09-07 — Corrección de la referencia CapFrameX

- Eliminada la métrica `fps_capframex` calculada a partir de `Frame Time Presented (avg)` de HWiNFO.
- Se determinó que esa columna contiene un valor agregado por muestra de telemetría y no la secuencia individual de Frame Times necesaria para reproducir las métricas de CapFrameX.
- Se mantiene intacta la medición FPS directa de HWiNFO.
- La validación exacta de métricas CapFrameX queda pendiente de una captura/exportación real de CapFrameX del mismo escenario.



## 2026-09-05

### Validación CapFrameX — preparación metodológica

- Se incorporó en `metrics/statistics.py` una referencia independiente de métricas FPS derivadas de Frame Time compatible con la metodología de CapFrameX.
- Se conserva intacta la medición FPS obtenida de HWiNFO; no se sustituyen todavía métricas existentes.
- El informe textual muestra ambas referencias para evitar confundir una medición FPS directa con el FPS calculado a partir de Frame Time.
- La validación empírica contra CapFrameX queda pendiente de disponer de una captura/exportación real del mismo escenario.



## 2026-09-05 — Integración estable de parámetros e hipótesis

- Eliminada la arquitectura experimental basada en `resolvers/` y en un catálogo independiente `tools/reference_parameters.json`.
- Integrada la resolución de parámetros en `config.py`, manteniendo los componentes existentes como única arquitectura válida.
- Integrada la identificación de parámetros `RESUELTO` / `NO_RESUELTO` / `NO_APLICABLE` con trazabilidad.
- Formalizadas las Evidencias generadas por `metrics/evidence.py` con identificador, tipo, contenido, origen y contexto.
- Implementada la regla de inferencia `R-0001` para `ANOMALIA_TERMICA` sobre `CPU_PACKAGE`.
- Implementada la regla de evaluación `ER-0001` para la misma hipótesis.
- `main.py` vuelve a actuar como orquestador sin contener reglas técnicas.
- `text_exporter.py` presenta hipótesis, evaluación y contexto sin aplicar lógica propia.
- No se introducen valores térmicos genéricos para GPU; los parámetros no resueltos permanecen explícitamente como `NO_RESUELTO`.
## 2026-11-21 — Crédito en los informes

- Añadido al final del informe de análisis y del informe de origen/trazabilidad el crédito «Proyecto realizado por Daniel Jaén y ChatGPT», tanto en el proyecto principal como en el portable.

