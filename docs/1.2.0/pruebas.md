# Pruebas de Flask Manager 1.2.0

## Pruebas automatizadas

Windows 11 AMD64, compilación 26200, Python 3.12.16 y PySide6 6.12.0. Pasaron las 109 pruebas de 1.1.1 y 17 casos nuevos. La suite completa pasó de nuevo dentro del empaquetado. [Registro de los 126 casos](pytest-windows.txt)

Los nuevos casos cubren los cinco grupos, lectura de preferencias antiguas sin escribirlas, guardado posterior, exclusión de vida y maná, valores inválidos y cambios de tipo. Un reloj controlado comprueba los turnos, intervalos distintos, grupos simultáneos, utilidades independientes, un único integrante, grupos vacíos, suspensión, reanudación y desactivación. La prueba del controlador real utiliza una salida de prueba y comprueba que editar únicamente el grupo conserva el temporizador individual.

Las pruebas de interfaz guardan desde Configuración, cambian un grupo desde F9 y comprueban el resultado en la tarjeta y después de reiniciar. También verifican la copia explícita de ranuras y que el simulador usa su propio registro de eventos. Durante el desarrollo se detectó una pérdida de foco al reconstruir el formulario F9. Se corrigió haciendo visible cada selector después de incorporarlo al formulario. Volvió a pasar la prueba previa que cierra el panel con F9 después de guardar.

## Pruebas del ejecutable y del instalador

La instalación personal de 1.1.1 estaba abierta. Se ejecutó el instalador definitivo 1.2.0 y se comprobó que, con el bloqueo de instancia presente, sale con código 2 antes de crear el destino. Para ejercitar el ciclo completo se compilaron instaladores NSIS de ensayo con identificadores separados para registro, accesos, preferencias y bloqueo de instancia. Se usaron los paquetes portátiles definitivos de ambas versiones. El directorio de ensayo incluía espacios y un acento.

| Comprobación | Resultado |
| --- | --- |
| Instalación y actualización aisladas | 1.1.1 y 1.2.0 aparecieron sucesivamente en el registro propio del ensayo y en la versión del ejecutable instalado. |
| Archivos de la aplicación | Los 426 archivos comunes del ZIP portátil y de la instalación 1.2.0 coincidieron byte por byte. |
| Dependencias privadas | Con PATH limitado a Windows, el ejecutable instalado leyó 300/1200 como 25 % con su OCR. Detectó los dos monitores. El diagnóstico indicó que F8 y F9 estaban ocupadas o indisponibles durante esta sesión. |
| Primera apertura del simulador | Arrancó inactivo con un archivo de ensayo del formato 1.1.1. Las tres utilidades aparecieron independientes. |
| Edición en la ventana instalada | Se asignaron las ranuras 3 y 4 al grupo A con intervalos de 1,75 y 2,50 s mediante sus selectores. La ranura 5 se mantuvo independiente a 8 s. |
| Alternancia observada | Los tres primeros eventos de A correspondieron a 3, 4 y 3. Los intervalos transcurridos fueron 1,777 y 2,503 s. La ranura 5 generó su propio evento inicial. |
| Persistencia | Después de cerrar el proceso y reiniciarlo, las tarjetas mostraron de nuevo A, A e Independiente y el motor arrancó inactivo. |
| Reinstalación y desinstalación aisladas | Se reinstaló 1.2.0 y se retiraron el registro, los accesos y los ejecutables del ensayo. Se conservaron el archivo de ejemplo y las preferencias agrupadas del simulador. Las huellas de las preferencias reales coincidieron antes y después, y la instalación personal siguió en 1.1.1. |

La validación de grupos se realizó íntegramente en el simulador. El teclado del juego y los efectos de flasks reales quedaron fuera del ensayo. Siguen pendientes el ciclo completo con el instalador de distribución en una segunda cuenta o PC y la instalación sin conexión en un Windows limpio. Los ensayos históricos de calibración, overlays físicos y HUD real figuran en la entrega 1.1.1. Esta actualización volvió a ejecutar su cobertura automatizada.
