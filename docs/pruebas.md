# Informe de desarrollo de Flask Manager 1.1.0

## Implementación

- Se conservaron las cinco ranuras, las reglas del motor y el simulador. El motor mantiene los temporizadores independientes, detiene los envíos si pierde el foco y necesita activación manual después de cerrar el juego.
- El programa detecta la ventana, monitor y DPI. El indicador compacto usa Qt y la composición de escritorio con orden de ventanas Win32 y geometría DWM. El panel F9 comparte formulario y modelo con la ventana principal. La bandeja permite restaurar, activar, cambiar la visibilidad y cerrar completamente.
- Se incorporó Tesseract 5.5.4 para Windows x64, publicado por MSYS2, con el modelo inglés de tessdata_fast 4.1.0. El ZIP privado contiene 30 paquetes de origen representados en el manifiesto, las DLL transitivas, una imagen de comprobación en la aplicación y textos de licencia. El programa usa el directorio privado para localizar ejecutable y datos. La DLL con el alias `zlib1.dll` se restauró durante la preparación para cerrar las importaciones del paquete.
- La distribución usa PyInstaller onedir. Incluye Python, Qt/PySide6, Pillow, OpenCV, NumPy, MSS, runtimes privados y recursos. El instalador candidato se compiló con NSIS 3.11. El proyecto conserva la configuración Inno Setup para compilar localmente. Ambos definen una instalación por usuario, accesos directos, inicio opcional y conservación de preferencias al desinstalar.

## Resultados ejecutados

**84 pruebas aprobadas en Linux x86_64** con Python 3.12.14, PySide6 Essentials 6.12.0 y Pytest 9.2.0. El [registro de Pytest](pytest.txt) detalla cada caso.

- **Unitarias:** motor, migración desde v1.0, conflictos F8/F9, registros sin repetición, geometría y señales de ocultación con dobles de Win32, dependencias y resolución de recursos.
- **Integración y simulación:** detección tardía, cierre y reapertura, restauración de ventana, gestión de bandeja con Qt, panel F9 y sincronización, recortes protegidos, cancelación y recolección efectiva de un subproceso OCR.
- **Binarios y reconocimiento:** se verificaron el SHA-256 del ZIP OCR, los hashes de sus archivos y la arquitectura PE x64 de ejecutable y DLL. Se inspeccionaron las importaciones PE. El diagnóstico del PyInstaller de Linux reconoció **25 %** con el OCR disponible en Linux y comprobó los metadatos de las dependencias empaquetadas.
- **Candidato Windows bajo Wine:** se ejecutaron 84 pruebas con CPython para Windows 3.12.10 en Wine 11. PyInstaller produjo un PE x64. El ejecutable empaquetado, ejecutado desde una ruta con espacios y caracteres acentuados, reconoció **25 %** con Tesseract privado. El diagnóstico en Wine también comprobó una captura de 16 × 16 píxeles y el registro de F8 y F9.
- **Selección de instalador:** el instalador del compilador Inno Setup no pudo completarse en Wine. Se seleccionó NSIS en Linux para ensamblar un instalador Windows x64 a partir del directorio compilado. Los binarios de compatibilidad utilizados en Wine quedaron fuera de la distribución.
- **Ciclo de instalación en Wine:** instalación silenciosa, OCR desde el programa instalado con PATH limitado al directorio de Windows, reinstalación conservando las preferencias y desinstalación silenciosa conservando archivos ajenos al paquete. [Registro de las comprobaciones](aceptacion-wine.txt)

La apertura visible con el backend nativo de Qt encontró una función de color que Wine no implementa, `WcsCreateIccProfile`. La prueba de instalación y diagnóstico usó Qt offscreen. La presentación de ventanas, la bandeja y los overlays requieren la prueba de escritorio de Windows 11.

Las pruebas del entorno real de Windows 11, Windows limpio sin conexión, dos monitores y los modos gráficos del juego siguen en la [lista de aceptación](aceptacion-windows.md).

## Validación local en Windows 11 — 23 de noviembre de 2026

Se preparó Python 3.12.16 x64 dentro de `build/python` mediante uv y se creó `.venv` con las dependencias fijadas del proyecto. No se registró ese intérprete en Windows ni se modificó el PATH. `iniciar.cmd` puede utilizar directamente el entorno ya creado.

- **84 pruebas aprobadas en Windows nativo**, sin omisiones, en 4,89 segundos. [Registro de Pytest](pytest-windows.txt)
- `pip check` no encontró dependencias incompatibles. Se verificó y extrajo el paquete privado de Tesseract 5.5.4.
- El diagnóstico confirmó OCR **25 %**, captura de escritorio de 16 × 16 píxeles, composición DWM y disponibilidad de F8/F9. Detectó un XG27ACS de 2560 × 1440 y un SE2717H/HX de 1080 × 1920, ambos al 100 % de escala. [Diagnóstico local](diagnostico-windows.json)
- En el simulador visible se comprobó el arranque inactivo, activación y desactivación mediante F8, suspensión por configuración mediante F9 y reanudación al cerrar el panel. Se abrió y cerró la ventana de prueba. Se dejó abierto el simulador con el motor inactivo y una ruta de preferencias de prueba bajo `build`.

El primer diagnóstico bajo el aislamiento del agente no pudo registrar F8/F9; al ejecutarlo en el escritorio normal ambas teclas estuvieron disponibles. La captura automatizada no permite certificar visualmente las superficies excluidas de captura. Siguen pendientes la aceptación completa de overlays y bandeja, el movimiento entre monitores, las escalas distintas, los modos gráficos del juego y la instalación limpia sin conexión. Estas comprobaciones locales usan el código fuente y no validan aún un ejecutable compilado o un instalador.

## Rendimiento medido en Linux

| Operación | Medición |
| --- | --- |
| OCR local de la imagen sintética de 275 × 66 | Mediana de 20 lecturas, **112,96 ms**, con el inicio de Tesseract incluido |
| Estimador de esfera sobre imagen sintética de 150 × 150 | Mediana de 300 lecturas, **0,099 ms**, con OpenCV y NumPy |
| Simulador Qt con panel abierto | **0,141 s** de CPU en **4,75 s** |
| RSS máximo del proceso durante la misma sesión | **121.208 KiB**, tras las mediciones de visión y con Qt cargado |

No se midieron GPU ni impacto sobre el juego. El modo de pantalla completa exclusiva puede impedir que la composición de escritorio aparezca sobre el juego. La aceptación del teclado dirigido y el efecto de F8/F9 con el cliente real requieren su propia comprobación.

Durante las pruebas se corrigieron el conflicto con F9 al migrar una asignación anterior, las muestras pendientes tras cambiar de foco, la cancelación de procesos OCR y las comillas de las rutas de Windows en las entradas del instalador.

## Archivos principales

| Creados | Actualizados |
| --- | --- |
| `core/overlay_layout.py`, `core/windows_overlay.py`, `core/windows_lifecycle.py`, `core/diagnostics.py` | `core/runtime.py`, `core/session_manager.py`, `core/window_detector.py`, `core/keyboard_controller.py`, `core/flask_controller.py` |
| `gui/desktop.py`, `gui/diagnostics_window.py`, `vision/ocr_runtime.py` | `gui/main_window.py`, `gui/flask_settings.py`, `vision/capture.py`, `vision/numeric_reader.py`, `vision/orb_reader.py` |
| `assets/`, `config/resources.py`, `config/version.py`, `tools/`, instaladores Inno Setup y NSIS, `diagnostico.cmd` | `FlaskManager.spec`, `app.py`, `config/settings.py`, perfil PoE 1, scripts CMD y dependencias |
| Pruebas de escritorio, OCR privado y distribución. Guías de usuario, desarrollo, licencias y aceptación | Pruebas existentes, README y guía de calibración |

Para continuar, extrae el ZIP de fuentes y abre la carpeta en Codex local. [Procedimiento de compilación](desarrollo.md)
