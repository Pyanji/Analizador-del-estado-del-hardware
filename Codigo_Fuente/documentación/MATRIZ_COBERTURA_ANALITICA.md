# Matriz de cobertura analítica

Estado: revisión del modelo implementado el 21/11/2026.

Este documento distingue las señales que el analizador muestra de las que
participan en una hipótesis y de las que pueden activar una recomendación.
Los umbrales descritos son reglas operativas del proyecto; no se presentan
como límites universales de rendimiento.

## Hipótesis, evaluación y recomendaciones

| Regla | Evidencia y criterio implementado | Clasificación del resultado | Recomendación |
|---|---|---|---|
| R-0001 — Presión de capacidad VRAM | VRAM P95 >= capacidad resuelta − 50 MB. | Hipótesis diagnóstica de presión repetida; no prueba causalidad sobre episodios. | REC-VRAM-001, prueba controlada de texturas/calidad. |
| R-0002 — Pico RAM cercano a capacidad | RAM máxima >= capacidad resuelta − 50 MB. | Observación puntual; no implica presión sostenida, paginación ni causa de tirones. | Ninguna: no existe regla implementada de presión física sostenida. |
| R-0003 — Límite térmico GPU alcanzado | Temperatura máxima Edge >= límite Edge o Hotspot >= límite Hotspot resuelto. | Observación térmica; no confirma throttling. | Ninguna por el límite aislado. |
| R-0004 — Alta ocupación CPU observada | CPU Usage P95 >= 95 %. | Observación; no implica cuello de botella ni causalidad. | Ninguna automática. |
| R-0005 — Límite térmico CPU alcanzado | Temperatura máxima CPU >= Tjunction resuelto. | Observación térmica; no confirma throttling. | Ninguna por el límite aislado. |
| R-0006 — Alta ocupación GPU observada | GPU Usage P95 >= 95 %. | Observación; no implica cuello de botella ni causalidad. | Ninguna automática. |
| R-0007 — Alta ocupación de subproceso CPU | P95 del subproceso lógico más ocupado >= 95 %. | Observación; no demuestra cuello de botella. | Ninguna automática. |
| R-0008 — Margen de memoria comprometida bajo | Uso máximo del límite de compromiso >= 95 %. | Observación; no demuestra paginación activa ni presión de RAM física. | REC-SYSTEM-001, revisar procesos y registrar fallos de página duros/s si se necesita comprobar paginación. |
| R-0009 — Indicador PROCHOT activo | Una o más muestras válidas con IA: PROCHOT activo. | Observación del indicador; no identifica la causa de limitación. | Ninguna automática. |
| R-0010 — Pico VRAM cercano a capacidad | VRAM máxima >= capacidad resuelta − 50 MB. | Observación puntual, separada de R-0001 (P95). | Ninguna automática. |

Las reglas y versiones se centralizan en `metrics/rule_catalog.py`; la
formulación y evaluación se ejecutan mediante `metrics/hypothesis.py` y
`metrics/evaluation.py`. Las recomendaciones se implementan en
`metrics/recomendations.py`. Actualmente pueden activarse REC-VRAM-001 por
R-0001 y REC-SYSTEM-001 por R-0008. Las reglas térmicas son observacionales y
no activan recomendaciones correctivas por sí solas.

Todas las reglas que usan estadísticas de series requieren cobertura completa
y verificable de la serie implicada. Si faltan los recuentos de muestras o la
serie contiene muestras no válidas, la hipótesis queda `NO_EVALUABLE`; no se
aplica un porcentaje mínimo general.

## Señales disponibles sin regla diagnóstica

Estas señales pueden aparecer como contexto o Evidencias, pero no generan por
sí solas una hipótesis diagnóstica ni una recomendación automática:

- FPS medio y percentiles bajos P1/P0.1 de HWiNFO; no se usan como objetivo
  configurado de FPS.
- Frame Time Presented (avg) y P99 por muestra. El detector de episodios usa
  P99 si existe y avg como alternativa; no representa una secuencia por frame.
  Los episodios >100 ms y R-0011 no prueban causalidad.
- CPU Busy, GPU Busy, relojes CPU/GPU y relojes efectivos.
- Uso de los límites térmicos GPU y temperatura de VRM/SSD.
- RAM física disponible, memoria comprometida y percentiles P05/P95 como
  contexto; no existe una regla validada de presión sostenida de RAM.
- Recuento de muestras de VRAM a 50 MB o menos de capacidad para distinguir
  picos aislados de ocupación próxima al límite durante el P95.
- Frecuencia de refresco; no se interpreta como objetivo de FPS.
- Memoria comprometida, margen de compromiso y porcentaje del archivo de
  paginación. El porcentaje de archivo de paginación no mide lecturas ni
  escrituras del disco.

Por tanto, el modelo no diagnostica actualmente cuello de botella CPU/GPU,
causa de tirones, saturación/rendimiento del SSD, fallo de alimentación,
degradación de reloj ni discrepancia con un objetivo FPS configurado por el
usuario.

## Decisión sobre memoria comprometida

`metrics/statistics.py` calcula el compromiso a partir de muestras alineadas y
conserva el punto máximo, P95, porcentaje P95 y margen P05. R-0008 describe
solo un margen comprometido bajo, sin atribuirlo a RAM física o paginación.
La actividad de paginación requiere contadores como fallos duros por segundo;
el porcentaje del archivo de paginación no mide lecturas ni escrituras.

La presión física sostenida de RAM queda pendiente hasta definir una condición
verificable que combine margen físico persistente y memoria comprometida, con
cobertura suficiente. No se presenta R-0002 (pico máximo) como esa regla.

## Validación de reglas

Las comprobaciones sintéticas están en `tools/test_hypothesis_rules.py`.
Incluyen casos positivos, límites inclusivos, valores inmediatamente inferiores,
parámetros no resueltos, sensores ausentes/no finitos, separación entre
observación y diagnóstico y activación de recomendaciones. No sustituyen la
revisión de informes generados con las capturas de referencia `BF6.CSV` y
`A tope.CSV`.
