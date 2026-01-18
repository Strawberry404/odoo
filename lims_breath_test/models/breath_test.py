from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class BreathTestSession(models.Model):
    _name = 'breath.test.session'
    _description = 'Breath Test Session'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'test_date desc, id desc'

    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default=lambda self: _('New'))
    patient_id = fields.Many2one('res.partner', string='Patient', required=True, tracking=True)
    
    lot_id = fields.Many2one('stock.lot', string='Kit Serial Number', domain="[('product_id.tracking', '=', 'serial')]", tracking=True)
    
    substrate = fields.Selection([
        ('glucose', 'Glucose'),
        ('lactulose', 'Lactulose'),
        ('fructose', 'Fructose'),
        ('sorbitol', 'Sorbitol')
    ], string='Substrate', required=True, tracking=True)
    
    test_date = fields.Date(string='Test Date', default=fields.Date.context_today, tracking=True)
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('received', 'Received'),
        ('analyzing', 'Analyzing'),
        ('validated', 'Validated')
    ], string='Status', default='draft', tracking=True, group_expand='_expand_states')
    
    diagnosis = fields.Text(string='Diagnosis', tracking=True)
    measurement_ids = fields.One2many('breath.test.line', 'session_id', string='Measurements')

    # Signature
    signature = fields.Binary(string="Signature", copy=False, attachment=True)
    signed_by = fields.Many2one('res.users', string="Signed By", copy=False, readonly=True)
    date_signed = fields.Datetime(string="Date Signed", copy=False, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('breath.test.session') or _('New')
        return super(BreathTestSession, self).create(vals_list)

    def _expand_states(self, states, domain, order):
        return [key for key, val in type(self).state.selection]

    def action_received(self):
        self.state = 'received'

    def action_analyze(self):
        self.ensure_one()
        self._compute_diagnosis()
        self.state = 'analyzing'
    
    def action_validate(self):
        if not self.signature:
            raise ValidationError(_("You must sign the report before validating."))
        self.signed_by = self.env.user
        self.date_signed = fields.Datetime.now()
        self.state = 'validated'

    def action_reset_draft(self):
        self.state = 'draft'

    def _compute_diagnosis(self):
        """
        Automated interpretation logic:
        - SIBO (Hydrogen): Rise of >= 20 ppm from baseline within 90 min.
        - IMO (Methane): Any value >= 10 ppm at any time point.
        """
        for session in self:
            # We sort lines by time to ensure 0 is first
            lines = session.measurement_ids.sorted(key=lambda l: l.time_point)
            if not lines:
                session.diagnosis = _("No measurements found.")
                continue

            diagnosis_parts = []
            
            # Get baseline (time 0)
            baseline_h2 = lines[0].h2_ppm if lines[0].time_point == 0 else 0
            
            # Check SIBO (H2)
            sibo_positive = False
            for line in lines:
                if line.time_point <= 90:
                    if (line.h2_ppm - baseline_h2) >= 20:
                        sibo_positive = True
                        break
            
            if sibo_positive:
                diagnosis_parts.append(_("Positive for SIBO (Hydrogen rise >= 20ppm within 90min)."))
            else:
                 diagnosis_parts.append(_("Negative for SIBO."))

            # Check IMO (methane)
            imo_positive = False
            for line in lines:
                if line.ch4_ppm >= 10:
                    imo_positive = True
                    break
            
            if imo_positive:
                diagnosis_parts.append(_("Positive for IMO (Methane >= 10ppm detected)."))
            else:
                diagnosis_parts.append(_("Negative for IMO."))

            session.diagnosis = "\n".join(diagnosis_parts)

    @api.constrains('lot_id')
    def _check_kit_unused(self):
        for session in self:
            if session.lot_id:
                # Check if this kit is used in another session
                duplicate = self.search([('lot_id', '=', session.lot_id.id), ('id', '!=', session.id)])
                if duplicate:
                    raise ValidationError(_("This kit (Serial Number: %s) has already been used in session %s.") % (session.lot_id.name, duplicate.name))

class BreathTestLine(models.Model):
    _name = 'breath.test.line'
    _description = 'Breath Test Measurement'
    _order = 'time_point'

    session_id = fields.Many2one('breath.test.session', string='Session', required=True, ondelete='cascade')
    time_point = fields.Integer(string='Time (min)', required=True)
    h2_ppm = fields.Integer(string='H2 (ppm)', required=True)
    ch4_ppm = fields.Integer(string='CH4 (ppm)', required=True)
    co2_ppm = fields.Integer(string='CO2 (ppm)')
    symptom_severity = fields.Integer(string='Symptom Severity (0-10)')

    @api.constrains('session_id', 'time_point')
    def _check_unique_points(self):
        for line in self:
            duplicate = self.search([
                ('session_id', '=', line.session_id.id),
                ('time_point', '=', line.time_point),
                ('id', '!=', line.id)
            ])
            if duplicate:
                raise ValidationError(_('Measurement for this time point already exists!'))

    @api.constrains('symptom_severity')
    def _check_severity(self):
        for line in self:
            if line.symptom_severity < 0 or line.symptom_severity > 10:
                raise ValidationError(_("Symptom severity must be between 0 and 10."))