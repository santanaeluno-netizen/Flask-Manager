# Rendimiento nativo en Windows 11 x64

Se midió el panel Qt desde las fuentes con Python 3.12.16 y los binarios Windows de OCR y visión. La ventana de lectura se colocó en el monitor secundario. La CPU corresponde al tiempo del proceso principal como porcentaje de un núcleo. La RAM es el conjunto de trabajo de ese proceso. La ejecución de Tesseract como hijo sí cuenta en los tiempos transcurridos de procesamiento, pero su CPU y RAM quedan fuera de las columnas del proceso principal.

| Estado | Duración | Muestras presentadas | CPU del proceso | RAM mediana | Inicio de lectura a actualización del panel, mediana / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inactivo, incluido el arranque | 8 s | 0 | 2,93 % | 91,89 MiB | Sin captura |
| Monitorización por esfera | 35 s | 83 | 3,53 % | 103,32 MiB | 94 / 141 ms |
| Monitorización por OCR | 35 s | 84 | 5,80 % | 103,71 MiB | 351,5 / 406 ms |

Se midieron 30 capturas de una región del HUD con mediana de **5,70 ms** y p95 de **7,71 ms**. Veinte lecturas OCR de la imagen de diagnóstico dieron **136,56 ms** de mediana y **144,96 ms** de p95. En 300 estimaciones de una esfera sintética, la mediana fue **0,182 ms** y el p95 **0,233 ms**. Las mediciones de dos recursos en el panel incluyen captura, procesamiento y espera de actualización. El cambio de método puede incluir una muestra previa en el intervalo de transición. La latencia del panel se midió hasta la actualización del estado presentado por Qt, con la resolución del reloj de Windows disponible en esa tanda.

La adquisición pasiva por esfera durante tres minutos produjo 428 muestras, consumió 3,203 segundos de CPU del proceso y terminó su hilo al cerrar. El ensayo de cancelación del OCR confirma que se recoge el proceso hijo. No se obtuvo una serie fiable de GPU por proceso. No se midieron FPS, latencia física de pantalla ni una sesión de varias horas. La PC de desarrollo también ejecutaba tareas de compilación, por lo que estas cifras describen esta sesión.

En el ensayo de diez minutos en modo automático se registraron 671 muestras y 671 tuvieron ambos recursos válidos. El proceso principal consumió 11.36 segundos de CPU y su conjunto de trabajo máximo observado fue de 50.13 MiB. El hilo de lectura terminó al cerrar. Windows no asignó una instancia de contador GPU al proceso durante los doce sondeos. [Resultados y estados por foco](ensayo-prolongado.json)

Reproducción: ejecuta `tools/measure_windows.py COPIA_CONFIG SALIDA_JSON` con el Python privado, deja el juego visible y consulta los recuentos de cada modo. `tools/check_monitor.py COPIA_CONFIG SALIDA_JSON --segundos 180 --metodo orb` registra el tramo continuo. Conserva las mediciones sin foco como categoría separada.

