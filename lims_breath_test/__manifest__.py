# -*- coding: utf-8 -*-
{
    'name': 'Breath Test LIMS',
    'version': '1.0',
    'category': 'Healthcare/Laboratory',
    'summary': 'Manage breath test lifecycle (SIBO, Intolerance) with gas measurements and automated diagnosis',
    'author': 'Fatima Ezzahrae Taouil',
    'depends': ['base', 'mail', 'stock', 'web'],
    'data': [
        'security/breath_test_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'views/breath_test_views.xml',
        'views/stock_lot_views.xml',
        'reports/report_breath_test.xml',
        'reports/report_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'lims_breath_test/static/src/js/breath_test_chart.js',
        ],
    },
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}