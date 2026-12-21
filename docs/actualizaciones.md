# Actualizaciones desde GitHub

El canal estable es [santanaeluno-netizen/Flask-Manager](https://github.com/santanaeluno-netizen/Flask-Manager/releases/latest). La aplicación principal de Windows consulta una vez al iniciar. El botón **Actualizar** permite repetir la consulta. El simulador solo consulta al pulsar el botón. No se necesita una cuenta ni una clave para consultar el repositorio público.

## Instalación

1. Completa los cambios pendientes de configuración, cierra las ventanas secundarias y deja el motor desactivado.
2. Pulsa **Actualizar**. Si hay otra versión, examina la versión y el tamaño. La descarga empieza después de tu confirmación. Puedes cancelarla antes de la instalación.
3. Deja que el reinicio termine. Al abrir la ventana nueva se verifica la versión. Las preferencias y las calibraciones siguen en la carpeta de datos correspondiente. El motor empieza inactivo.

Si ejecutas el código fuente o una configuración con una ruta personalizada, se ofrece abrir la publicación para conservar tu proyecto. La edición empaquetada de Windows actualiza en el mismo directorio con permisos de usuario. Reserva 1 GB libre para los archivos temporales.

## Recuperación

Un problema de red, falta de espacio o una verificación fallida interrumpe la operación antes de sustituir los archivos. La comprobación usa HTTPS y el SHA-256 anunciado por GitHub para el archivo exacto de la versión. Eso protege la integridad de la descarga. Los ejecutables se distribuyen sin firma Authenticode.

Se conservan la carpeta data, portable.flag, los archivos personales y los componentes de desinstalación. Si la nueva ventana no confirma su inicio, se intenta restaurar el programa anterior. Si un archivo está bloqueado y la recuperación tampoco es posible, conserva la subcarpeta previous del directorio temporal .fm-update- indicado en el mensaje. Cierra la aplicación, extrae una versión estable en una carpeta aparte y copia tu carpeta data. El perfil instalado convencionalmente usa %LOCALAPPDATA%\\FlaskManager.

## Publicar una actualización

Cambia VERSION en config/version.py con tres números separados por puntos. Actualiza CHANGELOG.md y envía el código a main. GitHub Actions ejecuta las pruebas en Windows x64, genera la portátil y ensaya la instalación y el reinicio en una carpeta temporal con el simulador. Cuando todas las comprobaciones pasan y el número es mayor al de la última versión estable, publica una etiqueta vX.Y.Z con FlaskManager-X.Y.Z-Portable.zip y SHA256SUMS.txt. Los cambios con el mismo número y las solicitudes de incorporación se prueban sin reemplazar publicaciones existentes.
