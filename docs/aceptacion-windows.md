# Aceptación en Windows 11

## Matriz gráfica

**Esperada** indica que el diseño encaja con el modo de composición. **Pendiente** indica que hace falta probar en Windows 11. La verificación en Linux y con dobles de Win32 no establece compatibilidad con un modo gráfico de Path of Exile.

| Modo | Overlay compacto | Panel interactivo | Prueba real |
| --- | --- | --- | --- |
| Ventana | Esperado | Esperado | Pendiente |
| Ventana sin bordes | Esperado | Esperado | Pendiente |
| Pantalla completa con Fullscreen Optimizations | Variable según presentación, GPU y controlador | Puede cambiar de presentación al tomar el foco | Pendiente |
| Pantalla completa exclusiva auténtica | Fuera de la composición de escritorio si el cliente tiene salida exclusiva | Puede provocar un cambio de foco y de modo | No compatible de forma garantizada. Pendiente comprobar el comportamiento |
| DirectX 11 y 12 en ventana o sin bordes | Esperado si DWM mantiene la composición | Esperado en el mismo escenario | Pendiente, registrar por separado |
| Vulkan en ventana o sin bordes | Depende de la presentación y el controlador | Depende del contexto de composición | Pendiente |

La solución usa Qt con Win32 y DWM. DirectComposition habría permitido componer visuales propios pero seguiría necesitando una superficie de escritorio asociada y no resuelve la salida exclusiva. Xbox Game Bar requiere su propio entorno de widgets y ciclo de publicación. La implementación actual mantiene la bandeja, la captura y los overlays en el mismo paquete. No cambia las opciones gráficas del juego. [SetWindowPos](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowpos) · [DirectComposition](https://learn.microsoft.com/en-us/windows/win32/directcomp/directcomposition-portal) · [Fullscreen Optimizations](https://devblogs.microsoft.com/directx/demystifying-full-screen-optimizations/)

## Instalación limpia sin conexión

Usa una VM, Windows Sandbox o equipo limpio sin Python, Tesseract, OpenCV, Qt ni herramientas de desarrollo. Guarda los resultados y la versión de Windows. Antes de desconectar la red, copia los artefactos candidatos y comprueba `SHA256SUMS.txt`.

- [ ] Instala **FlaskManager-Setup.exe** sin conexión con una cuenta estándar. Verifica el idioma, el destino, accesos y apertura al finalizar.
- [ ] Confirma que no hay instalaciones globales de Python y Tesseract disponibles. Abre **Diagnóstico** y comprueba que OCR informa **25 %** con la imagen incluida. Verifica que no se solicitan descargas.
- [ ] Ejecuta el simulador desde Inicio. Verifica F8, F9, umbrales, temporizadores, pérdida de foco y cancelación.
- [ ] Extrae la portátil en una ruta con espacios y caracteres acentuados. Abre el ejecutable, repite el diagnóstico, guarda ajustes, reinicia y confirma que la carpeta `data` conserva las preferencias.
- [ ] Prueba actualizar una versión instalada anterior con ajustes y regiones guardados. Comprueba que el instalador solicita salir si detecta una instancia o el simulador, y que conserva la configuración tras cerrarlos.
- [ ] Desinstala una vez conservando preferencias y otra aceptando borrarlas. Comprueba procesos, carpetas, accesos directos y la entrada de inicio automático si la habilitaste.

## Aceptación de escritorio

- [ ] Abre Flask Manager antes de PoE 1. Verifica estado de espera, detección y motor desactivado.
- [ ] Minimiza, cierra a bandeja, restaura con doble clic y prueba **Salir completamente**. Verifica que F8 y F9 se liberan y no quedan procesos de OCR.
- [ ] En la **Ventana de prueba** del simulador, activa y desactiva el motor. Confirma los tres colores, cambio de posición, tamaño, opacidad, modo punto y clics pasantes.
- [ ] Coloca la ventana de prueba o el juego visible en un monitor. Usa un navegador en el otro. Comprueba que el indicador sigue visible y que las acciones quedan suspendidas. Cubre el indicador con otra ventana en el mismo monitor y verifica que no aparece por encima. Minimiza, restaura y repite con DPI distintos.
- [ ] Abre el panel con F9. Modifica una ranura y guarda. Verifica que coincide con la ventana principal. Cierra con F9 y comprueba que el estado de activación elegido se mantiene. Si Windows no restaura el foco, vuelve manualmente a la ventana.
- [ ] Calibra desde ambas interfaces. Verifica que los overlays se ocultan en la captura de referencia y que la calibración y la lectura siguen tras guardar.
- [ ] Registra compositor, resolución, escala, GPU, controlador, modo de presentación y API gráfica por cada prueba. Mide CPU, GPU y memoria con Flask Manager cerrado, en espera y con OCR activo.

La automatización dentro del juego requiere la autorización prevista por sus condiciones. Realiza el ensayo de acciones en el simulador o con una ventana de prueba independiente. [Condiciones de uso de Grinding Gear Games](https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy)
