import base64

from odoo import fields, models
from odoo.exceptions import UserError

from ..lib import conciliador


class SudcorpImportar(models.TransientModel):
    _name = 'sudcorp.importar'
    _description = 'Cargar facturas.csv y pagos.csv'

    archivo_facturas = fields.Binary('facturas.csv', required=True)
    nombre_facturas = fields.Char()
    archivo_pagos = fields.Binary('pagos.csv', required=True)
    nombre_pagos = fields.Char()
    avisos = fields.Text('Avisos de lectura', readonly=True)
    resultado = fields.Binary('resultado.csv', readonly=True)
    nombre_resultado = fields.Char(default='resultado.csv')
    procesado = fields.Boolean()

    def action_procesar(self):
        """Reemplaza las facturas y los pagos del archivo anterior por los nuevos,
        concilia y deja resultado.csv listo para descargar.

        Los pagos que llegaron por aviso (webhook) se conservan.
        """
        self.ensure_one()
        filas_f, err_f = conciliador.leer_csv(base64.b64decode(self.archivo_facturas), conciliador.COLUMNAS_FACTURAS)
        filas_p, err_p = conciliador.leer_csv(base64.b64decode(self.archivo_pagos), conciliador.COLUMNAS_PAGOS)
        if not filas_f:
            raise UserError('No se pudo leer facturas.csv: %s' % '; '.join(err_f))
        facturas, err_f2 = conciliador.preparar_facturas(filas_f)
        pagos, avisos_p = conciliador.preparar_pagos(filas_p)

        Factura = self.env['sudcorp.factura']
        Pago = self.env['sudcorp.pago']
        Pago.search([('origen', '=', 'csv')]).unlink()
        Factura.search([]).unlink()

        Factura.create([{
            'name': f['factura'], 'empresa': f['empresa'], 'pais': f['pais'], 'cliente': f['cliente'],
            'moneda': f['moneda'], 'monto': f['monto'] or 0.0,
            'fecha_emision': f['fecha_emision'] if f['fecha_emision'] and len(f['fecha_emision']) == 10 else False,
            'motivo_importacion': '\n'.join(f['motivos']),
        } for f in facturas.values()])

        ya_por_aviso = set(Pago.search([('origen', '=', 'aviso')]).mapped('name'))
        nuevos = []
        for p in pagos:
            if p['transaccion'] in ya_por_aviso:
                avisos_p.append('%s ya había llegado por aviso: se cuenta una sola vez' % p['transaccion'])
                continue
            nuevos.append({
                'name': p['transaccion'], 'fecha': p['fecha'] if p['fecha'] and len(p['fecha']) == 10 else False,
                'referencia': p['referencia'], 'referencia_original': p['referencia_original'],
                'moneda': p['moneda'], 'monto': p['monto'], 'estado': p['estado'],
                'comision': p['comision'], 'nota': p['nota'], 'origen': 'csv',
            })
        Pago.create(nuevos)

        resultado = Factura.recalcular()
        avisos = ['facturas.csv: ' + e for e in err_f + err_f2] + ['pagos.csv: ' + e for e in err_p + avisos_p]

        # Registro en el historial (archivos + resultado + foto de cada factura)
        carga = self.env['sudcorp.carga'].crear_desde_resultado(
            resultado,
            {'facturas': base64.b64decode(self.archivo_facturas), 'nombre_facturas': self.nombre_facturas,
             'pagos': base64.b64decode(self.archivo_pagos), 'nombre_pagos': self.nombre_pagos},
            avisos, num_pagos=len(filas_p))
        self.write({
            'avisos': carga.avisos,
            'resultado': carga.resultado_csv,
            'procesado': True,
        })
        # Al terminar se abre directamente el dashboard de esta carga
        return carga.action_ver_dashboard()

    def action_ver_facturas(self):
        return self.env['ir.actions.act_window']._for_xml_id('sudcorp_conciliacion.action_factura')
