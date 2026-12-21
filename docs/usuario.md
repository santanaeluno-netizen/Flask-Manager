# Guía de usuario de Flask Manager

## Elegir el juego

Al abrir la aplicación o el simulador desde Inicio, selecciona **Path of Exile 1** o **Path of Exile 2**. Para cambiar de perfil, usa **Salir completamente** en la bandeja y abre de nuevo la aplicación. El arranque automático en bandeja recuerda el último juego seleccionado.

PoE 1 conserva sus cinco ranuras y sus archivos de preferencias anteriores. PoE 2 empieza con dos frascos, vida en la tecla 1 y maná en la 2. Puedes ajustar el tipo, la tecla y el umbral de cada uno según tu equipo. Los charms se activan en el juego según sus condiciones. El perfil PoE 2 guarda sus ajustes en settings-poe2.json y su simulador en simulator-poe2.json, en la misma carpeta que los de PoE 1.

La primera vez que uses PoE 2, abre el juego, elige **Calibrar** y selecciona en su HUD las regiones de vida y maná. Usa **Monitorización** para contrastar los porcentajes antes de activar el motor. La detección compara el ejecutable y la carpeta o el título de la ventana.

## Instalar y actualizar

En la última publicación de GitHub descarga el ZIP que termina en -Portable.zip y extrae la carpeta completa. Conserva la carpeta data de la portátil anterior si quieres mantener las calibraciones. Abre FlaskManager.exe. La aplicación arranca desactivada.

El botón **Actualizar** consulta la última versión estable. Se solicita confirmación antes de descargar e instalar. Puedes cancelar la descarga. Consulta la [guía de actualizaciones](actualizaciones.md).

## Usar el escritorio y el panel

1. Abre Flask Manager antes o después del juego. Si el juego está cerrado, verás **Esperando Path of Exile**. La detección del juego no inicia el motor.
2. Usa **F8** para activar o desactivar. El indicador muestra verde si está operativo, rojo si está desactivado y amarillo si está suspendido o detecta un problema.
3. Usa **F9** sobre un juego visible para abrir el panel y otra vez para cerrarlo. La apertura suspende las acciones. Puedes cambiar el estado de activación desde el panel y decidir cuándo guardar tus cambios. Si hay una lectura previa de la sesión, el panel muestra su antigüedad. La ventana principal espera una lectura nueva.
4. En **Escritorio y overlays** puedes cambiar ambas teclas, el comportamiento de la ventana, la posición, la opacidad, la escala y el modo punto/texto. Desde la bandeja o el panel, **Editar posición del overlay** permite arrastrarlo. Al soltarlo vuelve a ignorar los clics.
5. Minimizar o cerrar la ventana puede enviarla a la bandeja. Haz doble clic en el icono para restaurarla. En el menú del icono, **Salir completamente** libera las teclas y detiene el motor.

Con dos monitores, puedes consultar una guía o usar Discord en el segundo sin que por ello se oculte el indicador del juego. Las pulsaciones quedan suspendidas hasta que el juego recupere el foco. El indicador se oculta si su ubicación queda cubierta por otra ventana, si se minimiza el juego o si se cierra el cliente. Cuando el juego vuelve a abrirse hay que activarlo de nuevo. En pantalla completa exclusiva la composición externa puede quedar fuera de la imagen presentada.

## Monitorización

Pulsa **Monitorización** y vuelve al HUD. El indicador azul identifica la lectura visual. La ventana muestra el resultado, el método, el tiempo empleado y la última lectura válida de cada recurso con su antigüedad. Si el juego pierde el foco, se minimiza o abres F9, la captura se suspende. Al detener la monitorización el motor queda inactivo. F8 se ignora durante este modo. Para una sesión dedicada puedes iniciar con `--monitorizacion`, que prescinde del emisor de teclado.

En F9, **Aplicar** guarda y mantiene abierto el formulario. **Guardar** guarda y cierra. **Cancelar** permite descartar la edición. Las acciones están debajo del área desplazable. La opción **Incluir overlays en capturas y grabaciones** está en **Escritorio y overlays**.

## Configurar las flasks

La tabla muestra los valores iniciales de PoE 1. En PoE 2 solo se usan las dos primeras filas.

| Ranura inicial | Tecla | Tipo | Regla |
| --- | --- | --- | --- |
| 1 | 1 | Vida | Menos del 55 %, mínimo 1 s entre intentos |
| 2 | 2 | Maná | Menos del 35 %, mínimo 1 s entre intentos |
| 3 | 3 | Utilidad | Cada 10 s |
| 4 | 4 | Utilidad | Cada 6 s |
| 5 | 5 | Utilidad | Cada 8 s |

Cada ranura admite tecla, tipo, activación e intervalo propios. El panel permite intervalos decimales. Al activar el motor con el juego en primer plano, empiezan las utilidades independientes y el primer integrante habilitado de cada grupo. Al volver tras una suspensión, los temporizadores que vencieron esperan un intervalo completo. Los demás conservan su vencimiento.

Para vida y maná, usa **Calibrar** desde cualquiera de las dos interfaces. Selecciona las regiones de texto y, si lo necesitas, las regiones de esfera. Prueba la lectura antes de guardar. Si el texto muestra solo un valor actual, indica el máximo manual en **Configuración**. Un error visual impide actuar sobre el recurso correspondiente. Las utilidades conservan sus temporizadores mientras el juego siga en primer plano. [Guía de calibración](calibracion-y-windows.md)

## Grupos de utilidad

Los grupos están disponibles en el perfil de PoE 1.

Abre **Configuración** en la ventana principal o usa el panel **F9**. Puedes ensayar los mismos ajustes en **Simulador → Configuración**. Las ranuras de tipo **Utilidad** tienen un selector de grupo. Elige **Independiente** o **Grupo A** a **Grupo E** y guarda. Las flasks de vida y maná siguen usando sus umbrales. Al cambiar una utilidad a vida o maná se retira su asignación.

Por ejemplo, pon las ranuras 3 y 4 en **Grupo A**, con 10 y 6 segundos, y deja la 5 en **Independiente** con 8 segundos. Al activar la simulación, la 3 y la 5 generan un evento. La 5 repite a los 8 segundos, la 4 toma el turno de A a los 10 y la 3 vuelve a los 16. Si las tres son independientes, cada una empieza de inmediato y repite según su propio intervalo. Cada evento del registro lleva su hora, ranura, modalidad y tecla.

El grupo comienza por la primera ranura habilitada en orden numérico. Cada turno reserva el intervalo del integrante que acaba de actuar. La cuenta atrás se muestra en la ranura que sigue. Los cambios durante la sesión respetan el intervalo ya iniciado, omiten las ranuras retiradas o deshabilitadas y aplican la nueva configuración al siguiente turno. Un grupo de un integrante repite por su propio intervalo. Un grupo vacío pierde su temporizador. Al recuperar el foco se omiten los turnos vencidos y se espera un intervalo completo. Desactivar cancela los turnos.

El motor principal y el simulador aplican la misma alternancia. Al actualizar desde 1.2.0, revisa en Configuración los grupos que ya tenías guardados en la ventana principal antes de activar el motor. El programa arranca inactivo. Las asignaciones guardadas solo en el simulador permanecen en su propio archivo. Los eventos son estimaciones temporales. La aplicación desconoce las cargas y los efectos activos. Si configuraste los grupos en la ventana principal, abre el simulador desde ella y pulsa **Copiar ranuras de la principal** para reemplazar las cinco ranuras del simulador. Puedes guardar grupos distintos en el simulador. Al actualizar desde 1.1.1 las ranuras se leen como independientes y el archivo de preferencias se escribe cuando guardas.

## Diagnóstico y simulador

El menú Inicio incluye accesos a **Simulador** y **Diagnóstico**. También puedes abrir **Diagnóstico** en la ventana principal. El informe comprueba OCR mediante una imagen privada, monitores, DPI, captura y disponibilidad de teclas. Un error del OCR integrado indica que conviene reparar o reinstalar el paquete.

Pulsa **Simulador** en la ventana principal. Con el motor inactivo, el botón abre una ventana independiente. Ciérrala para regresar. Usa `simulator.json` y conserva por separado las ranuras y regiones reales de `settings.json`. Las preferencias instaladas están en `%LOCALAPPDATA%\FlaskManager`. En la portátil guarda una copia de la carpeta `data` antes de actualizar y colócala junto al ejecutable nuevo. Puedes limpiar, copiar o exportar el historial desde el simulador. **Ventana de prueba** tiene un botón para enviar una tecla a esa misma ventana y un contador de recepciones.

El simulador registra las acciones que habrían ocurrido, usa preferencias separadas y ofrece una ventana de prueba. En Windows puedes mover esa ventana entre monitores para probar el seguimiento y comprobar qué sucede al cubrirla con otra aplicación. También puedes simular pérdida de foco, minimización, errores de captura y lecturas inválidas.

## Actualizar o desinstalar

Para actualizar, usa **Salir completamente** en la bandeja, cierra el simulador si está abierto e instala la nueva versión en la misma ubicación. Las preferencias instaladas se conservan en `%LOCALAPPDATA%\FlaskManager`. Para actualizar una versión portátil, copia la carpeta `data` a la extracción nueva.

Para quitar la versión instalada, usa **Aplicaciones instaladas** de Windows o el acceso de desinstalación del menú Inicio. El asistente ofrece conservar o borrar tus preferencias. La compilación candidata puede aparecer como de editor desconocido si no está firmada. Comprueba su procedencia y la suma publicada antes de instalar.

La automatización externa puede incumplir las condiciones de Path of Exile aun cuando funcione técnicamente. [Condiciones de uso de Grinding Gear Games](https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy)
