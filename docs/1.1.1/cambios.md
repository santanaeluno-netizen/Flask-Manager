# Cambios de Flask Manager 1.1.1

| Función | 1.1.0 | 1.1.1 |
| --- | --- | --- |
| Calibrador | Imagen inicial ajustada al lienzo | Zoom al cursor, encuadre, 100 %, edición en píxeles, deshacer, renovación y lectura periódica |
| Reconocimiento | Prueba del método seleccionado | Cuatro pruebas independientes, texto reconocido, confianza insuficiente, comparación y tiempo por método |
| Esferas | Extremos manuales | Registro de extremos, referencia intermedia conocida y restablecimiento |
| Observación del HUD | Acoplada a la sesión del motor | Monitorización independiente con último valor, antigüedad y suspensión por foco |
| Panel F9 | Guardado dentro del contenido desplazable | Guardar, aplicar y cancelar fijos, aviso de cambios |
| Capturas | Exclusión del indicador y del panel | Preferencia de captura para documentación |
| Simulador | Acceso por Inicio o línea de comandos | Acceso desde la aplicación, historial legible exportable y recepción de teclado en ventana propia |
| Distribución | Candidato compilado con Windows bajo Wine | Compilación Windows 11 x64 con herramientas nativas y OCR privado |

Se conserva el formato de calibración relativo de 1.0 y 1.1.0. La nueva preferencia de captura tiene valor predeterminado desactivado. Las migraciones se aplican al leer y se escriben cuando el usuario guarda.
