# Pruebas de escritorio e instalación de 1.1.1

Se utilizó Windows 11 x64, compilación 26200, con ASUS XG27ACS a 2560 × 1440 y Dell SE2717H/HX vertical a 1080 × 1920, ambos al 100 %. Se utilizaron configuración independiente, una copia local de las regiones reales y dos modalidades de comprobación: inspección visual del ejecutable y pruebas instrumentadas de Qt y Win32.

| Ensayo ejecutado | Resultado observado |
| --- | --- |
| Detección y OCR pasivo en el juego | 94 muestras válidas con foco, vida 546/546 y maná 288/288. Ambos valores se contrastaron visualmente con los dos recortes del HUD. |
| Esferas en el HUD real | 428 muestras en 180 s con foco, ambas al 100 % usando las referencias guardadas. |
| Pérdida de foco | En un tramo separado de 100 s sin foco no se publicó ninguna muestra. La ventana del ejecutable mostró el estado suspendido y la antigüedad de la última lectura. |
| Actualizar captura en el calibrador real | Se obtuvo una nueva imagen del juego de 2560 × 1440, conservando las regiones y el encuadre ampliado al repetir la captura dentro del diálogo. |
| Ventana de recepción propia | Dos pulsaciones de prueba de la tecla 1 recibidas, separadas por 17,8 ms en la repetición final. Tras cambiar el foco, el emisor rechazó la siguiente petición. |
| Dos pantallas | El indicador siguió a la ventana de prueba en ambos monitores cuando estaba descubierta. Se documentó una ocultación con otra ventana superpuesta en el monitor vertical. Para el ensayo positivo se mantuvo la ventana de prueba por encima de otras aplicaciones. |
| F9 y escritorio | Guardar, Cancelar y Aplicar quedaron dentro del panel visible. Windows informó afinidad 0 al incluir el panel en capturas y 17 al excluirlo. Minimizar envió la ventana a bandeja, la acción de restaurar la recuperó y el cierre detuvo los temporizadores. |
| Instalación y actualización | Se compiló una base 1.1.0 a partir de la etiqueta de recuperación y se instaló en una carpeta de ensayo con espacios y acentos. Se actualizó sobre esa instalación a 1.1.1. El SHA-256 de las preferencias reales permaneció idéntico. |
| Ejecutable instalado | El diagnóstico con PATH limitado a Windows confirmó Python privado, Tesseract con 25 %, captura, DWM y disponibilidad de F8/F9. La GUI detectó el juego en monitorización. El botón Simulador abrió una ventana inactiva y cerrarla devolvió el control a la principal. |
| Portátil y preferencias | Tras extraer el ZIP en una ruta con espacios y acento, se deshabilitó la ranura 3 del simulador, se guardó y se cerró. El ejecutable volvió a mostrar «Deshabilitada» al reiniciarlo. La carpeta data contenía solo simulator.json y las preferencias de la instalación conservaron su SHA-256. El diagnóstico portátil con PATH limitado a Windows reconoció 300/1200 como 25 %. |
| Reinstalación | Se recorrieron en pantalla las páginas de bienvenida, componentes, destino y finalización del asistente en español sobre la misma carpeta. |
| Desinstalación | Se retiraron la aplicación de prueba, los accesos de Inicio y la entrada de desinstalación. Se conservaron las preferencias y no quedaron procesos de OCR de la instalación. |

Las pruebas de interfaz y del receptor enviaron entradas únicamente a las ventanas propias de ensayo. En el juego se usó el runtime exclusivo de monitorización, que carece de emisor y no registra teclas globales. Las pruebas automatizadas independientes cubren la interacción con F8/F9 y la programación de las cinco ranuras.

## Procedimiento final con el jugador

1. Abre **Monitorización** y vuelve al juego. Compara los números de vida y maná con el HUD antes y después de consumir o recuperar recursos. Anota el valor del HUD, el de la aplicación, el método y la antigüedad.
2. Abre **Calibrar**, pulsa **Actualizar captura** y **Comparar ambos recursos**. Repite con un valor intermedio y otro bajo. Diferencia un rechazo explícito de un porcentaje incorrecto.
3. Repite con un tooltip, menú, cambio de zona y un fondo luminoso y otro oscuro. Minimiza, restaura y mueve el juego entre pantallas cuando sea conveniente. Confirma que un valor antiguo queda identificado.
4. Para ensayar pulsaciones, usa **Simulador → Ventana de prueba**. Para el instalador sin conexión usa una VM limpia o un segundo Windows sin Python ni Tesseract. Copia el instalador antes de desconectar y comprueba el diagnóstico privado de 25 %.

Quedan pendientes la validación de valores intermedios contra el HUD real, los efectos de tooltips, menús y cambios de zona, el desplazamiento del cliente real entre monitores, escalas físicas diferentes, pantalla completa exclusiva, una sesión de varias horas y una instalación limpia sin conexión. Los niveles intermedios probados en esta entrega son sintéticos. La recepción de teclado en el cliente real queda fuera de estas pruebas.

