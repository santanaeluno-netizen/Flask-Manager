# Avisos y procedencia de terceros

## Aplicación y empaquetado

- **CPython 3.12** se distribuye como runtime privado con licencia PSF. El aviso está en `licenses/python`. [CPython](https://github.com/python/cpython/tree/v3.12.16)
- **PySide6 Essentials y Shiboken 6.12.0** se obtienen de los wheels oficiales de Qt en PyPI. El runtime de **Qt 6.12.0** se carga con bibliotecas dinámicas reemplazables. Se incluyen GPLv3 y LGPLv3 en `licenses/qt` y avisos de distribución en los metadatos. Para reemplazar las bibliotecas, cierra Flask Manager y usa una compilación compatible de Qt/PySide en la carpeta privada del mismo paquete. No se impone una prohibición de ingeniería inversa con el fin de depurar modificaciones a esos componentes. [Código PySide y Shiboken](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.0) · [Código Qt](https://github.com/qt/qtbase/tree/v6.12.0) · [Avisos de Qt](https://doc.qt.io/qt-6/licenses-used-in-qt.html)
- **Pillow 13.0.0**, **MSS 10.2.0**, **NumPy 2.3.5** y **OpenCV headless 4.13.0.92** conservan las licencias y avisos de los wheels, incluidos los de componentes secundarios, en los metadatos privados. [Pillow](https://github.com/python-pillow/Pillow/tree/13.0.0) · [MSS](https://github.com/BoboTiG/python-mss) · [NumPy](https://github.com/numpy/numpy/tree/v2.3.5) · [OpenCV y ruedas](https://github.com/opencv/opencv-python)
- **Microsoft Visual C++ CRT**. Se usan los archivos app-local incluidos en los wheels oficiales Win64 de Qt for Python. La compilación no ejecuta instaladores de CRT ni registra bibliotecas globales. Windows 11 aporta el UCRT del sistema. [Redistribución de archivos de Visual C++](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)
- **PyInstaller 6.22.3** se usa al compilar. Aplica la excepción de distribución del bootloader. **Inno Setup** se requiere para construir el instalador. [Licencia de PyInstaller](https://pyinstaller.org/en/stable/license.html) · [Licencia de Inno Setup](https://jrsoftware.org/files/is/license.txt)
- El instalador 1.1.1 usa **NSIS 3.13** de [MSYS2 UCRT64](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-nsis). Las licencias del motor de instalación acompañan al paquete. [Licencias de NSIS](https://nsis.sourceforge.io/License)

## OCR privado

El paquete contiene **Tesseract 5.5.4-1 UCRT64** de MSYS2 y las DLL que importa de forma transitiva. El modelo es **`eng` de tessdata_fast 4.1.0**. Se incluyen la configuración TSV y los textos de licencia en `ocr/licenses`. El manifiesto `ocr/manifest.json` identifica cada paquete binario, versión, hash SHA-256, origen y paquete fuente correspondiente de MSYS2. También registra los hashes de los archivos extraídos. [Paquete oficial de MSYS2](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-tesseract-ocr) · [Tesseract 5.5.4](https://github.com/tesseract-ocr/tesseract/tree/5.5.4) · [Datos tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0)

Las bibliotecas copyleft de OCR se mantienen como DLL separadas junto al ejecutable. Para distribución pública, conserva estos avisos y facilita acceso al código fuente correspondiente listado en el manifiesto del paquete, con los archivos de compilación de MSYS2. La sustitución de un componente para desarrollo o redistribución requiere actualizar sus hashes, volver a generar el redistribuible y ejecutar las pruebas. La aplicación verifica la integridad del original al arrancar.

No se ha aplicado firma Authenticode a la compilación candidata. La suma de comprobación identifica el artefacto entregado y se publica junto a él.

## Identidad visual

La tipografía Cinzel se distribuye con su licencia SIL Open Font License en gui/exile_forge/art/OFL.txt. Las ilustraciones de la interfaz representan los tipos configurados y pertenecen al diseño de Exile Forge.
