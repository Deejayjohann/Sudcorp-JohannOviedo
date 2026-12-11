#!/usr/bin/env python3
"""Motor de conciliación de cobros vs. facturas (Python puro, sin Odoo).

Lo usa el módulo de Odoo (wizard de importación y webhook) y también se puede
ejecutar solo desde la terminal para generar resultado.csv:

    python3 sudcorp_conciliacion/lib/conciliador.py facturas.csv pagos.csv -o resultado.csv
"""
import csv
import io
import re
import sys
import unicodedata
from datetime import datetime

# Estados de factura (los textos exactos que pide el enunciado)
PAGADA = 'Pagada'
PARCIAL = 'Pago parcial'
PENDIENTE = 'Pendiente'
EXCESO = 'Pago en exceso'
OBSERVADA = 'Observada'

TOLERANCIA = 0.005  # medio centavo: evita errores de redondeo de float

COLUMNAS_FACTURAS = ['factura', 'empresa', 'pais', 'cliente', 'moneda', 'monto', 'fecha_emision']
COLUMNAS_PAGOS = ['transaccion', 'fecha', 'referencia', 'moneda', 'monto', 'estado', 'comision']


# ---------------------------------------------------------------------------
# 1. Lectura y limpieza de los archivos
# ---------------------------------------------------------------------------

def decodificar(contenido):
    """bytes -> str. Acepta UTF-8 (con o sin BOM) y, si falla, Latin-1 (Excel)."""
    if isinstance(contenido, str):
        return contenido.lstrip('﻿')
    try:
        return contenido.decode('utf-8-sig')
    except UnicodeDecodeError:
        return contenido.decode('latin-1')


def sin_tildes(texto):
    texto = unicodedata.normalize('NFKD', texto)
    return ''.join(c for c in texto if not unicodedata.combining(c))


def normalizar_encabezado(nombre):
    return re.sub(r'\s+', '_', sin_tildes(nombre or '').strip().lower())


def normalizar_referencia(valor):
    """' pe-f001-0333 ' -> 'PE-F001-0333' (sin espacios, en mayúsculas)."""
    return re.sub(r'\s+', '', valor or '').upper()


def normalizar_texto(valor):
    return sin_tildes((valor or '').strip()).lower()


def parsear_monto(valor):
    """Convierte '1150.00', '1.150,00', '1,150.00', '$ 95.20' o '3850000' en float.

    Devuelve None si el texto no es un número.
    """
    texto = re.sub(r'[^\d,.\-]', '', (valor or '').strip())
    if not texto or texto in '-.,':
        return None
    if ',' in texto and '.' in texto:
        # El separador que aparece al final es el decimal
        if texto.rfind(',') > texto.rfind('.'):
            texto = texto.replace('.', '').replace(',', '.')
        else:
            texto = texto.replace(',', '')
    elif ',' in texto:
        partes = texto.split(',')
        # '95,20' es decimal; '3,850,000' son miles
        if len(partes) == 2 and len(partes[1]) != 3:
            texto = texto.replace(',', '.')
        else:
            texto = texto.replace(',', '')
    try:
        return float(texto)
    except ValueError:
        return None


def parsear_fecha(valor):
    texto = (valor or '').strip()
    for formato in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
        try:
            return datetime.strptime(texto, formato).date().isoformat()
        except ValueError:
            pass
    return texto or None


def leer_csv(contenido, columnas):
    """Lee un CSV tolerante a errores típicos de un archivo real.

    - Detecta el separador (',' o ';').
    - Normaliza encabezados (mayúsculas, tildes, espacios).
    - Une líneas partidas (p. ej. la fecha '2026-11-' + '05' al copiar del PDF).
    - Ignora líneas vacías.
    Devuelve (filas, errores) donde filas es una lista de dict.
    """
    texto = decodificar(contenido).replace('\r\n', '\n').replace('\r', '\n')
    lineas = [l for l in texto.split('\n') if l.strip()]
    if not lineas:
        return [], ['Archivo vacío']

    separador = ';' if lineas[0].count(';') > lineas[0].count(',') else ','
    encabezado = [normalizar_encabezado(c) for c in next(csv.reader([lineas[0]], delimiter=separador))]
    faltantes = [c for c in columnas if c not in encabezado]
    if faltantes:
        return [], ['Faltan columnas: %s' % ', '.join(faltantes)]

    n = len(encabezado)
    filas, errores = [], []
    pendiente = ''     # inicio de una fila partida que aún no completa sus columnas
    ultima_cruda = ''  # texto de la última fila leída, por si la línea actual es su continuación
    for numero, linea in enumerate(lineas[1:], start=2):
        candidata = pendiente + linea if pendiente else linea
        valores = next(csv.reader([candidata], delimiter=separador))
        if len(valores) < n:
            # Caso 1: la fila anterior se partió en su último campo ('2026-11-' + '05')
            if not pendiente and filas and len(valores) == 1:
                unida = ultima_cruda + linea.strip()
                valores_unidos = next(csv.reader([unida], delimiter=separador))
                if len(valores_unidos) == n:
                    fila = {k: (v or '').strip() for k, v in zip(encabezado, valores_unidos)}
                    fila['_linea'] = filas[-1]['_linea']
                    filas[-1] = fila
                    ultima_cruda = unida
                    continue
            # Caso 2: esta fila se partió y sigue en la próxima línea
            pendiente = candidata
            continue
        pendiente = ''
        ultima_cruda = candidata
        if len(valores) > len(encabezado):
            errores.append('Línea %d: tiene más columnas de las esperadas, se ignora' % numero)
            continue
        fila = {k: (v or '').strip() for k, v in zip(encabezado, valores)}
        fila['_linea'] = numero
        filas.append(fila)
    if pendiente:
        errores.append('Última línea incompleta, se ignora: %s' % pendiente)
    return filas, errores


def preparar_facturas(filas):
    facturas, errores = {}, []
    for fila in filas:
        numero = normalizar_referencia(fila.get('factura'))
        monto = parsear_monto(fila.get('monto'))
        if not numero:
            errores.append('Línea %s: factura sin número' % fila['_linea'])
            continue
        factura = {
            'factura': numero,
            'empresa': fila.get('empresa', ''),
            'pais': fila.get('pais', '').upper(),
            'cliente': fila.get('cliente', ''),
            'moneda': fila.get('moneda', '').strip().upper(),
            'monto': monto,
            'fecha_emision': parsear_fecha(fila.get('fecha_emision')),
            'motivos': [],
        }
        if monto is None or monto <= 0:
            factura['motivos'].append('Monto de factura inválido (%s)' % fila.get('monto'))
        if not factura['moneda']:
            factura['motivos'].append('Factura sin moneda')
        if numero in facturas:
            facturas[numero]['motivos'].append('Factura repetida en el archivo (línea %s)' % fila['_linea'])
            continue
        facturas[numero] = factura
    return facturas, errores


def preparar_pagos(filas):
    """Limpia los pagos y descarta transacciones repetidas.

    Una transacción repetida (mismo id) se cuenta solo una vez. Si la repetición
    trae datos distintos se reporta como conflicto.
    """
    pagos, vistos, avisos = [], {}, []
    for fila in filas:
        tx = (fila.get('transaccion') or '').strip().upper()
        pago = {
            'transaccion': tx,
            'fecha': parsear_fecha(fila.get('fecha')),
            'referencia_original': fila.get('referencia', ''),
            'referencia': normalizar_referencia(fila.get('referencia')),
            'moneda': (fila.get('moneda') or '').strip().upper(),
            'monto': parsear_monto(fila.get('monto')),
            'estado': normalizar_texto(fila.get('estado')),
            'comision': parsear_monto(fila.get('comision')) or 0.0,
            'nota': '',
        }
        if not tx:
            avisos.append('Línea %s: pago sin número de transacción, se ignora' % fila['_linea'])
            continue
        if pago['monto'] is None:
            avisos.append('Línea %s: %s tiene monto inválido (%s), se ignora' % (fila['_linea'], tx, fila.get('monto')))
            continue
        if tx in vistos:
            original = vistos[tx]
            iguales = all(original[k] == pago[k] for k in ('referencia', 'moneda', 'monto', 'estado'))
            if iguales:
                avisos.append('%s repetida en la línea %s: se cuenta una sola vez' % (tx, fila['_linea']))
            else:
                avisos.append('%s repetida con datos distintos (línea %s): se usa la primera' % (tx, fila['_linea']))
                original['nota'] = 'Transacción repetida con datos distintos'
            continue
        vistos[tx] = pago
        pagos.append(pago)
    return pagos, avisos


# ---------------------------------------------------------------------------
# 2. Reglas del negocio
# ---------------------------------------------------------------------------

def efecto_pago(pago):
    """Cuánto suma (o resta) el pago al cobro de la factura según su estado.

    aprobado  -> +monto
    reembolso -> -|monto| (resta lo cobrado, venga con signo + o -)
    rechazado / cualquier otro estado -> 0 (no cuenta)
    """
    if pago['estado'] == 'aprobado':
        return pago['monto']
    if pago['estado'] == 'reembolso':
        return -abs(pago['monto'])
    return 0.0


def estado_factura(factura, neto):
    """Decide el estado de una factura a partir de lo cobrado neto."""
    if factura['motivos']:
        return OBSERVADA
    if abs(neto) < TOLERANCIA:
        return PENDIENTE
    if abs(neto - factura['monto']) < TOLERANCIA:
        return PAGADA
    if neto < factura['monto']:
        return PARCIAL if neto > 0 else OBSERVADA
    return EXCESO


def conciliar(facturas, pagos):
    """Cruza pagos con facturas. Recibe los dict de preparar_facturas/preparar_pagos.

    Devuelve un dict con: facturas (resultado por factura), sin_factura (pagos
    que no corresponden a ninguna factura) y totales (por moneda).
    """
    resultado = {}
    for numero, f in facturas.items():
        resultado[numero] = dict(f, motivos=list(f['motivos']), neto=0.0, comisiones=0.0,
                                 transacciones=[], detalle=[])

    sin_factura, no_aplicados = [], []
    for pago in pagos:
        factura = resultado.get(pago['referencia'])
        if factura is None:
            sin_factura.append(pago)
            continue
        etiqueta = '%s (%s %s)' % (pago['transaccion'], pago['estado'] or 'sin estado', _fmt(pago['monto']))
        factura['transacciones'].append(etiqueta)
        if pago['nota']:
            factura['motivos'].append('%s: %s' % (pago['transaccion'], pago['nota']))

        if pago['estado'] not in ('aprobado', 'reembolso'):
            if pago['estado'] != 'rechazado':
                factura['detalle'].append('%s con estado desconocido "%s", no cuenta' % (pago['transaccion'], pago['estado']))
            continue
        if pago['moneda'] != factura['moneda']:
            factura['motivos'].append('Moneda no coincide: %s pagó en %s y la factura es en %s (pago no aplicado)'
                                      % (pago['transaccion'], pago['moneda'], factura['moneda']))
            no_aplicados.append(pago)
            continue
        if pago['estado'] == 'aprobado' and pago['monto'] <= 0:
            factura['motivos'].append('%s aprobado con monto no positivo (%s)' % (pago['transaccion'], _fmt(pago['monto'])))
            no_aplicados.append(pago)
            continue
        factura['neto'] += efecto_pago(pago)
        factura['comisiones'] += pago['comision']
        if pago['estado'] == 'reembolso':
            factura['detalle'].append('Reembolso %s de %s' % (pago['transaccion'], _fmt(abs(pago['monto']))))

    for f in resultado.values():
        if f['monto'] is not None:
            if f['neto'] < -TOLERANCIA:
                f['motivos'].append('Reembolsos mayores a lo cobrado')
            f['estado'] = estado_factura(f, f['neto'])
            f['saldo'] = max(f['monto'] - f['neto'], 0.0)
        else:
            f['estado'] = OBSERVADA
            f['saldo'] = 0.0
        if f['estado'] == PENDIENTE and f['transacciones'] and not f['detalle']:
            f['detalle'].append('Sin cobros aprobados')

    return {
        'facturas': list(resultado.values()),
        'sin_factura': sin_factura,
        'totales': totales_por_moneda(resultado.values(), pagos),
        'no_aplicados': no_aplicados,
    }


def totales_por_moneda(facturas, pagos):
    """Totales por moneda.

    - cobrado: neto de todos los pagos que cuentan (aprobados - reembolsos), estén
      o no aplicados a una factura, en la moneda en que se cobraron.
    - cobrado_aplicado: la parte de lo cobrado que sí se aplicó a facturas.
    - comisiones: comisiones de los pagos que cuentan.
    - saldo_pendiente: lo que falta cobrar de las facturas (monto - neto, mínimo 0).
    """
    totales = {}

    def fila(moneda):
        return totales.setdefault(moneda, {'moneda': moneda, 'cobrado': 0.0, 'cobrado_aplicado': 0.0,
                                           'comisiones': 0.0, 'saldo_pendiente': 0.0})

    for pago in pagos:
        if pago['estado'] in ('aprobado', 'reembolso'):
            t = fila(pago['moneda'] or '?')
            t['cobrado'] += efecto_pago(pago)
            t['comisiones'] += pago['comision']
    for f in facturas:
        t = fila(f['moneda'] or '?')
        t['cobrado_aplicado'] += f['neto']
        t['saldo_pendiente'] += f['saldo']
    return [totales[m] for m in sorted(totales)]


# ---------------------------------------------------------------------------
# 3. Salida
# ---------------------------------------------------------------------------

COLUMNAS_RESULTADO = ['tipo', 'referencia', 'empresa', 'cliente', 'moneda', 'monto_factura', 'cobrado_neto',
                      'comisiones', 'saldo_pendiente', 'estado', 'motivo', 'transacciones']


def _fmt(numero):
    if numero is None:
        return ''
    return ('%.2f' % numero).rstrip('0').rstrip('.') if float(numero).is_integer() else '%.2f' % numero


def resultado_a_csv(resultado):
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(COLUMNAS_RESULTADO)
    for f in resultado['facturas']:
        w.writerow(['FACTURA', f['factura'], f['empresa'], f['cliente'], f['moneda'], _fmt(f['monto']),
                    _fmt(f['neto']), _fmt(f['comisiones']), _fmt(f['saldo']), f['estado'],
                    ' | '.join(f['motivos'] + f['detalle']), ' ; '.join(f['transacciones'])])
    for p in resultado['sin_factura']:
        w.writerow(['PAGO_SIN_FACTURA', p['referencia_original'].strip(), '', '', p['moneda'], '',
                    _fmt(efecto_pago(p)), _fmt(p['comision']), '', p['estado'],
                    'No existe la factura %s' % p['referencia'], p['transaccion']])
    for t in resultado['totales']:
        w.writerow(['TOTAL_MONEDA', '', '', '', t['moneda'], '', _fmt(t['cobrado']), _fmt(t['comisiones']),
                    _fmt(t['saldo_pendiente']), '', 'Cobrado aplicado a facturas: %s' % _fmt(t['cobrado_aplicado']), ''])
    return salida.getvalue()


def procesar_archivos(contenido_facturas, contenido_pagos):
    """Atajo: contenido de los dos CSV -> (resultado, lista de avisos de lectura)."""
    filas_f, err_f = leer_csv(contenido_facturas, COLUMNAS_FACTURAS)
    filas_p, err_p = leer_csv(contenido_pagos, COLUMNAS_PAGOS)
    facturas, err_f2 = preparar_facturas(filas_f)
    pagos, avisos_p = preparar_pagos(filas_p)
    avisos = ['facturas.csv: ' + e for e in err_f + err_f2] + ['pagos.csv: ' + e for e in err_p + avisos_p]
    return conciliar(facturas, pagos), avisos


def imprimir(resultado, avisos):
    print('\nFACTURAS')
    for f in resultado['facturas']:
        print('  %-20s %-4s %14s cobrado %14s  %-15s %s' % (
            f['factura'], f['moneda'], _fmt(f['monto']), _fmt(f['neto']), f['estado'],
            ' | '.join(f['motivos'] + f['detalle'])))
    print('\nPAGOS SIN FACTURA')
    for p in resultado['sin_factura']:
        print('  %s ref=%s %s %s (%s)' % (p['transaccion'], p['referencia'], p['moneda'], _fmt(p['monto']), p['estado']))
    print('\nTOTALES POR MONEDA')
    for t in resultado['totales']:
        print('  %-4s cobrado %14s  comisiones %12s  pendiente %14s  (aplicado %s)' % (
            t['moneda'], _fmt(t['cobrado']), _fmt(t['comisiones']), _fmt(t['saldo_pendiente']),
            _fmt(t['cobrado_aplicado'])))
    if avisos:
        print('\nAVISOS DE LECTURA')
        for a in avisos:
            print('  - ' + a)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Concilia pagos.csv contra facturas.csv')
    parser.add_argument('facturas')
    parser.add_argument('pagos')
    parser.add_argument('-o', '--salida', default='resultado.csv')
    args = parser.parse_args()
    with open(args.facturas, 'rb') as a, open(args.pagos, 'rb') as b:
        res, avisos_lectura = procesar_archivos(a.read(), b.read())
    with open(args.salida, 'w', encoding='utf-8', newline='') as s:
        s.write(resultado_a_csv(res))
    imprimir(res, avisos_lectura)
    print('\nResultado guardado en %s' % args.salida)
    sys.exit(0)
