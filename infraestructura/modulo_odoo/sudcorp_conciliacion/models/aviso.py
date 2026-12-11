import hashlib
import hmac
import json
import logging
import os

import psycopg2

from odoo import api, fields, models

from ..lib import conciliador

_logger = logging.getLogger(__name__)

# Cuentas del asiento (plan de cuentas referencial; en producción vendrían de account.account)
CTA_BANCO = '1.1.1.05 Bancos - Pasarela de pagos'
CTA_CLIENTES = '1.1.2.01 Cuentas por cobrar clientes'
CTA_POR_IDENTIFICAR = '2.1.9.01 Cobros por identificar'
CTA_COMISION = '5.2.1.03 Gastos bancarios - comisiones pasarela'


class SudcorpAviso(models.Model):
    _name = 'sudcorp.aviso'
    _description = 'Aviso de pago recibido de la pasarela'
    _order = 'id desc'

    transaccion = fields.Char(index=True)
    recibido = fields.Datetime(default=fields.Datetime.now, readonly=True)
    cuerpo = fields.Text('Cuerpo recibido', readonly=True)
    firma_recibida = fields.Char('X-Firma recibida', readonly=True)
    firma_valida = fields.Boolean(readonly=True)
    resultado = fields.Selection([('aceptado', 'Aceptado'), ('duplicado', 'Duplicado'),
                                  ('rechazado', 'Rechazado')], required=True, readonly=True)
    mensaje = fields.Char(readonly=True)
    factura = fields.Char(readonly=True)
    estado_factura = fields.Char('Nuevo estado de la factura', readonly=True)
    asiento = fields.Text('Asiento contable', readonly=True)
    respuesta = fields.Text('Respuesta enviada', readonly=True)

    @api.model
    def _clave_secreta(self):
        """La clave NO está en el código: viene de la variable de entorno
        SUDCORP_CLAVE_PASARELA (docker-compose / systemd) o, si no existe, del
        parámetro del sistema sudcorp.clave_pasarela (Ajustes > Técnico)."""
        return (os.environ.get('SUDCORP_CLAVE_PASARELA')
                or self.env['ir.config_parameter'].sudo().get_param('sudcorp.clave_pasarela') or '')

    @api.model
    def procesar(self, cuerpo, firma):
        """Procesa un aviso. cuerpo = bytes crudos del POST, firma = encabezado X-Firma.

        Devuelve (dict_respuesta, codigo_http). Cada aviso queda guardado en
        sudcorp.aviso con su resultado: aceptado, duplicado o rechazado.
        """
        texto = cuerpo.decode('utf-8', errors='replace')
        base = {'cuerpo': texto, 'firma_recibida': firma or '', 'transaccion': self._transaccion_de(texto)}

        # 1. Firma: HMAC-SHA256 en hexadecimal sobre los bytes EXACTOS recibidos
        clave = self._clave_secreta()
        if not clave:
            return self._registrar(base, 'rechazado', 'La clave de la pasarela no está configurada', 500)
        esperada = hmac.new(clave.encode('utf-8'), cuerpo, hashlib.sha256).hexdigest()
        if not firma or not hmac.compare_digest(esperada, firma.strip().lower()):
            # Se guarda solo el intento (auditoría); no se registra ningún pago.
            return self._registrar(base, 'rechazado', 'Firma inválida: el aviso fue alterado o no viene de la pasarela', 401)
        base['firma_valida'] = True

        # 2. Contenido
        try:
            datos = json.loads(texto)
            tx = str(datos['transaccion']).strip().upper()
            monto = float(datos['monto'])
            referencia = conciliador.normalizar_referencia(str(datos['referencia']))
            moneda = str(datos['moneda']).strip().upper()
            estado = conciliador.normalizar_texto(str(datos.get('estado', '')))
        except (ValueError, KeyError, TypeError) as error:
            return self._registrar(base, 'rechazado', 'JSON inválido o incompleto: %s' % error, 400)
        base['transaccion'] = tx

        # 3. Duplicado: se busca en la base (sobrevive a reinicios)
        Pago = self.env['sudcorp.pago']
        if Pago.search_count([('name', '=', tx)]):
            return self._registrar(base, 'duplicado', 'La transacción %s ya fue procesada' % tx, 200)

        # 4. Guardar el pago. El UNIQUE de la tabla protege si llegan dos avisos a la vez.
        try:
            with self.env.cr.savepoint():
                pago = Pago.create({
                    'name': tx,
                    'fecha': conciliador.parsear_fecha(str(datos.get('fecha', ''))) or fields.Date.today(),
                    'referencia': referencia,
                    'referencia_original': str(datos['referencia']),
                    'moneda': moneda,
                    'monto': monto,
                    'estado': estado,
                    'comision': float(datos.get('comision') or 0),
                    'origen': 'aviso',
                })
                pago.flush_recordset()
        except psycopg2.IntegrityError:
            return self._registrar(base, 'duplicado', 'La transacción %s ya fue procesada' % tx, 200)

        # 5. Reconciliar y armar el asiento
        self.env['sudcorp.factura'].recalcular()
        factura = pago.factura_id
        asiento = self._asiento(pago, factura) if estado in ('aprobado', 'reembolso') else []
        base.update({
            'factura': factura.name if factura else referencia,
            'estado_factura': factura.estado if factura else 'Sin factura',
            'asiento': self._asiento_texto(asiento),
        })
        extra = {
            'factura': base['factura'],
            'estado_factura': base['estado_factura'],
            'saldo_pendiente': factura.saldo if factura else None,
            'asiento': asiento,
        }
        if estado not in ('aprobado', 'reembolso'):
            mensaje = 'Pago guardado con estado "%s": no cuenta y no genera asiento' % estado
        elif not factura:
            mensaje = 'Pago aceptado, pero no existe la factura %s: queda por identificar' % referencia
        elif not pago.aplicado:
            mensaje = 'Pago aceptado, pero NO aplicado a la factura: %s' % (factura.motivo or 'revisar')
        else:
            mensaje = 'Pago aceptado y aplicado a la factura %s' % factura.name
        return self._registrar(base, 'aceptado', mensaje, 200, extra)

    @api.model
    def _transaccion_de(self, texto):
        """Solo para el registro de auditoría: intenta leer el id de transacción,
        aunque el aviso todavía no esté validado (no se usa para nada más)."""
        try:
            return str(json.loads(texto).get('transaccion', '')).strip().upper() or False
        except (ValueError, AttributeError):
            return False

    @api.model
    def _asiento(self, pago, factura):
        """Asiento que se registraría por el cobro (cuenta, debe, haber)."""
        monto = abs(pago.monto)
        comision = abs(pago.comision)
        if factura and pago.aplicado:
            contrapartida = '%s - %s (%s)' % (CTA_CLIENTES, factura.cliente, factura.name)
        else:
            contrapartida = '%s (%s)' % (CTA_POR_IDENTIFICAR, pago.referencia)
        lineas = [{'cuenta': CTA_BANCO, 'debe': round(monto - comision, 2), 'haber': 0.0}]
        if comision:
            lineas.append({'cuenta': CTA_COMISION, 'debe': round(comision, 2), 'haber': 0.0})
        lineas.append({'cuenta': contrapartida, 'debe': 0.0, 'haber': round(monto, 2)})
        if pago.estado == 'reembolso':  # el reembolso es el asiento inverso
            lineas = [{'cuenta': l['cuenta'], 'debe': l['haber'], 'haber': l['debe']} for l in lineas]
        for linea in lineas:
            linea['moneda'] = pago.moneda
        return lineas

    @api.model
    def _asiento_texto(self, lineas):
        if not lineas:
            return ''
        filas = ['%-70s %15s %15s' % ('Cuenta', 'Debe', 'Haber')]
        for l in lineas:
            filas.append('%-70s %15.2f %15.2f' % (l['cuenta'], l['debe'], l['haber']))
        filas.append('%-70s %15.2f %15.2f' % ('TOTAL ' + lineas[0]['moneda'],
                                              sum(l['debe'] for l in lineas), sum(l['haber'] for l in lineas)))
        return '\n'.join(filas)

    @api.model
    def _registrar(self, base, resultado, mensaje, codigo, extra=None):
        respuesta = {'resultado': resultado, 'mensaje': mensaje}
        if base.get('transaccion'):
            respuesta['transaccion'] = base['transaccion']
        respuesta.update(extra or {})
        self.create(dict(base, resultado=resultado, mensaje=mensaje,
                         respuesta=json.dumps(respuesta, ensure_ascii=False, indent=2)))
        _logger.info('Aviso de pago %s: %s - %s', base.get('transaccion'), resultado, mensaje)
        return respuesta, codigo
