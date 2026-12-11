import base64

from odoo import api, fields, models

from ..lib import conciliador
from .factura import ESTADOS

# Orden y color de cada estado en el dashboard
COLORES_ESTADO = {
    conciliador.PAGADA: '#28a745',
    conciliador.PARCIAL: '#f0ad4e',
    conciliador.PENDIENTE: '#adb5bd',
    conciliador.EXCESO: '#6f42c1',
    conciliador.OBSERVADA: '#dc3545',
}


class SudcorpCarga(models.Model):
    """Historial: cada vez que se suben facturas.csv y pagos.csv queda un registro
    con los archivos originales, el resultado.csv y una foto (snapshot) de cómo
    quedó cada factura en ese momento, para poder consultarlo en el futuro."""
    _name = 'sudcorp.carga'
    _description = 'Carga de archivos (historial)'
    _order = 'id desc'

    name = fields.Char('Carga', readonly=True, default='Nueva')
    fecha = fields.Datetime(default=fields.Datetime.now, readonly=True)
    usuario_id = fields.Many2one('res.users', 'Subido por', default=lambda self: self.env.user, readonly=True)

    archivo_facturas = fields.Binary('facturas.csv', attachment=True, readonly=True)
    nombre_facturas = fields.Char(readonly=True)
    archivo_pagos = fields.Binary('pagos.csv', attachment=True, readonly=True)
    nombre_pagos = fields.Char(readonly=True)
    resultado_csv = fields.Binary('resultado.csv', attachment=True, readonly=True)
    nombre_resultado = fields.Char(default='resultado.csv', readonly=True)
    avisos = fields.Text('Avisos de lectura', readonly=True)

    num_facturas = fields.Integer('Facturas', readonly=True)
    num_pagos = fields.Integer('Pagos', readonly=True)
    num_pagadas = fields.Integer('Pagadas', readonly=True)
    num_parcial = fields.Integer('Pago parcial', readonly=True)
    num_pendiente = fields.Integer('Pendientes', readonly=True)
    num_exceso = fields.Integer('Pago en exceso', readonly=True)
    num_observada = fields.Integer('Observadas', readonly=True)
    num_sin_factura = fields.Integer('Pagos sin factura', readonly=True)

    linea_ids = fields.One2many('sudcorp.carga.linea', 'carga_id', 'Resultado por factura', readonly=True)
    total_ids = fields.One2many('sudcorp.carga.total', 'carga_id', 'Totales por moneda', readonly=True)

    @api.model
    def crear_desde_resultado(self, resultado, archivos, avisos, num_pagos):
        """Guarda una carga con la foto del resultado de conciliador.conciliar()."""
        conteo = {estado: 0 for estado in COLORES_ESTADO}
        for f in resultado['facturas']:
            conteo[f['estado']] += 1

        lineas = [(0, 0, {
            'tipo': 'factura', 'referencia': f['factura'], 'empresa': f['empresa'], 'cliente': f['cliente'],
            'moneda': f['moneda'], 'monto': f['monto'] or 0.0, 'cobrado_neto': f['neto'],
            'comisiones': f['comisiones'], 'saldo': f['saldo'], 'estado': f['estado'],
            'motivo': '\n'.join(f['motivos'] + f['detalle']), 'transacciones': '\n'.join(f['transacciones']),
        }) for f in resultado['facturas']]
        lineas += [(0, 0, {
            'tipo': 'sin_factura', 'referencia': p['referencia'], 'moneda': p['moneda'],
            'cobrado_neto': conciliador.efecto_pago(p), 'comisiones': p['comision'],
            'estado_pago': p['estado'], 'transacciones': p['transaccion'],
            'motivo': 'No existe la factura %s' % p['referencia'],
        }) for p in resultado['sin_factura']]

        numero = self.search_count([]) + 1
        return self.create({
            'name': 'CARGA/%04d' % numero,
            'archivo_facturas': base64.b64encode(archivos['facturas']),
            'nombre_facturas': archivos.get('nombre_facturas') or 'facturas.csv',
            'archivo_pagos': base64.b64encode(archivos['pagos']),
            'nombre_pagos': archivos.get('nombre_pagos') or 'pagos.csv',
            'resultado_csv': base64.b64encode(conciliador.resultado_a_csv(resultado).encode('utf-8')),
            'avisos': '\n'.join(avisos) or 'Sin observaciones en la lectura.',
            'num_facturas': len(resultado['facturas']),
            'num_pagos': num_pagos,
            'num_pagadas': conteo[conciliador.PAGADA],
            'num_parcial': conteo[conciliador.PARCIAL],
            'num_pendiente': conteo[conciliador.PENDIENTE],
            'num_exceso': conteo[conciliador.EXCESO],
            'num_observada': conteo[conciliador.OBSERVADA],
            'num_sin_factura': len(resultado['sin_factura']),
            'linea_ids': lineas,
            'total_ids': [(0, 0, t) for t in resultado['totales']],
        })

    def action_ver_dashboard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.client',
            'tag': 'sudcorp_dashboard',
            'name': 'Dashboard %s' % self.name,
            'params': {'carga_id': self.id},
        }

    # ------------------------------------------------------------------
    # Datos para el dashboard (los pide el componente JS con orm.call)
    # ------------------------------------------------------------------

    @api.model
    def get_dashboard(self, carga_id=False):
        """Devuelve todo lo que dibuja el dashboard.

        - Con carga_id: la foto guardada de esa carga (historial).
        - Sin carga_id: el estado ACTUAL (incluye los pagos que llegaron por aviso).
        """
        if carga_id:
            carga = self.browse(carga_id).exists()
            facturas = [{
                'factura': l.referencia, 'empresa': l.empresa, 'cliente': l.cliente, 'moneda': l.moneda,
                'monto': l.monto, 'cobrado_neto': l.cobrado_neto, 'comisiones': l.comisiones,
                'saldo': l.saldo, 'estado': l.estado, 'motivo': l.motivo or '',
            } for l in carga.linea_ids.filtered(lambda l: l.tipo == 'factura')]
            sin_factura = [{
                'transaccion': l.transacciones, 'referencia': l.referencia, 'moneda': l.moneda,
                'monto': l.cobrado_neto, 'estado': l.estado_pago,
            } for l in carga.linea_ids.filtered(lambda l: l.tipo == 'sin_factura')]
            totales = carga.total_ids.read(['moneda', 'cobrado', 'cobrado_aplicado', 'comisiones', 'saldo_pendiente'])
            cabecera = {
                'modo': 'carga', 'carga_id': carga.id, 'titulo': carga.name,
                'fecha': self._hora_local(carga.fecha),
                'usuario': carga.usuario_id.name, 'archivos': '%s + %s' % (carga.nombre_facturas, carga.nombre_pagos),
                'avisos_lectura': carga.avisos or '',
            }
            ultimos_avisos = []
        else:
            Factura = self.env['sudcorp.factura']
            Factura.recalcular()
            facturas = [{
                'factura': f.name, 'empresa': f.empresa, 'cliente': f.cliente, 'moneda': f.moneda,
                'monto': f.monto, 'cobrado_neto': f.cobrado_neto, 'comisiones': f.comisiones,
                'saldo': f.saldo, 'estado': f.estado, 'motivo': f.motivo or '',
            } for f in Factura.search([], order='id')]
            sin_factura = [{
                'transaccion': p.name, 'referencia': p.referencia, 'moneda': p.moneda,
                'monto': p.monto, 'estado': p.estado,
            } for p in self.env['sudcorp.pago'].search([('factura_id', '=', False)])]
            totales = self.env['sudcorp.total'].search([]).read(
                ['moneda', 'cobrado', 'cobrado_aplicado', 'comisiones', 'saldo_pendiente'])
            ultima = self.search([], limit=1)
            cabecera = {
                'modo': 'actual', 'carga_id': False, 'titulo': 'Estado actual',
                'fecha': self._hora_local(fields.Datetime.now()),
                'usuario': self.env.user.name,
                'archivos': ('Última carga: %s' % ultima.name) if ultima else 'Sin cargas todavía',
                'avisos_lectura': '',
            }
            ultimos_avisos = self.env['sudcorp.aviso'].search([], limit=8).read(
                ['recibido', 'transaccion', 'resultado', 'mensaje'])

        return dict(
            cabecera,
            **self._agregados(facturas, totales),
            facturas=facturas,
            sin_factura=sin_factura,
            totales=totales,
            ultimos_avisos=[dict(a, recibido=self._hora_local(a['recibido'])) for a in ultimos_avisos],
            historial=[dict(h, fecha=self._hora_local(h['fecha'])) for h in self.search([], limit=10).read(
                ['name', 'fecha', 'num_facturas', 'num_pagadas', 'num_observada', 'num_sin_factura'])],
        )

    def _hora_local(self, fecha):
        """Las fechas se guardan en UTC; se muestran en la zona horaria del usuario."""
        return fields.Datetime.to_string(fields.Datetime.context_timestamp(self, fecha)) if fecha else ''

    @api.model
    def _agregados(self, facturas, totales):
        """Cuenta por estado, estados por empresa y % cobrado por moneda (para los gráficos)."""
        estados = [e for e, _ in ESTADOS]
        conteo = {e: 0 for e in estados}
        por_empresa = {}
        facturado = {}
        for f in facturas:
            conteo[f['estado']] = conteo.get(f['estado'], 0) + 1
            empresa = por_empresa.setdefault(f['empresa'] or 'Sin empresa', {e: 0 for e in estados})
            empresa[f['estado']] += 1
            facturado[f['moneda']] = facturado.get(f['moneda'], 0.0) + (f['monto'] or 0.0)
        monedas = []
        for t in totales:
            total_facturado = facturado.get(t['moneda'], 0.0)
            monedas.append(dict(t, facturado=total_facturado, porcentaje=round(
                100.0 * t['cobrado_aplicado'] / total_facturado, 1) if total_facturado else 0.0))
        return {
            'estados': [{'estado': e, 'cantidad': conteo[e], 'color': COLORES_ESTADO[e]} for e in estados],
            'empresas': [{'empresa': k, 'conteo': v} for k, v in sorted(por_empresa.items())],
            'monedas': monedas,
            'kpis': {
                'facturas': len(facturas),
                'pagadas': conteo[conciliador.PAGADA],
                'pendientes': conteo[conciliador.PENDIENTE] + conteo[conciliador.PARCIAL],
                'alertas': conteo[conciliador.OBSERVADA] + conteo[conciliador.EXCESO],
            },
        }


class SudcorpCargaLinea(models.Model):
    _name = 'sudcorp.carga.linea'
    _description = 'Foto del resultado de una carga'
    _order = 'carga_id, tipo, id'

    carga_id = fields.Many2one('sudcorp.carga', required=True, ondelete='cascade', index=True)
    tipo = fields.Selection([('factura', 'Factura'), ('sin_factura', 'Pago sin factura')], required=True)
    referencia = fields.Char()
    empresa = fields.Char()
    cliente = fields.Char()
    moneda = fields.Char()
    monto = fields.Float(digits=(16, 2))
    cobrado_neto = fields.Float('Cobrado neto', digits=(16, 2))
    comisiones = fields.Float(digits=(16, 2))
    saldo = fields.Float('Saldo pendiente', digits=(16, 2))
    estado = fields.Selection(ESTADOS)
    estado_pago = fields.Char('Estado del pago')
    motivo = fields.Text()
    transacciones = fields.Text()


class SudcorpCargaTotal(models.Model):
    _name = 'sudcorp.carga.total'
    _description = 'Totales por moneda de una carga'
    _order = 'moneda'

    carga_id = fields.Many2one('sudcorp.carga', required=True, ondelete='cascade', index=True)
    moneda = fields.Char()
    cobrado = fields.Float('Total cobrado', digits=(16, 2))
    cobrado_aplicado = fields.Float('Cobrado aplicado', digits=(16, 2))
    comisiones = fields.Float(digits=(16, 2))
    saldo_pendiente = fields.Float('Saldo pendiente', digits=(16, 2))
