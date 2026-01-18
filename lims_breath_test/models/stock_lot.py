# -*- coding: utf-8 -*-
from odoo import models, fields, api


class StockLot(models.Model):
    _inherit = 'stock.lot'

    breath_test_count = fields.Integer(
        string='Breath Tests',
        compute='_compute_breath_test_count'
    )
    
    breath_test_ids = fields.One2many(
        'breath.test.session',
        'kit_id',
        string='Related Breath Tests'
    )

    def _compute_breath_test_count(self):
        for lot in self:
            lot.breath_test_count = len(lot.breath_test_ids)

    def action_view_breath_tests(self):
        """Smart button to view breath tests associated with this lot"""
        self.ensure_one()
        return {
            'name': 'Breath Test Results',
            'type': 'ir.actions.act_window',
            'res_model': 'breath.test.session',
            'view_mode': 'list,form',
            'domain': [('kit_id', '=', self.id)],
            'context': {'default_kit_id': self.id}
        }