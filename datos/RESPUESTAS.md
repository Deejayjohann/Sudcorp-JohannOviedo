# Respuestas – Partes 3, 4 y 5

## Parte 3: infraestructura y arquitectura

**Contenedor:** `docker compose -f infraestructura/docker-compose.yml up -d`, o doble clic en `abrir_windows.bat` / `abrir_mac.command` (ver README). Levanta PostgreSQL 16 y Odoo 19 Community con el módulo instalado.

### 3.1 Despliegue para el grupo (EC, CO, PE)

- **Dónde:** en servidores en **Estados Unidos** (Miami o la costa este, por ejemplo Virginia). Los cables submarinos de Ecuador, Colombia y Perú llegan directo a EE. UU. (principalmente a Miami), así que la conexión es más rápida y estable desde los tres países que hacia Brasil, donde el tráfico muchas veces igual pasa por EE. UU. La decisión final depende del **presupuesto y del nivel de seguridad** que el grupo necesite:
  - **Lo más seguro y con más control:** servidores propios (dedicados o VPS) en un datacenter de EE. UU., administrados por nuestro departamento de tecnología, con red privada, VPN para la administración y respaldos fuera de ese servidor.
  - **Alternativa:** nube (AWS, Azure o Google Cloud, región us-east). Paga solo lo que usa y escala fácil, pero cuesta más a largo plazo.
  - Para unas 35 personas basta un servidor de 4 vCPU y 8–16 GB de RAM, con una sola instancia de Odoo multiempresa para las 7 empresas, no una por país.
- **HTTPS:** Nginx delante de Odoo, con certificado de Let's Encrypt que se renueva solo, HTTP redirigido a HTTPS, HSTS y `proxy_mode = True` en Odoo. Los puertos 8069 (Odoo) y 5432 (PostgreSQL) nunca se exponen a internet.
- **Usuarios:** una cuenta por persona (nada de usuarios compartidos), doble factor (2FA) obligatorio, permisos por grupo y reglas multiempresa para que cada país vea solo sus empresas. `list_db = False` y `dbfilter` para ocultar el gestor de bases de datos.
- **Red:** firewall con solo el puerto 443 abierto. La administración del servidor (SSH) solo por VPN y con llave, sin contraseña. Fail2ban contra intentos de acceso. El webhook `/sudcorp/aviso` es la única ruta pública sin login: además de la firma HMAC, se puede limitar a las IP de la pasarela y poner un límite de peticiones en Nginx.
- **Clave secreta de la pasarela:** nunca en el código ni en Git. Va como variable de entorno `SUDCORP_CLAVE_PASARELA` del contenedor, desde un archivo `.env` con permisos restringidos (600) fuera del repositorio o desde un gestor de secretos (Vault, o el de la nube si se usa nube). Se cambia si alguien que la conocía sale de la empresa.

### 3.2 Respaldos

- **Qué respaldar:** (1) la base de datos PostgreSQL, (2) el *filestore* de Odoo (adjuntos, PDF y XML de facturas electrónicas), (3) la configuración (`odoo.conf`, docker-compose, Nginx; sin secretos). El código de los módulos propios ya está en Git.
- **Cómo:** con un **módulo especializado de respaldos para Odoo** (por ejemplo, los de respaldo automático de la comunidad OCA o de la tienda de Odoo). Programan el respaldo de la base y del filestore y lo envían a la nube (Google Drive, S3, Dropbox) o a **un servidor propio por SFTP**, sin depender de un script hecho a mano. Si el equipo es más técnico, se puede hacer con un script propio (`pg_dump` + copia del filestore, con `cron`), que da más control.
- **Cada cuánto:** base de datos y filestore **todos los días** en la noche, y siempre un respaldo manual **antes de cada actualización** de módulos. Retención: 7 diarios, 4 semanales y 12 mensuales.
- **Dónde:** al menos una copia **fuera del servidor de producción**: en un servidor propio en otra ubicación o en la nube, cifrada. Lo más seguro es tener las dos (regla 3-2-1: 3 copias, en 2 medios distintos, 1 fuera del sitio), y que una no se pueda borrar desde producción, por si hay ransomware. Igual que en el despliegue, depende del presupuesto.
- **Cómo compruebo que sirve:** cada semana restauro el último respaldo en un servidor de prueba, levanto Odoo con esa base y reviso que inicie, que se pueda entrar, que el número de facturas y asientos coincida con producción y que se abran los adjuntos. Cada trimestre hago un simulacro completo midiendo cuánto tardo en volver a estar operativo. Un respaldo que nunca se restauró no es un respaldo.

### 3.3 Odoo, desarrollo propio o el módulo de logística

**Construiría el ERP sobre Odoo Community, con desarrollos propios y en servidores propios.** No lo haría desde cero ni sobre el módulo de logística.

Por qué:
- **Control propio:** si la empresa tiene un departamento de tecnología, es mejor tener el control de todo (servidores, código y datos) y no tercerizarlo. Con un tercero se pierde en tiempos de respuesta y en errores que no podemos corregir nosotros. Odoo Community no paga licencias, y lo que falte se desarrolla como módulos propios.
- **No desde cero:** Odoo ya trae contabilidad, facturación, inventario, compras y ventas, con **multiempresa y multimoneda** (7 empresas, USD/COP/PEN). Construir eso desde cero no es realista para una persona.
- **El módulo de logística propio:** lo tomaría en cuenta como base de conocimiento de los procesos y lo que ya está hecho, para armarlo de nuevo como módulo de Odoo (o integrarlo por API mientras tanto). No serviría de base para un ERP completo.

**Sobre los 4 meses:** con una sola persona no se puede tener todo completo en 4 meses, pero un ERP no se implementa de golpe: se va **habilitando área por área**. El plan es abrir cada área con lo básico para que pueda trabajar, y luego ir con los detalles. Por ejemplo: primero contabilidad y facturación (lo que no puede parar), luego compras e inventario, luego logística y el resto. Con una persona toma más de 4 meses, pero **en 4 meses ya se vería un cambio enorme**: el ERP estaría implementado y en uso en las áreas base, y el resto se iría sumando.

Riesgos y cómo los manejo:
- **Localizaciones y facturación electrónica (SRI, DIAN, SUNAT):** las reglas de cada país cambian seguido y una sola persona no puede estar pendiente de los tres. Aquí sí consideraría un **servicio de terceros especializado** en facturación electrónica por país (que se encargue de los cambios normativos), conectado a Odoo, o hacer las conexiones propias si se tiene la capacidad. Hay que hacer seguimiento permanente.
- **Que todo dependa de una sola persona:** documentar todo y tener todo en Git. Una vez implementado el ERP y viendo la carga de trabajo, **agrandar el equipo de tecnología**. Prefiero eso a depender de un partner, por costos y tiempos de respuesta.
- **Sobre-personalización:** adaptar el proceso a Odoo antes que modificar Odoo, porque cada módulo propio hay que mantenerlo al cambiar de versión.
- **Migración de datos y resistencia al cambio:** saldos iniciales cuadrados, un tiempo de trabajo en paralelo y un usuario clave por área y por país que ayude a sus compañeros.

## Parte 4: soporte técnico

### 4.1 Persona nueva en Lima mañana (Outlook + Office 365 + acceso seguro)

1. Confirmo con RR. HH. el nombre, cargo, área, empresa (Sudcorp Perú), jefe y fecha de inicio, y si hay licencia disponible en el centro de administración de Microsoft 365 (si no, compro una Business Standard o Premium).
2. Creo el usuario en Microsoft 365 / Entra ID (`nombre.apellido@dominio`), con ubicación de uso **Perú** (obligatorio para asignar licencia), cargo, departamento y jefe.
3. Asigno la licencia; el buzón de Exchange Online se crea solo en unos minutos.
4. Lo agrego a los grupos que le corresponden (listas de distribución, Teams del área, SharePoint o carpetas, y la impresora de Lima).
5. Seguridad: contraseña temporal con cambio obligatorio al primer inicio, **MFA obligatorio** (Microsoft Authenticator) por política de acceso condicional o *security defaults*; si tenemos Intune, el equipo se inscribe y se le aplica cifrado BitLocker, antivirus (Defender) y actualizaciones.
6. Preparo el equipo: Windows actualizado, Office instalado con su cuenta, Outlook configurado, VPN si aplica y acceso a Odoo con su usuario y permisos mínimos.
7. Le entrego las credenciales por un canal separado (la contraseña temporal por teléfono o en persona, nunca por el mismo correo) y el primer día lo acompaño para registrar MFA y probar correo, Teams e impresión.
8. Le doy una guía corta de seguridad (phishing, cómo reportar incidentes) y registro el alta (inventario del equipo y licencia asignada).

### 4.2 Computadora lenta desde ayer en Quito y a veces no imprime

1. Pregunto y acoto: ¿qué cambió desde ayer? (actualización, programa instalado, cambio de red o de impresora), ¿es lento todo o solo algo?, ¿a otros les pasa con la impresora?
2. Me conecto por acceso remoto (AnyDesk, TeamViewer o Quick Assist) o voy en persona.
3. Administrador de tareas: CPU, RAM y disco al 100 %, y qué proceso los consume. Reviso los programas de inicio.
4. Espacio en disco (C: casi lleno) y estado del disco (SMART, `chkdsk`); un disco que falla explica lentitud y errores intermitentes.
5. Windows Update: si hay una actualización a medias o pendiente de reinicio, la completo y reinicio.
6. Antivirus o malware: escaneo completo con Defender; un proceso desconocido que consume recursos desde ayer es una señal de alerta.
7. Impresora: estado de la cola de impresión (trabajos trabados → reinicio el servicio "Cola de impresión" / Print Spooler y vacío la cola), si la impresora responde por red (`ping` a su IP; una IP que cambió por DHCP es un clásico, la dejo fija o reservada), el driver correcto y una página de prueba. Pruebo imprimir desde otra PC para saber si el problema es de la impresora o del equipo.
8. Red: velocidad y Wi-Fi o cable; un problema de red explica ambas cosas (lentitud con sistemas en la nube e impresora intermitente).
9. Visor de eventos (errores de disco, del spooler o de drivers desde ayer).
10. Aplico la solución, verifico con el usuario y documento la causa en el ticket. Si es hardware (disco o RAM), respaldo sus datos primero y gestiono el cambio.

### 4.3 Persona de contabilidad hizo clic en un enlace sospechoso y escribió su contraseña (primera hora)

**Prevención (lo que debería estar antes):** dentro de la empresa deberíamos tener **bloqueados los sitios no seguros** (filtro web o DNS en el firewall o en el antivirus, y protección de enlaces en el correo, por ejemplo Safe Links de Microsoft 365), además de MFA obligatorio y capacitación. Así la mayoría de estos enlaces ni siquiera abren.

**Si igual pasó, en la primera hora:**

1. **Cambiar la contraseña de su cuenta de inmediato** desde el centro de administración y **cerrar todas sus sesiones** (Entra ID → "Revocar sesiones"), para que la contraseña robada ya no sirva. Si usaba esa contraseña en otros sistemas (Odoo, banca), también la cambio ahí.
2. Si descargó o ejecutó algo, desconecto el equipo de la red y lanzo un análisis completo de antivirus.
3. Verifico el MFA: que esté activo y que el atacante no haya registrado un método nuevo; elimino lo que no reconozca.
4. Reviso los registros de inicio de sesión: accesos desde otros países o IP y si hubo algún acceso exitoso.
5. Reviso el buzón: **reglas de reenvío** nuevas (es lo primero que crean los atacantes para esconderse), aplicaciones autorizadas y correos enviados desde su cuenta. Borro lo malicioso.
6. **Riesgo financiero (es de contabilidad):** aviso a tesorería y a los bancos para revisar o bloquear transferencias, y reviso en Odoo los cambios recientes de cuentas bancarias de proveedores.
7. Busco el mismo correo en los demás buzones, lo elimino y **bloqueo el remitente y el sitio del enlace** en el filtro, para que nadie más pueda entrar.
8. Aviso al equipo de que hay un correo de phishing circulando.
9. Documento lo que pasó (hora, accesos, acciones tomadas) y, si hubo acceso a datos o dinero, escalo a gerencia. Después: capacitación y revisar por qué el filtro no bloqueó ese sitio.
10. Le explico a la persona lo que pasó sin culparla: que lo haya reportado rápido es lo que permite contenerlo.

## Parte 5: explica tu código

El código está en `infraestructura/modulo_odoo/sudcorp_conciliacion/`. Todas las rutas de esta sección son relativas a esa carpeta.

```
sudcorp_conciliacion/
├── __manifest__.py              # depende solo de base y web
├── lib/conciliador.py           # reglas del negocio en Python puro (sin Odoo)
├── models/factura.py            # sudcorp.factura + sudcorp.total + recalcular()
├── models/pago.py               # sudcorp.pago (UNIQUE por transacción)
├── models/aviso.py              # sudcorp.aviso + procesar() del webhook
├── controllers/main.py          # rutas HTTP /sudcorp/aviso y /sudcorp/resultado.csv
├── models/carga.py              # historial de cargas + datos del dashboard
├── wizard/importar.py           # carga de los dos CSV
├── static/src/dashboard/        # dashboard (componente OWL + Chart.js)
├── views/*.xml, security/ir.model.access.csv
```

### 5.1 Conexión del backend con la base de datos

- **Librería:** el ORM de Odoo, que por debajo usa **psycopg2** para hablar con PostgreSQL. No abro conexiones a mano: cada modelo hereda de `models.Model` y Odoo traduce `create`, `search` y `write` a SQL.
- **Dónde se configura:** en `infraestructura/docker-compose.yml`, servicio `odoo`, con las variables `HOST: db`, `USER: odoo` y `PASSWORD: odoo` (la imagen oficial las convierte en `--db_host`, `--db_user` y `--db_password`). `-d sudcorp` y `--db-filter=^sudcorp$` fijan la base. El resto está en `infraestructura/config/odoo.conf` (`list_db = False` oculta el gestor de bases).
- **Tablas que creé** (Odoo crea cada tabla con el `_name` del modelo cambiando el punto por `_`, y agrega `id`, `create_date`, `create_uid`, `write_date` y `write_uid`):
  - `sudcorp_factura` (`models/factura.py`): `name` (número, con `UNIQUE`, línea 38), `empresa`, `pais`, `cliente`, `moneda`, `monto`, `fecha_emision`, `motivo_importacion` y los resultados `cobrado_neto`, `comisiones`, `saldo`, `estado`, `motivo` y `transacciones`.
  - `sudcorp_pago` (`models/pago.py`): `name` (transacción, con **`UNIQUE`**, línea 24), `fecha`, `referencia` (normalizada), `referencia_original`, `moneda`, `monto`, `estado`, `comision`, `nota`, `origen` (csv o aviso), `factura_id` (clave foránea a `sudcorp_factura`) y `aplicado`.
  - `sudcorp_aviso` (`models/aviso.py`): `transaccion`, `recibido`, `cuerpo` (el JSON tal como llegó), `firma_recibida`, `firma_valida`, `resultado` (aceptado, duplicado o rechazado), `mensaje`, `factura`, `estado_factura`, `asiento` y `respuesta`.
  - `sudcorp_total` (`models/factura.py`): `moneda`, `cobrado`, `cobrado_aplicado`, `comisiones` y `saldo_pendiente`.
  - `sudcorp_carga` (`models/carga.py`): historial de cada carga, con `name` (CARGA/0001), `fecha`, `usuario_id`, los archivos `archivo_facturas` y `archivo_pagos`, `resultado_csv` (los binarios se guardan como adjuntos en el filestore, `attachment=True`), `avisos` y contadores por estado (`num_pagadas`, `num_observada`...).
  - `sudcorp_carga_linea`: la foto del resultado de cada factura (o pago sin factura) en esa carga, para consultarla en el futuro aunque luego se suban otros archivos.
  - `sudcorp_carga_total`: los totales por moneda de esa carga.
  - `sudcorp_importar` (`wizard/importar.py`) es transitoria: Odoo borra sus filas solo, con el tiempo.
- **Cuándo se abre y se cierra:** Odoo mantiene un *pool* de conexiones. Por cada petición HTTP toma una conexión, abre un **cursor** (`self.env.cr`) y una transacción; al terminar la petición sin errores hace **COMMIT** y devuelve la conexión al pool; si hay una excepción hace **ROLLBACK**. Por eso, en el webhook, todo lo que hago (guardar el pago, recalcular, guardar el aviso) queda en una sola transacción: o se guarda todo o nada. En `models/aviso.py`, líneas 87–100, uso un **savepoint** para que, si el `INSERT` choca con el `UNIQUE`, se deshaga solo ese `INSERT` y pueda seguir para registrar el aviso como duplicado.

### 5.2 Recorrido de un aviso de pago

1. **Llega la petición** a `controllers/main.py`, función `recibir_aviso` (líneas 7–26). La ruta `/sudcorp/aviso` acepta solo `POST`, sin login (`auth='public'`, porque la pasarela no tiene usuario) y sin CSRF (`csrf=False`, porque es una llamada entre servidores).
2. Leo el **cuerpo en bytes crudos** con `request.httprequest.get_data()` y el encabezado `X-Firma`. No uso el JSON ya interpretado porque la firma se calcula sobre el texto exacto: si lo volviera a serializar, `95.20` pasaría a `95.2` y la firma no coincidiría. Si el cliente no envió `Content-Type: application/json`, Odoo ya leyó el cuerpo como formulario y `get_data()` viene vacío; en ese caso (líneas 16–22) recupero el JSON, que quedó como única clave del formulario.
3. Llamo a `sudcorp.aviso.procesar(cuerpo, firma)` (`models/aviso.py`, línea 49) con `sudo()`, porque el usuario público no tiene permisos de escritura.
4. **Firma** (líneas 58–65): leo la clave con `_clave_secreta()` (línea 41), desde la variable de entorno `SUDCORP_CLAVE_PASARELA` o el parámetro del sistema `sudcorp.clave_pasarela`; nunca desde el código. Calculo `hmac.new(clave, cuerpo, sha256).hexdigest()` (línea 62) y comparo con `hmac.compare_digest` (línea 63), que tarda lo mismo acierte o falle y así evita ataques de tiempo. Si no coincide, solo guardo el intento como **rechazado** (auditoría, sin crear ningún pago) y respondo **HTTP 401**.
5. **Contenido** (líneas 68–77): `json.loads`, normalizo la referencia (mayúsculas y sin espacios) y valido que estén los campos. Si falta algo: rechazado con **HTTP 400**.
6. **Duplicado** (líneas 80–83): busco la transacción en `sudcorp_pago`. Como está en la base, se detecta aunque la aplicación se haya reiniciado y aunque la transacción hubiera llegado antes por `pagos.csv`. Si existe: **duplicado**, con **HTTP 200** (para que la pasarela no siga reintentando).
7. **Guardar el pago** (líneas 85–101): `create` dentro de un savepoint y `flush_recordset()` para forzar el `INSERT` en ese momento. Si llegan dos avisos iguales al mismo tiempo y los dos pasan el paso 6, el `UNIQUE` de la tabla hace fallar al segundo (`IntegrityError`), y lo registro como duplicado.
8. **Recalcular** (línea 104): `sudcorp.factura.recalcular()` vuelve a conciliar con las mismas reglas de la Parte 1 y deja el nuevo estado de la factura.
9. **Asiento** (`_asiento`, línea 138): Debe *Bancos – Pasarela* (monto − comisión), Debe *Gasto comisión* (si el aviso trae comisión) y Haber *Cuentas por cobrar clientes – cliente (factura)*. Si el pago no se puede aplicar (factura inexistente o moneda distinta), el Haber va a *Cobros por identificar*. Un reembolso genera el asiento inverso.
10. **Registro** (`_registrar`, línea 168): guarda en `sudcorp_aviso` el cuerpo, la firma, el resultado, el mensaje, el asiento y la respuesta, y devuelve el JSON. El controlador lo envía con `request.make_json_response(respuesta, status=codigo)`. Al terminar la petición, Odoo hace COMMIT.

### 5.3 Estado de una factura

Todo está en `lib/conciliador.py`, para que sea igual en la carga de CSV, en el webhook y en la línea de comandos:

1. `leer_csv` (línea 98) lee el archivo: detecta el separador, normaliza encabezados, une líneas partidas e ignora líneas vacías.
2. `preparar_facturas` (línea 152) y `preparar_pagos` (línea 181) limpian los valores: referencia con `normalizar_referencia` (línea 52), montos con `parsear_monto` (línea 61) y estados sin tildes y en minúsculas. En pagos, una transacción repetida se descarta (se cuenta una vez).
3. `conciliar` (línea 252) recorre cada pago:
   - si su referencia no está entre las facturas → va a **pagos sin factura**;
   - si su estado no es `aprobado` ni `reembolso` (por ejemplo, `rechazado`) → se lista en la factura pero no suma;
   - si la moneda es distinta a la de la factura → se agrega un **motivo** a la factura y el pago no se aplica;
   - si no, suma su efecto con `efecto_pago` (línea 225): `aprobado` suma el monto y `reembolso` resta su valor absoluto. También suma la comisión.
4. `estado_factura` (línea 239) decide, con una tolerancia de medio centavo para evitar errores de redondeo de `float`:
   - si la factura tiene algún motivo (moneda distinta, factura repetida en el archivo, monto inválido, transacción con datos en conflicto, reembolsos mayores a lo cobrado) → **Observada**, con el motivo en la columna `motivo`;
   - cobrado neto = 0 → **Pendiente**;
   - cobrado neto = monto → **Pagada**;
   - 0 < cobrado neto < monto → **Pago parcial**;
   - cobrado neto > monto → **Pago en exceso**.
5. `totales_por_moneda` (línea 312) suma el cobrado, el cobrado aplicado, las comisiones y el saldo pendiente.
6. En Odoo, `recalcular()` (`models/factura.py`, línea 41) convierte los registros a dict, llama a `conciliar` y escribe los resultados de vuelta en `sudcorp_factura`, `sudcorp_pago` y `sudcorp_total`.
7. Al subir archivos, `action_procesar` (`wizard/importar.py`) guarda el resultado con `sudcorp.carga.crear_desde_resultado()` (historial) y abre el dashboard. El dashboard (`static/src/dashboard/dashboard.js`) pide los datos con `orm.call('sudcorp.carga', 'get_dashboard', [carga_id])`: con `carga_id` lee la foto guardada y sin él recalcula el estado actual. Luego dibuja los gráficos con Chart.js (`dibujarGraficos`).

### 5.4 Uso de IA

- **Herramienta:** Claude (Claude Code, en la terminal), como asistente durante las 3 horas.
- **Para qué la usé:** generar la primera versión del conciliador y del módulo de Odoo (modelos, vistas, controlador y wizard), el `docker-compose.yml`, y redactar el README y estas respuestas a partir de mis decisiones (Odoo 19 Community, modelos propios en vez de `account.move`, la clave en variable de entorno, responder 200 a los duplicados).
- **Qué revisé, corregí o cambié al probarlo** (instalé el módulo en Odoo 19 y lo probé con los CSV y los avisos):
  1. **Línea partida del CSV:** la primera versión unía el fragmento `05` (resto de la fecha de la factura 000102) con la línea **siguiente** y generaba una factura `05EC-001-001-000103`. Lo corregí para que un fragmento de una sola columna se pegue a la fila **anterior** (`leer_csv`).
  2. **Permisos:** al conciliar desde Odoo fallaba con *"You are not allowed to create 'Totales por moneda'"*, porque esa tabla es de solo lectura para los usuarios. La escribe el sistema con `sudo()` en `recalcular()`.
  3. **Firma sin `Content-Type`:** al reenviar el Aviso 1 con `curl -d` daba "firma inválida", aunque la firma era correcta: Odoo había consumido el cuerpo como formulario. Agregué la recuperación del cuerpo en el controlador.
  4. **Aviso 3:** verifiqué con Python que su firma corresponde a `"monto":760000` y no a `76000`, para confirmar que el rechazo es correcto y no un error de mi código.
  5. Agregué el id de transacción en los avisos rechazados (auditoría) y ordené las facturas como vienen en el archivo, para que el `resultado.csv` de Odoo sea igual al de la línea de comandos.
  6. Comprobé contra la copia local del código de Odoo 19 los cambios de API que la IA podía equivocar: `models.Constraint` reemplaza a `_sql_constraints` y `<list>` reemplaza a `<tree>`.
- **Cómo lo validé:** comparé el `resultado.csv` generado por Odoo con el de la línea de comandos (son iguales), envié los 3 avisos, reinicié Odoo y reenvié el Aviso 1 (sigue siendo duplicado), y probé un CSV con errores (separador `;`, BOM, montos `1.150,00`, factura repetida, monto `abc`, transacción repetida con otros datos y estado desconocido).
