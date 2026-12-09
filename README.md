<img width="1350" height="1061" alt="Informe_Diagnostico_Transiciones" src="https://github.com/user-attachments/assets/2cd0b01e-3fcd-4630-b43e-9954bb602ac4" />

Hardware Health Analyzer

Herramienta experimental y gratuita para leer archivos CSV exportados por HWiNFO y crear un resumen de las mediciones del equipo durante una sesión de juego.
Read in English

Qué hace

• Resume información de procesador, tarjeta gráfica, temperaturas y memoria cuando esos datos aparecen en la captura.
• Registra picos en las mediciones del tiempo de imagen. Un pico medido no significa necesariamente que la persona notara una pausa.
• Genera informes junto al CSV analizado.
El informe describe datos disponibles; no identifica por sí solo la causa de un problema. Lee el aviso de uso y privacidad antes de compartir capturas o informes.
Compatibilidad de idioma (HWiNFO64 e informes):
El analizador reconoce automáticamente los nombres de sensores exportados por HWiNFO64 tanto en español como en inglés, sin necesidad de cambiar la configuración de idioma del programa. Además, genera los informes tanto en español (por defecto, --lang es) como en inglés (--lang en o mediante Drag_Here_EN.bat).
<img width="1350" height="1061" alt="Informe_Diagnostico_Transiciones" src="https://github.com/user-attachments/assets/2cd0b01e-3fcd-4630-b43e-9954bb602ac4" />

Descargar en Windows

En Releases encontrarás dos opciones:
• Instalador: descarga Instalador_Hardware_Health_Analyzer.exe y ejecútalo. Instala el programa en tu cuenta de Windows y crea Analizar_CSV_Hardware.bat en el Escritorio. Arrastra uno o varios CSV de HWiNFO sobre ese archivo.
• Portable: descarga Hardware_Health_Analyzer_Portable.zip, extráelo y arrastra el CSV sobre Arrastrar_Aqui.bat (para informes en español) o sobre Drag_Here_EN.bat (para informes en inglés).
La primera preparación necesita Internet para obtener Python y sus dependencias. Si Python 3.14 no está disponible, se intenta instalar con winget.

Código fuente

El código fuente está en Codigo_Fuente/. El instalador y el portable se distribuyen por separado en Releases.

Alcance y limitaciones

El programa está en desarrollo y sus reglas son experimentales. Describe las lecturas disponibles; no es una herramienta de diagnóstico profesional y no demuestra por sí sola la causa de un problema, un cuello de botella ni que una irregularidad registrada se haya percibido durante el juego. Las recomendaciones son pruebas orientativas, no garantías de mejora. Lee DISCLAIMER.md.

Datos y privacidad

El análisis se ejecuta localmente y los informes se escriben en el equipo. La aplicación crea un archivo Hardware_Raw.json con información recogida del ordenador; según los dispositivos, puede contener números de serie u otros identificadores. No publiques ni compartas ese JSON, los CSV o los informes sin revisarlos y ocultar los datos que no quieras divulgar.
La instalación puede conectarse a Internet para descargar Python y las dependencias. El código de esta versión no implementa el envío de CSV o inventarios a los autores.

Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta también DISCLAIMER.md para conocer los límites del análisis. Las dependencias de terceros mantienen sus propias licencias.
Este archivo está disponible en español y en inglés (README_EN.md). Los informes generados pueden emitirse en ambos idiomas.
