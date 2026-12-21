# Desarrollo y distribución en Windows 11

## Compilar 1.3.0 en este equipo

Usa `construir.cmd --makensis build/compiler/ucrt64/bin/makensis.exe --salida release/1.3.0` con el paquete UCRT64 de NSIS 3.13 de MSYS2 extraído en build/compiler. Para este paquete se puede definir temporalmente NSISDIR apuntando a build/compiler/ucrt64/share/nsis. Para otra instalación indica su ruta a makensis.exe. Este proceso ejecuta las pruebas, genera el ejecutable x64 con PyInstaller, prueba su OCR y crea la portátil, el instalador, las fuentes y las sumas SHA-256. La versión NSIS permite actualizar el instalador NSIS anterior. El paquete no tiene firma digital. Los scripts CMD se reservan para desarrollo. El ejecutable de distribución y sus llamadas al OCR funcionan sin consola.

La etiqueta Git local `recuperacion-1.1.0` identifica las fuentes previas a esta actualización. Los entornos de Python, paquetes generados, pruebas de instalación y copias de preferencias de prueba se mantienen fuera de Git.

## Trasladar el proyecto

1. Extrae **FlaskManager-Source.zip** en una carpeta permanente, por ejemplo `C:\Projects\FlaskManager`.
2. Abre la carpeta que contiene `app.py` en Codex local. Los recursos viven en el proyecto y las preferencias de usuario permanecen separadas.
3. Para crear un punto de recuperación en Git local, abre una terminal en la carpeta y ejecuta

   ```powershell
   git init
   git add .
   git commit -m "Base de Flask Manager 1.1"
   ```

   Los cambios se pueden mantener en esa carpeta. No se necesita un repositorio remoto.

## Ejecutar y probar

Instala **Python 3.12 x64** como prerrequisito para desarrollar. `iniciar.cmd` comprueba versión y arquitectura, crea `.venv`, instala dependencias cuando cambian sus archivos y verifica el OCR privado incluido. El primer aprovisionamiento de paquetes de desarrollo requiere Internet. La preparación de Tesseract se hace mediante el ZIP incluido, sin contacto con fuentes externas.

- `iniciar.cmd --simulador` abre el simulador.
- `iniciar.cmd --diagnostico` abre el diagnóstico gráfico.
- `diagnostico.cmd` genera un informe JSON y lo abre en el Bloc de notas.
- `\.venv\Scripts\python.exe -m pytest -v` desde PowerShell ejecuta las pruebas. Usa `.` antes de la ruta si PowerShell lo requiere, como en `./.venv/Scripts/python.exe -m pytest -v`.

En Linux, instala `requirements-dev.txt` en un virtualenv y utiliza `python app.py --simulador`. Si usas un entorno sin escritorio, establece `QT_QPA_PLATFORM=offscreen`. Para la prueba de OCR local de Linux se usa el Tesseract disponible en ese host. El binario privado incluido es PE x64 para Windows.

## Compilar y producir los paquetes

Como alternativa a la distribución NSIS, instala [Inno Setup 6.4 o superior](https://jrsoftware.org/isdl.php) en el equipo de desarrollo. Ejecuta `construir.cmd`. El proceso verifica el redistribuible, ejecuta Pytest, compila con PyInstaller, arranca el ejecutable en una ruta de prueba con espacios y caracteres acentuados, ejecuta el diagnóstico OCR del binario, compila el instalador y crea los ZIP con manifiesto y SHA-256.

El destino predeterminado es `release\1.3.0\`.

- `FlaskManager-1.3.0-Setup.exe` para instalación por usuario sin conexión.
- `FlaskManager-1.3.0-Portable.zip` para ejecutar tras extraer. El marcador `portable.flag` conserva la configuración local.
- `FlaskManager-Source.zip` para seguir desarrollando.
- `MANIFEST.json`, `SHA256SUMS.txt`, `RELEASE-NOTES.txt` y `DIAGNOSTICO-COMPILADO.json`.

`construir.cmd --sin-instalador` genera la portátil, fuentes y comprobaciones sin Inno Setup. Puedes indicar otra carpeta con `--salida RUTA` o el compilador con `--iscc RUTA`. En Linux, `python tools/release.py --solo-fuentes` prepara el ZIP de fuentes y la evidencia de integridad. La compilación de la aplicación para Windows requiere un intérprete Windows x64. La versión se toma de `config/version.py`.

La base 1.1.0 usó NSIS 3.11. Las versiones 1.1.1 a 1.3.0 usan **NSIS 3.13 x64**. Para reproducirlo a partir de una portátil ya compilada, instala NSIS y ejecuta `python tools/build_nsis.py release/1.3.0/FlaskManager-1.3.0-Portable.zip release/1.3.0/FlaskManager-1.3.0-Setup.exe --makensis build/compiler/ucrt64/bin/makensis.exe`. El script comprueba el PE x64 y los recursos de OCR antes de invocar el compilador. Mantén el mismo tipo de instalador para las actualizaciones. Si cambias de NSIS a Inno Setup, desinstala primero conservando tus preferencias.

PyInstaller usa **onedir**. Qt, Python, OpenCV y sus bibliotecas privadas se conservan como archivos independientes. El ejecutable de OCR, su conjunto de DLL y el modelo se empaquetan juntos bajo `_internal\ocr`. Esto evita una extracción temporal en cada arranque y permite reemplazar los componentes redistribuidos si sus licencias lo permiten. El instalador se genera desde el directorio compilado antes de añadir el marcador portátil.

## Arquitectura y captura

`Runtime` publica un estado compartido. Mantiene por separado la identidad de la ventana, geometría, monitor, DPI, foco, sesión del motor, lecturas y configuración. `gui/desktop.py` usa ese estado para la bandeja y los overlays. `core/windows_overlay.py` contiene los enlaces Win32 y DWM. El simulador sustituye la salida de teclado por un registro. Cada ranura admite el campo opcional `group`, con valor nulo o una letra de A a E. Al leer archivos anteriores, su ausencia equivale a Independiente. FlaskController mantiene tanto los turnos de grupo como los temporizadores individuales. Runtime y Simulation usan la misma clase con sus respectivas salidas. La prueba nativa tools/check_group_receiver.py valida el envío a KeyboardProbe con un detector limitado al proceso de ensayo.

El indicador usa una superficie de Qt sin bordes, con transparencia, clics pasantes y presentación sin activación. Win32 lo posiciona junto al juego en el orden de ventanas de su grupo. DWM aporta límites visibles y estado de ocultación para detectar si otra ventana ocupa su ubicación. El panel interactivo es una superficie aparte, con foco mientras está abierto y un formulario compartido con la ventana principal.

La captura continua toma solo regiones calibradas. El indicador busca una ubicación que no cruza esas regiones y la captura verifica de nuevo su geometría antes y después de leer. Se solicita además exclusión de captura para ambas superficies y se ocultan durante la calibración. El lector numérico procesa como máximo una tarea a la vez mediante un proceso privado de Tesseract que se cancela al salir. La lectura de esferas vectoriza la geometría con NumPy y OpenCV.

Consultar la [matriz gráfica y las comprobaciones de aceptación](aceptacion-windows.md) antes de publicar.

El paquete original de Tesseract se guarda en partes numeradas en assets. El script tools/prepare_ocr.py las reúne en memoria, verifica el SHA-256 del ZIP original y valida los componentes. El usuario final recibe un único ZIP portátil.
