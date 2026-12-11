from odoo import http
from odoo.http import request


class SudcorpController(http.Controller):

    @http.route('/sudcorp/aviso', type='http', auth='public', methods=['POST'], csrf=False, save_session=False)
    def recibir_aviso(self, **kwargs):
        """Webhook de la pasarela.

        Se leen los bytes crudos del cuerpo (get_data) porque la firma se calcula
        sobre el texto exacto: si se volviera a serializar el JSON, cambiarían
        espacios o decimales (95.20 -> 95.2) y la firma ya no coincidiría.
        """
        cuerpo = request.httprequest.get_data()
        if not cuerpo and len(request.httprequest.form) == 1:
            # Si el cliente no envió "Content-Type: application/json" (p. ej. curl -d),
            # Odoo ya leyó el cuerpo como formulario y get_data() queda vacío. El JSON
            # (sin '=' ni '&') queda como única clave del formulario: se recupera de ahí.
            clave, valor = next(iter(request.httprequest.form.items()))
            if not valor:
                cuerpo = clave.encode('utf-8')
        firma = request.httprequest.headers.get('X-Firma', '')
        # auth='public' => el usuario es "público"; sudo() para poder escribir.
        respuesta, codigo = request.env['sudcorp.aviso'].sudo().procesar(cuerpo, firma)
        return request.make_json_response(respuesta, status=codigo)

    @http.route('/sudcorp/resultado.csv', type='http', auth='user', methods=['GET'])
    def descargar_resultado(self, **kwargs):
        """Descarga resultado.csv con la conciliación actual (incluye los avisos)."""
        contenido = request.env['sudcorp.factura'].resultado_csv()
        return request.make_response(contenido.encode('utf-8'), headers=[
            ('Content-Type', 'text/csv; charset=utf-8'),
            ('Content-Disposition', 'attachment; filename="resultado.csv"'),
        ])
