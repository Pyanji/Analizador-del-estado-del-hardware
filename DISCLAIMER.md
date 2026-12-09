# Aviso de uso, limitaciones y privacidad

Hardware Health Analyzer es una herramienta experimental. Usa este informe como orientación sobre las lecturas registradas, no como una confirmación de que un componente esté averiado o de que haya causado un problema.

## Qué significan los resultados

- El programa solo puede analizar los datos que HWiNFO haya incluido en el CSV. Puede faltar información o algún sensor puede no corresponder al componente esperado.
- Los picos del tiempo de imagen son grupos de mediciones del sensor. No demuestran por sí solos que la imagen se congelara o que la persona notara una pausa.
- Las reglas y los límites son experimentales y pueden no ser adecuados para todos los equipos, juegos o configuraciones.
- Una coincidencia entre una lectura y una incidencia no demuestra que una causara la otra.
- Las recomendaciones son pruebas opcionales. No garantizan una mejora. Para reparar el equipo o cambiar opciones que puedan afectar a su seguridad, consulta las instrucciones del fabricante o a un técnico cualificado.

No tomes decisiones de reparación, compra o configuración basándote únicamente en este informe. El programa se ofrece tal cual y sin garantía de que sus resultados sean completos o adecuados para una situación concreta.

## Datos y privacidad

El análisis se realiza localmente. El primer uso crea `tools/Hardware_Raw.json` con información recogida del equipo; según los dispositivos, puede incluir números de serie u otros identificadores. Los CSV y los informes también pueden incluir datos de la sesión o del hardware.

Esta versión no contiene una función para enviar CSV, informes o inventarios a los autores. La primera preparación puede conectarse a Internet para descargar Python y dependencias.

Antes de compartir un CSV, un informe o `Hardware_Raw.json`, revísalo y oculta cualquier dato que no quieras hacer público. No publiques inventarios generados en tu ordenador.

Este aviso explica el funcionamiento previsto y sus límites; no sustituye la licencia del código ni determina por sí solo su alcance legal.
