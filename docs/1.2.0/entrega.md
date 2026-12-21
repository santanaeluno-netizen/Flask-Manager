# Entrega local de Flask Manager 1.2.0

El archivo para compartir es **FlaskManager-1.2.0-Setup.exe**, dentro de `release/1.2.0`. Es un instalador por usuario para Windows 11 x64 con Python, Qt y Tesseract incluidos. La compilación nativa utilizó PyInstaller 6.22.3 y NSIS 3.13. El instalador carece de firma digital.

La misma carpeta contiene **FlaskManager-1.2.0-Portable.zip**, **FlaskManager-Source.zip**, **SHA256SUMS.txt**, el ejecutable extraído con sus dependencias, el manifiesto y los informes. Para usar la portátil, extrae el archivo completo y abre FlaskManager.exe.

## Cómo comprobar los grupos

1. Abre **Simulador → Configuración**. En las ranuras 3 y 4 elige **Utilidad → Grupo A** y configura 10 y 6 segundos. Deja la ranura 5 en **Independiente**.
2. Guarda y pulsa **Activar**. El registro muestra la ranura 3 al inicio, la 4 aproximadamente a los 10 s y la 3 aproximadamente a los 16 s. La 5 lleva su propio intervalo.
3. Abre F9, cambia el grupo de la ranura 4 y guarda. Reabre el simulador para verificar ambas asignaciones. Los grupos coordinan eventos únicamente dentro del simulador.

## Cambios y evidencia

- **Configuración y migración.** `config/settings.py` admite la asignación opcional y `config/version.py` fija 1.2.0. Los archivos anteriores se leen sin reescribirlos.
- **Temporizadores.** `simulator/model.py` implementa los turnos y el registro por grupo. `core/flask_controller.py` conserva los vencimientos independientes cuando solo se modifica la asignación.
- **Interfaz.** `gui/flask_settings.py` incorpora el selector compartido por Configuración y F9. `gui/main_window.py` muestra la modalidad y permite copiar explícitamente las ranuras a la sesión simulada.
- **Distribución y guías.** Se actualizaron `tools/release.py`, README y las guías de usuario y desarrollo. Los casos nuevos están en `tests/test_utility_groups.py` y la evidencia de versión en `docs/1.2.0`.
- **Pruebas.** Pasaron 126 casos en Windows, incluidos los 109 de la versión anterior. El informe detalla las pruebas del ejecutable instalado, el ciclo aislado del instalador, la corrección de foco del panel y las comprobaciones pendientes. [Informe de pruebas](pruebas.md) · [Registro completo](pytest-windows.txt) · [Comparación con 1.1.1](cambios.md)

La base de recuperación está en el commit `b2bd95d`, con las etiquetas `v1.1.1` y `recuperacion-1.1.1`. La etiqueta local `v1.2.0` identifica el commit final. La carpeta de distribución de 1.1.1 se conserva por separado.
