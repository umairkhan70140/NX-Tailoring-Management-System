/** @odoo-module **/

import { Component, onWillStart, useEffect } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { Dialog } from "@web/core/dialog/dialog";
import { useBus } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { FormController } from "@web/views/form/form_controller";
import { formView } from "@web/views/form/form_view";
import { missingRequiredFields, TailoringRequiredModel } from "./order_validation";

export class StitchingReadinessDialog extends Component {
    static template = "nx_tailoring_management.StitchingReadinessDialog";
    static components = { Dialog };
    static props = {
        title: { type: String, optional: true },
        message: { type: String },
        requirements: { type: Array },
        issues: { type: Array, optional: true },
        confirmLabel: { type: String, optional: true },
        confirmIcon: { type: String, optional: true },
        confirm: { type: Function, optional: true },
        close: { type: Function },
    };

    onConfirm() {
        if (this.props.confirm) {
            this.props.confirm();
        }
        this.props.close();
    }
}

export class TailoringOrderFormController extends FormController {
    static template = "nx_tailoring_management.OrderForm";

    get missingRequiredFields() {
        return missingRequiredFields(this.model.root);
    }

    async beforeExecuteActionButton(params) {
        const saved = await super.beforeExecuteActionButton(params);
        if (saved !== false && params.name === 'action_start_stitching') {
            const rootData = this.model.root.data;
            const measIssuesText = (rootData.measurement_summary_details || '').trim();
            const cutIssuesText = (rootData.cutting_summary_details || '').trim();

            const measPending = rootData.measurement_readiness === 'pending' || Boolean(measIssuesText);
            const cutPending = rootData.cutting_readiness === 'pending' || Boolean(cutIssuesText);

            const datePending = rootData.delivery_date === false;
            const lines = rootData.order_line_ids?.records || [];
            const tailorPending = lines.length > 0 && lines.some(l => l.data && l.data.tailor_id === false);

            if (measPending || cutPending || tailorPending || datePending) {
                const requirements = [
                    {
                        name: 'measurements',
                        label: _t('Customer Measurements'),
                        icon: 'fa-ruler',
                        status: measPending ? 'incomplete' : 'complete',
                    },
                    {
                        name: 'cutting',
                        label: _t('Cutting Operation'),
                        icon: 'fa-scissors',
                        status: cutPending ? 'pending' : 'complete',
                    },
                    {
                        name: 'tailor',
                        label: _t('Tailor Assignment'),
                        icon: 'fa-scissors',
                        status: tailorPending ? 'missing' : 'complete',
                    },
                    {
                        name: 'delivery_date',
                        label: _t('Delivery Date'),
                        icon: 'fa-calendar',
                        status: datePending ? 'missing' : 'complete',
                    },
                ];

                let title = _t('Order Not Ready for Stitching');
                let message = '';
                let confirmLabel = '';
                let confirmIcon = '';
                let confirmAction = null;
                let displayIssues = [];

                if (measPending) {
                    message = cutPending
                        ? _t('Customer measurements are incomplete and cutting is pending. Complete measurements and confirm cutting before stitching.')
                        : _t('Customer measurements are incomplete or not recorded. Please record all required garment measurements before starting stitching.');
                    confirmLabel = _t('Open Measurements');
                    confirmIcon = 'fa-sliders';
                    confirmAction = () => this.rootRef.el?.querySelector('.nav-link[name="suit_details_page"]')?.click();
                    if (measIssuesText) {
                        displayIssues.push(...measIssuesText.split('\n').filter(s => s.trim()));
                    }
                } else if (cutPending) {
                    message = _t('Cutting is still pending. Complete and confirm cutting before stitching.');
                    confirmLabel = _t('Open Cutting Details');
                    confirmIcon = 'fa-scissors';
                    confirmAction = () => this.rootRef.el?.querySelector('.nav-link[name="fabric_details_page"]')?.click();
                    if (cutIssuesText) {
                        displayIssues.push(...cutIssuesText.split('\n').filter(s => s.trim()));
                    } else {
                        displayIssues.push(_t('Please complete the cutting operation for all garment fabric components before starting stitching.'));
                    }
                } else if (datePending) {
                    title = _t('Delivery Date Required');
                    message = _t('Please confirm and set the delivery date before starting stitching.');
                    confirmLabel = _t('Set Delivery Date');
                    confirmIcon = 'fa-calendar';
                    confirmAction = () => this.rootRef.el?.querySelector('.nx_schedule_dates [name="delivery_date"] input')?.focus();
                    displayIssues.push(_t('Delivery date is not set. Please specify a delivery date before starting stitching.'));
                } else if (tailorPending) {
                    title = _t('Tailor Assignment Required');
                    message = _t('Please assign a tailor for each garment before starting stitching.');
                    confirmLabel = _t('Assign Tailor');
                    confirmIcon = 'fa-scissors';
                    confirmAction = () => this.rootRef.el?.querySelector('.nav-link[name="garment_lines_page"]')?.click();
                    displayIssues.push(_t('Tailor assignment is missing for one or more garment lines.'));
                }

                this.dialogService.add(StitchingReadinessDialog, {
                    title,
                    message,
                    requirements,
                    issues: displayIssues,
                    confirmLabel,
                    confirmIcon,
                    confirm: confirmAction,
                });
                return false;
            }
        }
        return saved;
    }

    async ensureAllStyleDefaults() {
        const order = this.model.root;
        const lines = order.data.order_line_ids?.records || [];
        for (const line of lines) {
            const answers = line.data.style_answer_ids?.records || [];
            for (const answer of answers) {
                if (!answer.data.choice_id && answer.data.applicable) {
                    const choices = (answer.data.bilingual_style?.choices || []).filter(c => c.active !== false);
                    if (choices.length) {
                        const defaultChoice = choices[0];
                        if (typeof answer.update === "function") {
                            await answer.update({
                                choice_id: { id: defaultChoice.id, display_name: defaultChoice.name },
                                choice_label: defaultChoice.name,
                            });
                        } else if (answer.data) {
                            answer.data.choice_id = { id: defaultChoice.id, display_name: defaultChoice.name };
                            answer.data.choice_label = defaultChoice.name;
                        }
                    }
                }
            }
        }
    }

    async save(params = {}) {
        await this.ensureAllStyleDefaults();
        const saved = await super.save(params);
        if (!saved && this.missingRequiredFields.length) {
            await this.focusRequiredField(this.missingRequiredFields[0]);
        }
        return saved;
    }

    async focusRequiredField(issue) {
        const root = this.rootRef.el;
        if (!root) return;
        const styleIssue = issue.trail.some(item => item.name === "style_answer_ids" || item.name === "measurement_line_ids");
        const legacyGarment = issue.record.resModel === "tailoring.order" && issue.name === "garment_type_id";
        if (issue.trail.length || legacyGarment) {
            const page = styleIssue ? "suit_details_page" : "garment_order_lines_page";
            root.querySelector(`.nav-link[name="${page}"]`)?.click();
        }
        await new Promise(requestAnimationFrame);
        await new Promise(requestAnimationFrame);
        if (legacyGarment) {
            root.querySelector(".nx_garment_order_lines_field .o_field_x2many_list_row_add a")?.click();
            await new Promise(requestAnimationFrame);
            await new Promise(requestAnimationFrame);
            root.querySelector(".nx_garment_order_lines_field [name='garment_type_id'] input")?.focus();
            return;
        }
        if (styleIssue) {
            const selector = root.querySelector(".nx_style_editor .nx_configuration_toolbar select");
            if (selector && selector.value !== issue.trail[0].child.id) {
                selector.value = issue.trail[0].child.id;
                selector.dispatchEvent(new Event("change", { bubbles: true }));
                await new Promise(requestAnimationFrame);
                await new Promise(requestAnimationFrame);
            }
        }
        const field = [...root.querySelectorAll("[data-nx-validation-key]")]
            .find(element => element.dataset.nxValidationKey === issue.key);
        const target = field?.querySelector("input, textarea, select")
            || (styleIssue && root.querySelector(`[id="nx_choice_${issue.record.id}"]`)) || field;
        target?.scrollIntoView({ block: "center", behavior: "auto" });
        target?.focus();
    }

    setup() {
        super.setup();
        // The empty fabric list is invisible and its field widget is unmounted.
        // Keep the parent-summary refresh listener on this always-mounted form.
        useBus(this.env.bus, 'NX_FABRIC_SAVED', async ({ detail }) => {
            const record = this.model.root;
            if (record.resId === detail.orderId && !(await record.isDirty())) await record.load();
        });
        useEffect(() => {
            const order = this.model.root;
            if (order.data.state === 'delivered' && order.isInEdition) order.switchMode('readonly');
        }, () => [this.model.root, this.model.root.data.state]);
        this.canAdminReset = false;
        onWillStart(async () => {
            this.canAdminReset = await user.hasGroup("base.group_system");
        });
    }

    getStaticActionMenuItems() {
        return {
            ...super.getStaticActionMenuItems(),
            cancelOrder: {
                sequence: 46,
                icon: "fa fa-ban",
                description: _t("Cancel Order"),
                isAvailable: () => !this.model.root.isNew
                    && (this.model.root.data.state === "pending"
                        || (this.model.root.data.state === "stitching" && this.canAdminReset)),
                callback: async () => {
                    const action = await this.orm.call("tailoring.order", "action_open_cancel_wizard", [[this.model.root.resId]]);
                    await this.actionService.doAction(action, { onClose: () => this.model.load() });
                },
            },
            resetToPending: {
                sequence: 47,
                icon: "fa fa-undo",
                description: _t("Reset to Pending"),
                isAvailable: () => this.canAdminReset && !this.model.root.isNew
                    && this.model.root.data.state !== "pending",
                callback: async () => {
                    const action = await this.orm.call("tailoring.order", "action_open_reset_wizard", [[this.model.root.resId]]);
                    await this.actionService.doAction(action, { onClose: () => this.model.load() });
                },
            },
        };
    }
}

registry.category("views").add("tailoring_order_form", {
    ...formView, Controller: TailoringOrderFormController, Model: TailoringRequiredModel,
});
