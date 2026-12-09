# Hardware Health Analyzer

Herramienta experimental y gratuita para leer archivos CSV exportados por HWiNFO y crear un resumen de las mediciones del equipo durante una sesión de juego.

## Qué hace

- Resume información de procesador, tarjeta gráfica, temperaturas y memoria cuando esos datos aparecen en la captura.
- Registra picos en las mediciones del tiempo de imagen. Un pico medido no significa necesariamente que la persona notara una pausa.
- Genera informes junto al CSV analizado.

El informe describe datos disponibles; no identifica por sí solo la causa de un problema. Lee el [aviso de uso y privacidad](DISCLAIMER.md) antes de compartir capturas o informes.
 **Requisito importante (Idioma de HWiNFO64):** 
> Esta versión (`v1.0.0`) reconoce únicamente los nombres de sensores exportados por **HWiNFO64 configurado en español**. Si utilizas HWiNFO64 en inglés u otro idioma, cámbialo a español en *Settings > General > Language* antes de grabar el registro CSV.

<img width="1350" height="1091" alt="Informe_Diagnostico" src="https://github.com/user-attachments/assets/74f29094-b67e-4ac1-ad36-c0fa44198c2c" />

## Descargar en Windows

En **Releases** encontrarás dos opciones:

- **Instalador:** descarga `Instalador_Hardware_Health_Analyzer.exe` y ejecútalo. Instala el programa en tu cuenta de Windows y crea `Analizar_CSV_Hardware.bat` en el Escritorio. Arrastra uno o varios CSV de HWiNFO sobre ese archivo.
- **Portable:** descarga `Hardware_Health_Analyzer_Portable.zip`, extráelo y arrastra el CSV sobre `Arrastrar_Aqui.bat`.

La primera preparación necesita Internet para obtener Python y sus dependencias. Si Python 3.14 no está disponible, se intenta instalar con `winget`.

## Código fuente

El código fuente está en `Codigo_Fuente/`. El instalador y el portable se distribuyen por separado en **Releases**.

## Alcance y limitaciones

El programa está en desarrollo y sus reglas son experimentales. Describe las lecturas disponibles; no es una herramienta de diagnóstico profesional y no demuestra por sí sola la causa de un problema, un cuello de botella ni que una irregularidad registrada se haya percibido durante el juego. Las recomendaciones son pruebas orientativas, no garantías de mejora. Lee [DISCLAIMER.md](DISCLAIMER.md).

## Datos y privacidad

El análisis se ejecuta localmente y los informes se escriben en el equipo. La aplicación crea un archivo `Hardware_Raw.json` con información recogida del ordenador; según los dispositivos, puede contener números de serie u otros identificadores. No publiques ni compartas ese JSON, los CSV o los informes sin revisarlos y ocultar los datos que no quieras divulgar.

La instalación puede conectarse a Internet para descargar Python y las dependencias. El código de esta versión no implementa el envío de CSV o inventarios a los autores.

## Licencia

Este proyecto se distribuye bajo la licencia [MIT](LICENSE). Consulta también [DISCLAIMER.md](DISCLAIMER.md) para conocer los límites del análisis. Las dependencias de terceros mantienen sus propias licencias.

La copia está preparada en español. La traducción completa al inglés se publicará en una etapa posterior.
