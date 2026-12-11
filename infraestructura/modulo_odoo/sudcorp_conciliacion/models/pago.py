from odoo import fields, models


class SudcorpPago(models.Model):
    _name = 'sudcorp.pago'
    _description = 'Cobro de la pasarela de pagos'
    _order = 'fecha desc, name'

    name = fields.Char('Transacción', required=True, index=True)
    fecha = fields.Date()
    referencia = fields.Char('Referencia (normalizada)', index=True)
    referencia_original = fields.Char('Referencia original')
    moneda = fields.Char()
    monto = fields.Float(digits=(16, 2))
    estado = fields.Char()
    comision = fields.Float('Comisión', digits=(16, 2))
    nota = fields.Char()
    origen = fields.Selection([('csv', 'Archivo pagos.csv'), ('aviso', 'Aviso (webhook)')], required=True)
    factura_id = fields.Many2one('sudcorp.factura', 'Factura', ondelete='set null', readonly=True)
    aplicado = fields.Boolean('Aplicado a la factura', readonly=True)

    # Garantía en la base de datos: una transacción no puede existir dos veces,
    # aunque lleguen dos avisos iguales al mismo tiempo o se reinicie la app.
    _transaccion_uniq = models.Constraint('UNIQUE(name)', 'La transacción ya fue procesada.')

    def _como_dict(self):
        """Registro -> dict con el formato que espera lib/conciliador.py."""
        self.ensure_one()
        return {
            'transaccion': self.name,
            'fecha': self.fecha,
            'referencia_original': self.referencia_original or '',
            'referencia': self.referencia or '',
            'moneda': self.moneda or '',
            'monto': self.monto,
            'estado': self.estado or '',
            'comision': self.comision,
            'nota': self.nota or '',
        }
