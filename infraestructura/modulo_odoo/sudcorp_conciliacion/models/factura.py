from odoo import api, fields, models

from ..lib import conciliador

ESTADOS = [
    (conciliador.PAGADA, 'Pagada'),
    (conciliador.PARCIAL, 'Pago parcial'),
    (conciliador.PENDIENTE, 'Pendiente'),
    (conciliador.EXCESO, 'Pago en exceso'),
    (conciliador.OBSERVADA, 'Observada'),
]


class SudcorpFactura(models.Model):
    _name = 'sudcorp.factura'
    _description = 'Factura de empresa del grupo'
    _order = 'moneda, name'

    name = fields.Char('Factura', required=True, index=True)
    empresa = fields.Char()
    pais = fields.Char('País')
    cliente = fields.Char()
    moneda = fields.Char(required=True)
    monto = fields.Float(digits=(16, 2))
    fecha_emision = fields.Date('Fecha de emisión')
    # Problemas detectados al importar (factura repetida, monto inválido...)
    motivo_importacion = fields.Text('Problemas en el archivo')

    # Resultado de la conciliación (lo escribe recalcular())
    cobrado_neto = fields.Float('Cobrado neto', digits=(16, 2), readonly=True)
    comisiones = fields.Float(digits=(16, 2), readonly=True)
    saldo = fields.Float('Saldo pendiente', digits=(16, 2), readonly=True)
    estado = fields.Selection(ESTADOS, default=conciliador.PENDIENTE, readonly=True, index=True)
    motivo = fields.Text('Motivo / detalle', readonly=True)
    transacciones = fields.Text(readonly=True)
    pago_ids = fields.One2many('sudcorp.pago', 'factura_id', 'Pagos')

    _name_uniq = models.Constraint('UNIQUE(name)', 'La factura ya existe.')

    @api.model
    def recalcular(self):
        """Vuelve a conciliar TODAS las facturas con TODOS los pagos guardados.

        La lógica vive en lib/conciliador.py (la misma que usa la línea de
        comandos), aquí solo se pasan los registros de la base a dict y se
        escriben los resultados de vuelta.
        """
        facturas = self.search([], order='id')
        pagos = self.env['sudcorp.pago'].search([], order='fecha, id')

        datos_facturas = {
            f.name: {
                'factura': f.name, 'empresa': f.empresa, 'pais': f.pais, 'cliente': f.cliente,
                'moneda': f.moneda, 'monto': f.monto, 'fecha_emision': f.fecha_emision,
                'motivos': [m for m in (f.motivo_importacion or '').split('\n') if m],
            } for f in facturas
        }
        datos_pagos = [p._como_dict() for p in pagos]
        resultado = conciliador.conciliar(datos_facturas, datos_pagos)

        por_numero = {f.name: f for f in facturas}
        for r in resultado['facturas']:
            por_numero[r['factura']].write({
                'cobrado_neto': r['neto'],
                'comisiones': r['comisiones'],
                'saldo': r['saldo'],
                'estado': r['estado'],
                'motivo': '\n'.join(r['motivos'] + r['detalle']),
                'transacciones': '\n'.join(r['transacciones']),
            })

        no_aplicados = {p['transaccion'] for p in resultado['no_aplicados']}
        for p in pagos:
            factura = por_numero.get(p.referencia)
            p.write({
                'factura_id': factura.id if factura else False,
                'aplicado': bool(factura) and p.estado in ('aprobado', 'reembolso') and p.name not in no_aplicados,
            })

        # Los totales solo los escribe el sistema (los usuarios solo leen): sudo()
        Total = self.env['sudcorp.total'].sudo()
        Total.search([]).unlink()
        Total.create(resultado['totales'])
        return resultado

    @api.model
    def resultado_csv(self):
        """Texto de resultado.csv con el estado actual de la base."""
        return conciliador.resultado_a_csv(self.recalcular())


class SudcorpTotal(models.Model):
    _name = 'sudcorp.total'
    _description = 'Totales por moneda'
    _order = 'moneda'

    moneda = fields.Char(required=True)
    cobrado = fields.Float('Total cobrado', digits=(16, 2))
    cobrado_aplicado = fields.Float('Cobrado aplicado a facturas', digits=(16, 2))
    comisiones = fields.Float('Total comisiones', digits=(16, 2))
    saldo_pendiente = fields.Float('Saldo pendiente por cobrar', digits=(16, 2))
