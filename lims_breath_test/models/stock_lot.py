from odoo import models, fields, api

class StockLot(models.Model):
    _inherit = 'stock.lot'

    # FIXED: The second argument must match the field name in breath.test.session ('lot_id')
    breath_test_ids = fields.One2many('breath.test.session', 'lot_id', string='Breath Tests')
    breath_test_count = fields.Integer(compute='_compute_breath_test_count', string='Breath Tests Count')

    @api.depends('breath_test_ids')
    def _compute_breath_test_count(self):
        for lot in self:
            lot.breath_test_count = len(lot.breath_test_ids)

    def action_view_breath_tests(self):
        self.ensure_one()
        action = self.env.ref('lims_breath_test.action_breath_test_session').read()[0]
        # FIXED: Domain must search on 'lot_id'
        action['domain'] = [('lot_id', '=', self.id)]
        # FIXED: Context default must be 'default_lot_id'
        action['context'] = {'default_lot_id': self.id}
        return action