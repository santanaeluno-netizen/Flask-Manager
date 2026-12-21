# Entrega local de Flask Manager 1.1.1

**Para instalar**, abre `release/1.1.1/FlaskManager-1.1.1-Setup.exe`. **Para usar la portátil**, extrae `release/1.1.1/FlaskManager-1.1.1-Portable.zip` y abre FlaskManager.exe. En la entrega local también está disponible `release/1.1.1/FlaskManager/FlaskManager.exe` con sus dependencias. Usa el simulador desde la ventana principal o inicia Monitorización para observar el HUD.

El calibrador resuelve el problema de trabajar con una imagen antigua mediante renovación explícita o periódica. La comparación visual prueba por separado los dos métodos de cada recurso. La monitorización mantiene la lectura separada de los envíos. El panel F9 fija las acciones al pie y protege las ediciones pendientes. El simulador conserva otra configuración y ofrece un registro exportable y una ventana que comprueba recepción real dentro del proceso.

**Verificación.** Las 84 pruebas de la base y 25 nuevas pasaron en Windows nativo. Se ejecutaron pruebas adicionales de escritorio, monitores, capturas reales, recepción controlada, distribución privada y ciclo de instalación. El ensayo adicional de diez minutos produjo 671 muestras. El reconocimiento real contrastado con los recortes del HUD se limita a recursos llenos. FPS, GPU por proceso, distintos DPI físicos, condiciones cambiantes del HUD, sesiones de varias horas y una instalación sin conexión en un Windows independiente siguen pendientes. El procedimiento para completarlas está en el informe manual.

- [Comparación con 1.1.0](cambios.md)
- [Registro completo de pruebas](pytest-windows.txt)
- [Pruebas de escritorio e instrucciones finales](pruebas-manuales.md)
- [Rendimiento medido](rendimiento.md)
- [Compilación, dependencias y firma](compilacion.md)

**Archivos modificados.** El punto de entrada y la versión, perfil y preferencias se actualizaron en app.py y config. Los cambios de runtime, estados, identidad de ventanas y afinidad están en core. Los del calibrador, panel F9, formulario y ventana principal están en gui. El procesamiento numérico y la extracción de regiones se encuentran en vision. El simulador actualiza su registro en simulator/model.py. El empaquetado reutiliza el spec y el instalador NSIS existente y amplía tools/release.py. Se actualizaron README y las guías de uso, desarrollo, calibración y licencias.

**Archivos nuevos.** vision/comparison.py contiene la comparación y las referencias asistidas. gui/keyboard_probe.py implementa la recepción controlada. tests/test_update_111.py cubre los cambios. tools/check_monitor.py, tools/check_desktop.py y tools/measure_windows.py permiten repetir los ensayos. Los informes y la evidencia de esta versión están en docs/1.1.1. Las preferencias reales y las capturas locales de diagnóstico se excluyen de las fuentes distribuidas.

**Git.** La etiqueta `recuperacion-1.1.0` permite recuperar la base. La etiqueta `v1.1.1` identifica el commit final. Usa `git diff --name-status recuperacion-1.1.0 v1.1.1` para consultar el inventario exacto. Los artefactos binarios se conservan en la carpeta de entrega local.
