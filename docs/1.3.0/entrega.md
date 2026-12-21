# Perfiles de juego en Flask Manager 1.3.0

Al iniciar la aplicación, selecciona **Path of Exile 1** o **Path of Exile 2**. El motor arranca desactivado. Cada juego tiene su propio archivo de preferencias y otro para su simulador. El perfil de PoE 1 reutiliza los archivos de 1.2.1.

| Perfil | Ranuras | Preferencias instaladas en %LOCALAPPDATA%\FlaskManager |
| --- | --- | --- |
| Path of Exile 1 | Cinco, con soporte de utilidad y grupos | settings.json y simulator.json |
| Path of Exile 2 | Dos, inicialmente vida en 1 y maná en 2 | settings-poe2.json y simulator-poe2.json |

Los charms de PoE 2 se activan según condiciones propias del juego. El menú de frascos ofrece vida y maná y permite elegir el tipo en cada ranura, incluso cuando el equipo permite llevar dos del mismo recurso. [Presentación de Grinding Gear Games](https://www.youtube.com/watch?v=ZpIbaTXJD4g&t=896s) · [Notas oficiales sobre el cinturón Waistgate](https://www.pathofexile.com/forum/view-thread/3883495)

En la instalación de Steam de esta PC se verificaron los nombres PathOfExileSteam.exe y PathOfExile_x64Steam.exe dentro de la carpeta Path of Exile 2. La configuración de teclado local asignaba las teclas 1 y 2 a los dos frascos. Ambos juegos pueden compartir nombres de ejecutable. El detector comprueba la carpeta o el título de la ventana y descarta identidades ambiguas.

Pasaron 142 pruebas en Windows. Cubren el aislamiento de perfiles y calibraciones, los ejecutables con nombre compartido, el rechazo de utilidades en PoE 2, los umbrales de ambos recursos, la monitorización, F9 y el simulador. En una comprobación adicional se eligió cada juego en el diálogo de inicio y se verificaron el perfil recordado, el archivo de preferencias y el arranque inactivo con dos o cinco tarjetas. [Registro de pruebas en Windows](pytest-windows.txt)

Para la comprobación manual, selecciona PoE 2, calibra las regiones de su HUD y compara la lectura mediante **Monitorización** antes de activar el motor. La validación del HUD y de la recepción dentro de una partida queda pendiente. El instalador y la portátil están en `release/1.3.0`.
