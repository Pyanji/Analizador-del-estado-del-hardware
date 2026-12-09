# Hardware Health Analyzer

Herramienta experimental y gratuita para leer archivos CSV exportados por HWiNFO y crear un resumen de las mediciones del equipo durante una sesión de juego.

[Read in English](README_EN.md)

## Qué hace

- Resume información de procesador, tarjeta gráfica, temperaturas y memoria cuando esos datos aparecen en la captura.
- Registra picos en las mediciones del tiempo de imagen. Un pico medido no significa necesariamente que la persona notara una pausa.
- Genera informes junto al CSV analizado.
<img width="615" height="1376" alt="Informe_Diagnostico_FO76" src="https://github.com/user-attachments/assets/e421bf00-fb03-417d-9748-1a488b29b1cc" />


El informe describe los datos disponibles; no identifica por sí solo la causa de un problema. Lee el [aviso de uso y privacidad](DISCLAIMER.md) antes de compartir capturas o informes.

## Compatibilidad de idioma

El analizador reconoce nombres de sensores HWiNFO en español e inglés. Genera informes en español por defecto; puedes elegir inglés con `--lang en` o usando `Drag_Here_EN.bat` en el portable. Para español, usa `--lang es` o `Arrastrar_Aqui.bat`.

## Descargar en Windows

En [Releases](../../releases) encontrarás dos opciones:

- **Instalador:** descarga `Instalador_Hardware_Health_Analyzer.exe` y ejecútalo. Instala el programa en tu cuenta de Windows y crea `Analizar_CSV_Hardware.bat` en el Escritorio. Arrastra uno o varios CSV de HWiNFO sobre ese archivo.
- **Portable:** descarga `Hardware_Health_Analyzer_Portable.zip`, extráelo y arrastra el CSV sobre `Arrastrar_Aqui.bat` para informes en español o `Drag_Here_EN.bat` para informes en inglés.

La primera preparación necesita conexión a Internet para obtener Python y sus dependencias. Si Python 3.14 no está disponible, se intenta instalar mediante winget.

## Código fuente

El código fuente está en [`Codigo_Fuente/`](Codigo_Fuente/). El instalador y el portable se distribuyen por separado en Releases.

## Alcance y limitaciones

El programa está en desarrollo y sus reglas son experimentales. Describe las lecturas disponibles; no es una herramienta de diagnóstico profesional y no demuestra por sí sola la causa de un problema, un cuello de botella ni que una irregularidad registrada se haya percibido durante el juego. Las recomendaciones son pruebas orientativas, no garantías de mejora. Lee el [aviso de uso y privacidad](DISCLAIMER.md).

## Datos y privacidad

El análisis se ejecuta localmente y los informes se escriben en el equipo. La aplicación crea `Hardware_Raw.json` con información recogida del ordenador; según los dispositivos, puede contener números de serie u otros identificadores. No publiques ni compartas ese JSON, los CSV o los informes sin revisarlos y ocultar los datos que no quieras divulgar.

La instalación puede conectarse a Internet para descargar Python y las dependencias. El código de esta versión no implementa el envío de CSV o inventarios a los autores.

## Licencia

Este proyecto se distribuye bajo la licencia [MIT](LICENSE). Consulta también [DISCLAIMER.md](DISCLAIMER.md) para conocer los límites del análisis. Las dependencias de terceros mantienen sus propias licencias. La documentación está disponible en español e inglés; los informes también pueden generarse en ambos idiomas.
