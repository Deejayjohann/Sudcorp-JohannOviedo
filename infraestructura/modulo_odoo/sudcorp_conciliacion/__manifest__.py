{
    'name': 'Sudcorp - Conciliación de cobros',
    'version': '19.0.1.0.0',
    'summary': 'Concilia cobros de la pasarela con facturas y recibe avisos de pago firmados (HMAC)',
    'category': 'Accounting',
    'author': 'Sudcorp',
    'license': 'LGPL-3',
    'depends': ['base', 'web'],
    'data': [
        'security/ir.model.access.csv',
        'views/factura_views.xml',
        'views/pago_views.xml',
        'views/aviso_views.xml',
        'wizard/importar_views.xml',
        'views/carga_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sudcorp_conciliacion/static/src/dashboard/*',
        ],
    },
    'installable': True,
    'application': True,
}
