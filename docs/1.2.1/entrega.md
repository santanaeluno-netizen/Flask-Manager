# Flask Manager 1.2.1

Los grupos A–E de utilidad alternan en el motor principal y en el simulador. Ambos usan la misma clase y la misma regla para decidir la siguiente ranura. Tras un envío aceptado, el grupo espera el intervalo de la ranura utilizada. Si el envío se rechaza al perder el foco, la misma ranura conserva su turno. Independiente, vida y maná mantienen sus temporizadores individuales.

La ventana principal y F9 comparten los ajustes y muestran la duración por turno. El formato de preferencias es el de 1.2.0. El motor arranca desactivado. Los grupos que ya guardaste en la configuración principal entran en vigor al activarlo. El simulador conserva sus preferencias separadas.

## Resultados en Windows

| Comprobación | Resultado |
| --- | --- |
| Referencia 1.2.0 | Las 126 pruebas originales pasaron en el commit 9ee8b4c antes de editar. |
| Versión 1.2.1 | Pasaron 130 pruebas. Se actualizó el caso que exigía alternancia exclusiva del simulador y se añadieron cuatro pruebas de integración y regresión. [Registro completo](pytest-windows.txt) |
| Recursos y utilidades | Se comprobaron los umbrales e intervalos de vida y maná con un grupo de utilidad y una utilidad independiente activos en la misma sesión. |
| Configuración | Los cambios desde la ventana principal y F9 llegaron al motor y al archivo temporal de preferencias. Se verificaron los grupos guardados y la conservación de las calibraciones. |
| Protecciones | Se comprobaron el rechazo durante un cambio de foco, el turno pendiente tras recuperarlo, la suspensión al configurar, la desactivación al pasar a monitorización y los cambios de miembros en sesión. |
| Recepción Win32 | Runtime y su emisor habitual se conectaron a la ventana independiente KeyboardProbe mediante un detector limitado a su identificador de ventana y proceso. El grupo A recibió 3, 4, 3 y 4. Con intervalos de 400 y 650 ms, los dos primeros intervalos observados fueron 399,9 y 655,5 ms. El cuarto evento llegó después de perder y recuperar el foco. La ventana dejó de recibir eventos al desactivar. [Registro de recepción](recepcion-windows.json) |

El ensayo utilizó preferencias temporales, un destino propio y activación por comandos de prueba. El comportamiento dentro del cliente real queda para comprobación manual. La instalación en otro Windows limpio también queda pendiente.

## Archivos y comprobación manual

El instalador autónomo es `release/1.2.1/FlaskManager-1.2.1-Setup.exe`. La portátil es `release/1.2.1/FlaskManager-1.2.1-Portable.zip`. La misma carpeta contiene el código fuente, las sumas SHA-256 y los informes. La compilación para Windows 11 x64 incluye Python, Qt y Tesseract privados. El instalador carece de firma digital.

1. Para probar la versión por separado, extrae la portátil completa en una carpeta nueva. Para usar una copia de tus ajustes instalados, copia los archivos JSON de `%LOCALAPPDATA%\FlaskManager` a la carpeta `data` junto al ejecutable antes de abrirlo.
2. Con el motor inactivo, revisa en **Configuración** las ranuras 3 y 4. Para ensayar, asígnales **Utilidad → Grupo A** con intervalos de 10 y 6 segundos. Deja la 5 como **Independiente**. Guarda y comprueba los mismos valores en F9 cuando tengas una ventana objetivo, o en el simulador con su objetivo de prueba.
3. Abre **Simulador**, pulsa **Copiar ranuras de la principal** y activa la simulación. El registro muestra la 3 al inicio, la 4 hacia los 10 segundos y la 3 hacia los 16. Desactiva al terminar. La guía de usuario describe la activación manual del motor principal y las condiciones de uso del juego.

La etiqueta local `v1.2.1` identifica la entrega. La versión de partida permanece etiquetada como `v1.2.0`.
