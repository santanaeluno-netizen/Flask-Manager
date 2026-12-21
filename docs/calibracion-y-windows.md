# Calibración y solución de problemas

1. Elige el perfil del juego. Para usar OCR activa la visualización numérica de vida y maná en el HUD, o selecciona las esferas para la lectura por color.
2. Pulsa **Calibrar** en la ventana principal o en el panel F9. Flask Manager oculta sus overlays para obtener una captura limpia. Si Windows no permite devolver el foco al juego, ponlo en primer plano durante la cuenta de captura.
3. Selecciona **Vida · texto** y arrastra un rectángulo sobre una sola línea con el valor actual y máximo. Evita texto adicional y el escudo de energía. Repite en **Maná · texto**. Si la línea solo muestra el valor actual, indica el valor máximo manual en **Configuración**.
4. Para disponer de respaldo por esfera, selecciona **Vida · esfera** y **Maná · esfera** y ajusta el recuadro al borde circular. Usa la vista ampliada para comprobar el recorte.
5. Arrastra desde el interior para mover el recuadro o desde sus esquinas marcadas para redimensionarlo. Usa Mayús + arrastre para dibujar otro en su lugar. Pulsa **Probar lectura** para comparar los porcentajes con el HUD de la captura.
6. Selecciona **Comparar ambos recursos** o un método individual en el calibrador. El editor muestra el nivel bruto cuando hay color suficiente. Usa lecturas de nivel conocido para ajustar los puntos de esfera vacía y llena. Si una esfera vacía carece de color, úsala como referencia de 0 y valida con una lectura baja que conserve color.
7. Pulsa **Guardar regiones**. Las coordenadas siguen el área cliente. Si cambia la posición o el tamaño del HUD, recalibra.

Maximiza la ventana, gira la rueda sobre el punto que quieras ampliar y arrastra con el botón derecho para desplazar la imagen. **100 %** muestra un píxel de la captura por píxel físico del monitor. **Ajustar** recupera la vista completa. Con el lienzo seleccionado, las flechas mueven la región un píxel y Mayús + flechas cambian su tamaño. **Deshacer región** recupera la edición anterior.

**Probar lectura** analiza la imagen que se ve. **Actualizar captura** obtiene una imagen nueva y conserva la vista y las regiones. **En directo** repite la captura aproximadamente cada dos segundos y prueba las lecturas. La antigüedad permite identificar una imagen estática. El juego debe poder volver al primer plano durante la captura.

Compara ambos métodos en la misma imagen antes de registrar referencias. **Registrar llena** y **Registrar vacía** usan el último nivel bruto válido de esa esfera. Para un punto intermedio independiente, **Referencia conocida** conserva el extremo vacío y calcula el lleno. También puedes escribir los extremos manualmente. Una esfera sin color identificable puede corresponder a una región cubierta. En ese caso se rechaza la lectura. Comprueba varios niveles con el HUD visible antes de guardar.

La opción de inclusión de overlays solicita a Windows su captura convencional. El resultado depende de la aplicación de grabación y del modo de presentación. Las capturas de una ventana concreta pueden omitir ventanas superpuestas. El motor suspende la lectura durante la edición y comprueba intersecciones antes y después de capturar. Un menú o tooltip dibujado dentro del juego puede seguir alterando una lectura.

| Síntoma | Qué comprobar |
| --- | --- |
| El juego sigue sin aparecer | Comprueba el perfil seleccionado. En Steam ambos juegos pueden usar PathOfExileSteam.exe. La carpeta de instalación o el título de la ventana debe identificar el juego. |
| F8 o F9 no responden | Revisa **Diagnóstico**. Si una tecla está ocupada, cambia su asignación desde la ventana principal. |
| No aparece el indicador | Comprueba si el juego está minimizado, cubierto o en pantalla completa exclusiva. Revisa la opción **Mostrar overlay compacto** y vuelve a probar en ventana o sin bordes si puedes. |
| Captura negra o elementos encima de la esfera | Verifica que el HUD esté visible y que ninguna otra superposición lo cubra. Si el modo de presentación ofrece una captura negra, prueba ventana sin bordes. |
| OCR ambiguo | Reduce el recorte a una sola línea. Si solo hay valor actual, configura el máximo manual. |
| OCR integrado no disponible | Abre **Diagnóstico**. Si faltan o se han alterado archivos, repara o reinstala el paquete. |
| Esfera sin señal fiable | Ajusta el borde del recuadro. Estados visuales especiales y superposiciones pueden impedir la estimación. |
| El contador avanza pero la flask no se activa | Revisa la asignación de teclas. El cliente puede ignorar mensajes de teclado de ventana y Windows puede restringirlos entre procesos con privilegios diferentes. |

Si el juego está cerrado no hay captura en tiempo real. En el simulador puedes calibrar con una imagen sintética y comparar su OCR sin interactuar con el cliente.
