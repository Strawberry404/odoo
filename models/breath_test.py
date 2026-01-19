# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)


class BreathTestSession(models.Model):
    _name = 'breath.test.session'
    _description = 'Breath Test Session'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'test_date desc, id desc'

    name = fields.Char(
        string='Test Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        tracking=True
    )
    
    patient_id = fields.Many2one(
        'res.partner',
        string='Patient',
        required=True,
        tracking=True,
        domain=[('is_company', '=', False)]
    )
    
    kit_id = fields.Many2one(
        'stock.lot',
        string='Test Kit Serial Number',
        required=True,
        tracking=True,
        help="Scan the barcode on the physical test kit box"
    )
    
    substrate = fields.Selection([
        ('glucose', 'Glucose'),
        ('lactulose', 'Lactulose'),
        ('fructose', 'Fructose'),
        ('sorbitol', 'Sorbitol'),
    ], string='Substrate', required=True, tracking=True)
    
    test_date = fields.Date(
        string='Test Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('received', 'Sample Received'),
        ('analyzing', 'Analyzing'),
        ('validated', 'Validated'),
    ], string='Status', default='draft', required=True, tracking=True)
    
    measurement_ids = fields.One2many(
        'breath.test.line',
        'session_id',
        string='Gas Measurements'
    )
    
    diagnosis = fields.Text(
        string='Diagnosis',
        compute='_compute_diagnosis',
        store=True,
        readonly=False,
        tracking=True,
        help="Automated interpretation based on North American Consensus"
    )
    
    notes = fields.Text(string='Additional Notes')
    
    baseline_h2 = fields.Integer(
        string='Baseline H2 (ppm)',
        compute='_compute_baseline',
        store=True
    )
    
    baseline_ch4 = fields.Integer(
        string='Baseline CH4 (ppm)',
        compute='_compute_baseline',
        store=True
    )
    
    max_h2 = fields.Integer(
        string='Max H2 (ppm)',
        compute='_compute_max_values',
        store=True
    )
    
    max_ch4 = fields.Integer(
        string='Max CH4 (ppm)',
        compute='_compute_max_values',
        store=True
    )
    
    h2_rise = fields.Integer(
        string='H2 Rise from Baseline',
        compute='_compute_max_values',
        store=True
    )
    
    validator_id = fields.Many2one(
        'res.users',
        string='Validated By',
        readonly=True,
        tracking=True
    )
    
    validation_date = fields.Datetime(
        string='Validation Date',
        readonly=True,
        tracking=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('breath.test.session') or _('New')
        return super(BreathTestSession, self).create(vals_list)

    # ------------------------------------------------------------------
    # CONSTRAINTS & COMPUTES (UNCHANGED)
    # ------------------------------------------------------------------
    @api.constrains('kit_id')
    def _check_kit_already_used(self):
        for record in self:
            if record.kit_id:
                existing = self.search([
                    ('kit_id', '=', record.kit_id.id),
                    ('id', '!=', record.id)
                ], limit=1)
                if existing:
                    raise ValidationError(
                        _('This test kit (Lot: %s) has already been used for test %s. '
                          'Please use a different kit.') % (record.kit_id.name, existing.name)
                    )

    @api.depends('measurement_ids.time_point', 'measurement_ids.h2_ppm', 'measurement_ids.ch4_ppm')
    def _compute_baseline(self):
        for record in self:
            baseline = record.measurement_ids.filtered(lambda l: l.time_point == 0)[:1]
            record.baseline_h2 = baseline.h2_ppm if baseline else 0
            record.baseline_ch4 = baseline.ch4_ppm if baseline else 0

    @api.depends('measurement_ids.h2_ppm', 'measurement_ids.ch4_ppm', 'baseline_h2')
    def _compute_max_values(self):
        for record in self:
            if record.measurement_ids:
                record.max_h2 = max(record.measurement_ids.mapped('h2_ppm') or [0])
                record.max_ch4 = max(record.measurement_ids.mapped('ch4_ppm') or [0])
                record.h2_rise = record.max_h2 - record.baseline_h2
            else:
                record.max_h2 = 0
                record.max_ch4 = 0
                record.h2_rise = 0

    @api.depends('measurement_ids', 'baseline_h2', 'baseline_ch4', 'max_h2', 'max_ch4', 'h2_rise')
    def _compute_diagnosis(self):
        for record in self:
            if not record.measurement_ids:
                record.diagnosis = "No measurements recorded yet."
                continue
            early_measurements = record.measurement_ids.filtered(lambda l: l.time_point <= 90)
            has_imo = any(m.ch4_ppm >= 10 for m in record.measurement_ids)
            has_sibo_h2 = record.h2_rise >= 20 and any(
                m.h2_ppm >= record.baseline_h2 + 20 for m in early_measurements
            )
            diagnosis_parts = []
            if has_sibo_h2 and has_imo:
                diagnosis_parts.append("**POSITIVE for SIBO (Hydrogen-dominant) and IMO (Methane overgrowth)**")
            elif has_sibo_h2:
                diagnosis_parts.append("**POSITIVE for SIBO (Hydrogen-dominant)**")
            elif has_imo:
                diagnosis_parts.append("**POSITIVE for IMO (Intestinal Methanogen Overgrowth)**")
            else:
                diagnosis_parts.append("**NEGATIVE for SIBO and IMO**")
            record.diagnosis = "\n".join(diagnosis_parts)

    def action_receive_sample(self):
        self.write({'state': 'received'})
        self.message_post(body=_("Sample received and logged into system."))

    def action_start_analysis(self):
        self.write({'state': 'analyzing'})
        self.message_post(body=_("Analysis started."))

    def action_validate(self):
        if not self.measurement_ids:
            raise UserError(_("Cannot validate a test with no measurements."))
        
        self.write({
            'state': 'validated',
            'validator_id': self.env.user.id,
            'validation_date': fields.Datetime.now()
        })
        self.message_post(body=_("Test validated by %s") % self.env.user.name)

    def action_reset_to_draft(self):
        self.write({'state': 'draft'})
        self.message_post(body=_("Reset to draft."))

    def action_view_chart(self):
        """Open the graph view for this session's measurements"""
        return {
            'name': _('Gas Measurements Chart'),
            'type': 'ir.actions.act_window',
            'res_model': 'breath.test.line',
            'view_mode': 'graph,list',
            'domain': [('session_id', '=', self.id)],
            'context': {'default_session_id': self.id}
        }


class BreathTestLine(models.Model):
    _name = 'breath.test.line'
    _description = 'Breath Test Gas Measurement'
    _order = 'session_id, time_point'

    session_id = fields.Many2one(
        'breath.test.session',
        string='Test Session',
        required=True,
        ondelete='cascade'
    )
    time_point = fields.Integer(string='Time (minutes)', required=True)
    h2_ppm = fields.Integer(string='H2 (ppm)', default=0)
    ch4_ppm = fields.Integer(string='CH4 (ppm)', default=0)
    co2_ppm = fields.Integer(string='CO2 (ppm)')
    symptom_severity = fields.Integer(string='Symptom Severity', default=0)
    notes = fields.Char(string='Notes')
