# Sudcorp – Conciliación de cobros (módulo Odoo 19)

Módulo de **Odoo 19 Community** (`sudcorp_conciliacion`) que:

1. **Parte 1:** carga `facturas.csv` y `pagos.csv`, cruza cada cobro con su factura, asigna el estado (Pagada, Pago parcial, Pendiente, Pago en exceso u Observada con su motivo), lista los pagos sin factura, calcula los totales por moneda y exporta `resultado.csv`.
2. **Parte 2:** expone el webhook `POST /sudcorp/aviso`, valida la firma HMAC-SHA256 del encabezado `X-Firma`, detecta duplicados en la base de datos, muestra el asiento contable y el nuevo estado de la factura, y guarda cada aviso con su resultado.
3. Todo se guarda en **PostgreSQL** (la base de Odoo).

La lógica de conciliación está en Python puro (`infraestructura/modulo_odoo/sudcorp_conciliacion/lib/conciliador.py`): la usa el módulo y también se puede ejecutar sola desde la terminal.

## Aplicación publicada

La aplicación está desplegada en un servidor real en la nube, con HTTPS: **https://ecuaself.com**. El webhook de avisos está en `https://ecuaself.com/sudcorp/aviso`.

> El Aviso 1 sale **aceptado** solo la primera vez que llega a un servidor. Desde ahí, cualquier reenvío (de cualquier persona) responde **duplicado**, que es justamente lo que pide la Parte 2.

## Qué hay en cada carpeta

```
Sudcorp-addons-odoo/
├── README.md                      ← este archivo: cómo abrir y probar todo
├── abrir_windows.bat              ← abre la aplicación (doble clic)
├── abrir_mac.command              ← abre la aplicación (doble clic)
├── abrir_linux.sh                 ← abre la aplicación (./abrir_linux.sh)
├── probar_avisos_windows.bat      ← envía los 3 avisos de prueba (Parte 2)
├── probar_avisos_mac.command
├── probar_avisos_linux.sh
├── infraestructura/               ← todo lo necesario para levantar la aplicación
│   ├── docker-compose.yml         ← Odoo 19 + PostgreSQL 16 (Parte 3)
│   ├── config/odoo.conf
│   └── modulo_odoo/sudcorp_conciliacion/   ← el código (módulo de Odoo)
└── datos/
    ├── RESPUESTAS.md              ← respuestas de las Partes 3, 4 y 5
    ├── resultado.csv              ← resultado generado por la aplicación (Parte 1)
    └── archivos_de_prueba/        ← facturas.csv, pagos.csv y los cuerpos de los avisos
```

---

## Cómo abrir la aplicación (menos de 10 minutos)

Único requisito: **Docker** (gratis). En Windows y macOS, instalar [Docker Desktop](https://www.docker.com/products/docker-desktop/) y tenerlo abierto; en Linux, `docker` y `docker compose`.

**Opción 1: doble clic.** El lanzador hace todo solo: si falta Docker, ofrece instalarlo (Windows con `winget`, macOS con Homebrew, Linux con `apt`); si está apagado, lo enciende; levanta la aplicación, espera a que responda y abre el navegador en la pantalla de ingreso. Lo único que puede pedir es confirmar el permiso de administrador, aceptar el acuerdo de uso de Docker Desktop la primera vez y, en algunos Windows, reiniciar después de instalar Docker.

| Sistema | Qué hacer |
|---|---|
| Windows | Doble clic en `abrir_windows.bat` |
| macOS | Doble clic en `abrir_mac.command` (si macOS no lo deja la primera vez: clic derecho → Abrir) |
| Linux | En una terminal, dentro de la carpeta: `./abrir_linux.sh` (o `bash abrir_linux.sh`). En Linux el doble clic no ejecuta scripts: abre la carpeta, clic derecho → *Abrir en una terminal* y escribe el comando. |

**Opción 2: un solo comando** (igual en los tres sistemas):

```bash
git clone https://github.com/<usuario>/Sudcorp-addons-odoo.git
cd Sudcorp-addons-odoo
docker compose -f infraestructura/docker-compose.yml up -d
```

Ese comando levanta PostgreSQL 16 y Odoo 19, crea la base `sudcorp` e instala el módulo. El primer arranque tarda 1–3 minutos (descarga ~1 GB de imágenes e instala). Para apagarlo: `docker compose -f infraestructura/docker-compose.yml down` (con `-v`, además borra los datos).

- Abrir **http://localhost:8069** → usuario `admin`, clave `admin`.
- Menú **Conciliación Sudcorp → Cargar archivos**: subir `facturas.csv` y `pagos.csv` (hay copias en `datos/archivos_de_prueba/`) → **Conciliar**. Se abre directamente el **dashboard** de esa carga, con el botón para descargar `resultado.csv`.
- **Dashboard** (pantalla de inicio de la app):
  - KPIs: facturas, pagadas, pendientes y las que requieren revisión.
  - Una tarjeta por moneda con facturado, cobrado, aplicado, comisiones, saldo pendiente y % cobrado.
  - Gráficos (Chart.js): facturas por estado, estado por empresa y cobrado vs. pendiente por moneda.
  - Tablas: facturas que requieren revisión con su motivo, pagos sin factura, detalle por factura, últimos avisos de la pasarela e historial de cargas.
- **Historial de cargas:** cada carga queda registrada con fecha, usuario, los archivos originales, el `resultado.csv` y una foto del resultado de cada factura. Desde el historial se puede volver a abrir el dashboard de cualquier carga anterior. El dashboard sin carga seleccionada muestra el **estado actual**, que incluye los pagos que llegaron por aviso.
- **Facturas**: estado de cada factura (colores por estado, agrupado por moneda, vistas pivot y gráfico).
- **Pagos → Pagos sin factura**; **Reportes → Totales por moneda / Tablero / Descargar resultado.csv**.
- **Avisos (webhook)**: cada aviso recibido con su resultado, asiento y respuesta.

La clave de la pasarela se pasa por la variable de entorno `SUDCORP_CLAVE_PASARELA` (en `infraestructura/docker-compose.yml` tiene por defecto la clave de la prueba; en producción iría en un `.env` o gestor de secretos, nunca en el código).

### Sin Odoo (solo la Parte 1, desde la terminal)

```bash
python3 infraestructura/modulo_odoo/sudcorp_conciliacion/lib/conciliador.py datos/archivos_de_prueba/facturas.csv datos/archivos_de_prueba/pagos.csv -o datos/resultado.csv
```

No necesita librerías externas (solo Python 3.8+). Imprime el resultado y genera `resultado.csv`.

---

## Parte 1: resultado con los archivos de la prueba

`datos/resultado.csv` (incluido en el repositorio) tiene una fila por factura (`FACTURA`), una por pago sin factura (`PAGO_SIN_FACTURA`) y una por moneda (`TOTAL_MONEDA`).

| Factura | Estado | Por qué |
|---|---|---|
| EC-001-001-000101 | Pendiente | Cobro de 1150 (TX-90001) reembolsado por completo (TX-90012): neto 0 |
| EC-001-001-000102 | Pagada | 200 + 280.50 = 480.50 |
| EC-001-001-000103 | Pendiente | TX-90004 fue rechazado: no cuenta |
| EC-001-001-000104 | Pendiente | Sin cobros en el archivo (se paga con el Aviso 1) |
| CO-FE-2045 | Pagada | TX-90005 viene dos veces: se cuenta una sola vez |
| CO-FE-2046 | Pago en exceso | TX-90006 y TX-90007 son transacciones distintas: 24.800.000 cobrado sobre 12.400.000 |
| CO-FE-2047 | Pendiente | Sin cobros |
| PE-F001-0331 | Pagada | 5200 |
| PE-F001-0332 | Observada | TX-90009 pagó en USD y la factura es en PEN: el pago no se aplica |
| PE-F001-0333 | Pagada | Referencia `pe-f001-0333 ` (minúsculas y espacio) normalizada |

Pagos sin factura: **TX-90010** (PE-F001-0399 no existe).

Totales por moneda:

| Moneda | Total cobrado | Comisiones | Saldo pendiente por cobrar | Cobrado aplicado a facturas |
|---|---|---|---|---|
| USD | 2370.90 | 105.63 | 3545.20 | 480.50 |
| COP | 28.650.000 | 859.500 | 760.000 | 28.650.000 |
| PEN | 15540.00 | 466.20 | 1890.40 | 14900.00 |

### Decisiones tomadas (y por qué)

- **Limpieza de datos antes de cruzar:** referencias sin espacios y en mayúsculas; estados y encabezados sin tildes y en minúsculas; detección de separador `,` o `;`; montos con formato `1150.00`, `1.150,00` o `1,150.00`; UTF-8 con o sin BOM (o Latin-1 de Excel); líneas vacías ignoradas; **líneas partidas unidas** (en el PDF, la fecha de la factura 000102 viene cortada en `2026-11-` / `05`).
- **Duplicados:** una misma `transaccion` se cuenta una vez. Si se repite con datos distintos se usa la primera y la factura queda Observada para revisión. Dos transacciones diferentes por el mismo monto (TX-90006/TX-90007) **no** son duplicados: es un cobro doble real y por eso la factura queda en Pago en exceso.
- **Reembolso:** resta su valor absoluto (venga con signo negativo o positivo).
- **Moneda distinta:** el pago no se aplica y la factura queda Observada con el motivo.
- **Total cobrado** = todo lo que entró por la pasarela (aprobados − reembolsos) en esa moneda, aplicado o no. Se muestra aparte el **cobrado aplicado a facturas**, para que se vea el dinero por identificar (TX-90009 en USD y TX-90010 en PEN).
- **Comisiones:** de los pagos que cuentan (aprobados y reembolsos); las de los rechazados no.
- **Saldo pendiente** = monto de la factura − cobrado neto (mínimo 0) por factura, sumado por moneda. Una factura Observada por moneda distinta sigue con todo su saldo pendiente.

---

## Parte 2: avisos de pago (webhook)

Enviados con `curl` contra la aplicación levantada con `docker compose up -d`. Se usa `--data-binary` para que el cuerpo llegue **exactamente** igual (la firma depende de cada byte):

```bash
# Aviso 1
curl -s -X POST http://localhost:8069/sudcorp/aviso \
  -H 'Content-Type: application/json' \
  -H 'X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30' \
  --data-binary '{"transaccion":"TX-90013","referencia":"EC-001-001-000104","moneda":"USD","monto":95.20,"estado":"aprobado","fecha":"2026-11-25"}'

# Aviso 2: el mismo comando otra vez

# Aviso 3
curl -s -X POST http://localhost:8069/sudcorp/aviso \
  -H 'Content-Type: application/json' \
  -H 'X-Firma: f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5' \
  --data-binary '{"transaccion":"TX-90014","referencia":"CO-FE-2047","moneda":"COP","monto":76000,"estado":"aprobado","fecha":"2026-11-26"}'
```

También están los lanzadores que envían los tres en orden: `probar_avisos_windows.bat` (doble clic; usa el `curl.exe` que trae Windows 10/11), `probar_avisos_mac.command` (doble clic) y `./probar_avisos_linux.sh`. Al abrirlos **preguntan a dónde enviar**: `1` a esta computadora (`http://localhost:8069`) o `2` al servidor publicado (`https://ecuaself.com`). También aceptan la URL como parámetro, por ejemplo `./probar_avisos_linux.sh https://ecuaself.com`. Los cuerpos exactos están en `datos/archivos_de_prueba/aviso1.json` y `aviso3.json`; también sirven para Postman (Body → binary).

### Qué respondió la solución

Salida real de `./probar_avisos_linux.sh`, con la base recién creada y los CSV ya cargados:

**Aviso 1 → aceptado (HTTP 200).** La firma coincide, la transacción es nueva y está aprobada. La factura EC-001-001-000104 pasa de *Pendiente* a **Pagada**:

```json
{"resultado": "aceptado", "mensaje": "Pago aceptado y aplicado a la factura EC-001-001-000104",
 "transaccion": "TX-90013", "factura": "EC-001-001-000104", "estado_factura": "Pagada", "saldo_pendiente": 0.0,
 "asiento": [
   {"cuenta": "1.1.1.05 Bancos - Pasarela de pagos", "debe": 95.2, "haber": 0.0, "moneda": "USD"},
   {"cuenta": "1.1.2.01 Cuentas por cobrar clientes - Distribuidora Sierra (EC-001-001-000104)", "debe": 0.0, "haber": 95.2, "moneda": "USD"}]}
```

| Cuenta | Debe | Haber |
|---|---|---|
| 1.1.1.05 Bancos – Pasarela de pagos | 95.20 | |
| 1.1.2.01 Cuentas por cobrar clientes – Distribuidora Sierra (EC-001-001-000104) | | 95.20 |

(Si el aviso trae `comision`, se agrega una línea al Debe en *5.2.1.03 Gastos bancarios – comisiones pasarela* y el banco recibe el neto.)

**Aviso 2 → duplicado (HTTP 200).** TX-90013 ya existe en la tabla `sudcorp_pago`. No se registra otra vez; solo queda el aviso en el historial. Se responde 200 para que la pasarela no siga reintentando:

```json
{"resultado": "duplicado", "mensaje": "La transacción TX-90013 ya fue procesada", "transaccion": "TX-90013"}
```

Comprobé que también se detecta **después de reiniciar Odoo**, porque se busca en la base y además hay un `UNIQUE` en la tabla.

**Aviso 3 → rechazado (HTTP 401), firma inválida.** La firma enviada no corresponde al contenido. Al investigarlo, la firma `f8013a32…` es exactamente el HMAC del mismo JSON con `"monto":760000` (el valor real de la factura CO-FE-2047), pero el cuerpo dice `"monto":76000`. **El monto fue alterado después de firmarse**, así que se rechaza, no se crea ningún pago y la factura CO-FE-2047 sigue *Pendiente*. Solo queda el intento en el historial de avisos, para auditoría:

```json
{"resultado": "rechazado", "mensaje": "Firma inválida: el aviso fue alterado o no viene de la pasarela", "transaccion": "TX-90014"}
```

Historial guardado en la tabla `sudcorp_aviso` (menú *Avisos (webhook)*):

| id | transacción | resultado | mensaje |
|---|---|---|---|
| 1 | TX-90013 | aceptado | Pago aceptado y aplicado a la factura EC-001-001-000104 |
| 2 | TX-90013 | duplicado | La transacción TX-90013 ya fue procesada |
| 3 | TX-90014 | rechazado | Firma inválida: el aviso fue alterado o no viene de la pasarela |

> Interpretación: el enunciado dice "si la firma no coincide, no registrar nada" y también "guardar cada aviso recibido y su resultado". Para cumplir ambas cosas, de un aviso rechazado **no se registra ningún pago ni asiento**; solo queda el intento en el historial de auditoría, marcado como rechazado.

> Nota: si alguien envía el aviso sin `Content-Type: application/json` (por ejemplo, `curl -d`), Odoo interpreta el cuerpo como formulario. El controlador lo detecta y recupera el JSON original para validar la firma igual.

---

## Qué completé y qué quedó pendiente

Completado:
- Parte 1 completa (módulo Odoo y script de línea de comandos), con `resultado.csv`.
- Parte 2 completa: firma, duplicados persistentes (`UNIQUE` en la base), asiento, estado de la factura y registro de cada aviso.
- Parte 3: `docker-compose.yml` y respuestas escritas.
- Partes 4 y 5: respuestas en [datos/RESPUESTAS.md](datos/RESPUESTAS.md).

Cómo se probó: el módulo se instaló y se probó en **Odoo 19.0 Community (código fuente oficial) con PostgreSQL 16**: carga de CSV desde el wizard, los 3 avisos, reinicio del servidor y reenvío del Aviso 1 (sigue siendo duplicado), y las vistas en el navegador. El `docker-compose.yml` usa las imágenes oficiales `odoo:19.0` y `postgres:16`; en mi equipo de desarrollo (un contenedor sin permisos para crear redes de Docker) no pude levantarlo, así que es la única pieza que no ejecuté de punta a punta.

Pendiente / mejoras con más tiempo:
- El asiento se **muestra** con un plan de cuentas referencial; en producción se crearía un `account.move` real en la compañía de la factura, usando el módulo de contabilidad de Odoo.
- Las facturas se cargan como modelo propio (`sudcorp.factura`) y no como `account.move`, para no depender de la configuración contable de 3 países en una prueba de 3 horas.
- Pruebas automáticas (tests de Odoo) del conciliador y del webhook.
- Control de acceso por empresa (reglas multiempresa) y límite de peticiones en el webhook.

## Herramientas de IA usadas

Claude (Claude Code), para la estructura del módulo, el conciliador y la redacción. Detalle de qué revisé y corregí en la Parte 5 de [datos/RESPUESTAS.md](datos/RESPUESTAS.md#parte-5-explica-tu-código).
