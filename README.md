# Flask Manager · by Exile Forge

**Desarrollador Santana** · Windows 11 x64 · Path of Exile 1 y 2 · Interfaz en español

[Descargar la última versión para Windows](https://github.com/santanaeluno-netizen/Flask-Manager/releases/latest) · [Guía de usuario](docs/usuario.md) · [Actualizaciones](docs/actualizaciones.md) · [Cambios](CHANGELOG.md)

Flask Manager muestra la vida, el maná y los frascos configurados para el perfil seleccionado. PoE 1 admite cinco ranuras y grupos de utilidad. PoE 2 ofrece dos ranuras de vida o maná. Cada perfil tiene sus propias preferencias y calibraciones.

![Simulador del perfil de Path of Exile 2. El botón Actualizar está debajo de los frascos.](docs/imagenes/poe2.png)

## Primera instalación

1. En [Releases](https://github.com/santanaeluno-netizen/Flask-Manager/releases/latest), descarga el archivo que termina en **-Portable.zip**. Los enlaces «Source code» contienen el proyecto para desarrolladores.
2. Extrae la carpeta completa en una ubicación donde tu usuario pueda escribir. Conserva juntos el ejecutable, la carpeta _internal y portable.flag.
3. Si vienes de la portátil 1.3.0, sal completamente de la versión anterior y copia su carpeta **data** dentro de la carpeta nueva antes de abrirla. Conserva la original como respaldo.
4. Abre **FlaskManager.exe** y elige el juego. La aplicación arranca con el motor desactivado. Puedes probar el panel en el **Simulador** sin abrir el juego.

## Actualizar

Desde la 1.3.1, la aplicación principal consulta GitHub al abrirse. También puedes pulsar **Actualizar** debajo de los frascos. Si existe una versión estable posterior, verás el tamaño y la versión antes de confirmar. El programa comprueba la descarga, conserva tus perfiles y se reinicia. La compilación se distribuye sin firma digital.

La consulta envía a GitHub la solicitud de versión de Flask Manager y los datos habituales de una petición web. Las capturas, los ajustes y las teclas permanecen en tu equipo.

## Uso y límites

Aplicación comunitaria independiente. Grinding Gear Games no la ha autorizado ni avalado. El simulador permite comprobar perfiles y reglas localmente. El motor original incluye pulsaciones por temporizador o por lecturas de pantalla. Las [directrices de Grinding Gear Games](https://www.pathofexile.com/developer/docs) exigen activación manual de las macros y restringen las lecturas de pantalla. El uso de funciones automáticas durante una partida puede dar lugar a sanciones. Usa el simulador para las pruebas. Consulta las [condiciones de uso](https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy).

## Código y pruebas

- [Interfaz de PoE 1](docs/imagenes/poe1.png) y [calibración](docs/calibracion-y-windows.md)
- [Desarrollo en Python 3.12 x64](docs/desarrollo.md) y [validación en Windows](docs/aceptacion-windows.md)
- [Pruebas y publicación en GitHub Actions](.github/workflows/release.yml)
- [Avisos de terceros](docs/licencias.md) y [licencia de la fuente Cinzel](gui/exile_forge/art/OFL.txt)

Desde una terminal en Windows con Python 3.12 de 64 bits, ejecuta los siguientes comandos para preparar y probar una copia local.

```bat
call tools\dev_env.cmd
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe app.py --simulador
```
