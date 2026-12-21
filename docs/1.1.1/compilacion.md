# Compilación de Windows 11 x64

Se compiló desde las fuentes locales sobre Windows 11 AMD64 10.0.26200 con CPython 3.12.16, PyInstaller 6.22.3 en modo onedir y subsistema gráfico Windows. El archivo spec incorpora runtimes, DLL, perfiles, icono, avisos, Tesseract 5.5.4 y sus datos. El OCR se inicia con CREATE_NO_WINDOW. El ejecutable empaquetado se abrió y leyó la imagen de comprobación antes de construir el instalador.

El compilador del instalador fue NSIS 3.13 de MSYS2 UCRT64. Se verificó el SHA-256 de su paquete contra el publicado por MSYS2. El ZIP estándar de NSIS carecía del componente amd64 necesario. El instalador final y la aplicación se comprobaron como PE AMD64. La distribución procede de la compilación nativa de esta computadora. El instalador carece de firma Authenticode.

La prueba de actualización usó el mismo identificador NSIS y una versión 1.1.0 compilada localmente desde la etiqueta de recuperación. El ejecutable instalado pasó el diagnóstico con PATH limitado a Windows. La carpeta portátil contiene el marcador portable.flag. Para comenzar, extrae el ZIP completo en una carpeta escribible y abre FlaskManager.exe. La configuración se guarda en data junto al ejecutable.

La carpeta de entrega es `release/1.1.1`. Incluye instalador, ZIP portátil, directorio de ejecución, ZIP de fuentes, manifiesto, sumas SHA-256, diagnóstico e informes. Consulta `docs/desarrollo.md` para reproducir la compilación y `docs/1.1.1/pruebas-manuales.md` para las comprobaciones de instalación. Windows Sandbox no estaba disponible para una prueba limpia sin conexión.

[Paquete oficial y suma del compilador](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-nsis)

