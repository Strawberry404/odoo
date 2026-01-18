{
    'name': 'Breath Test LIMS',
    'version': '1.0',
    'summary': 'Manage medical breath tests (SIBO, Intolerance) lifecycle.',
    'description': """
        This module extends Odoo to manage the lifecycle of medical breath tests.
        It tracks kits, records gas measurements, visualizes data, and provides automated diagnosis.
    """,
    'author': 'Fatima Ezzahrae Taouil',
    'category': 'Medical',
    'depends': ['base', 'stock', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'views/breath_test_views.xml',
        'views/stock_lot_views.xml',
        'reports/report_breath_test.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
