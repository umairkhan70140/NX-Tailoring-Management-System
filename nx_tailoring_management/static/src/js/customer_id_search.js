/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { SelectCreateDialog } from "@web/views/view_dialogs/select_create_dialog";

export class CustomerIdSearch extends Component {
    static template = "nx_tailoring_management.CustomerIdSearch";
    static props = { ...standardWidgetProps };

    setup() {
        this.orm = useService("orm");
        this.phone = useService("tailoring_phone");
        this.action = useService("action");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this.state = useState({ code: "", busy: false, message: "" });
    }

    onInput(event) {
        const value = event.target.value;
        this.state.code = /^[+\d\s()-]+$/.test(value) ? value.replace(/\s/g, "") : value;
        this.state.message = "";
    }

    onKeydown(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            return this.search();
        }
    }

    async search() {
        if (this.state.busy) return;
        const code = this.state.code.trim();
        const numeric = /^[+\d\s()-]+$/.test(code);
        const digits = code.replace(/\D/g, "");
        if (!code || numeric && digits.length < 4 || !numeric && code.length < 2) {
            this.state.message = _t("Enter a four-digit Customer ID, customer name, or phone number.");
            return;
        }
        this.state.busy = true;
        this.state.message = "";
        try {
            const normalizedPhone = numeric ? await this.phone.identity(code) : "";
            const domain = numeric && digits.length === 4
                ? [["customer_id_code", "=", digits]]
                : numeric
                    ? ["|", ["customer_phone", "ilike", code], ["partner_id.tailoring_phone_key", "=", normalizedPhone]]
                    : ["|", ["customer_name", "ilike", code], ["partner_id.name", "ilike", code]];
            // Include inactive/cancelled orders while retaining all normal ACLs and
            // record rules. Duplicate IDs must be chosen explicitly, never guessed.
            const context = {
                active_test: false, include_cancelled: true, hide_cancelled: false,
                list_view_ref: "nx_tailoring_management.view_customer_id_order_search_list",
                search_view_ref: "nx_tailoring_management.view_tailoring_order_search",
            };
            const matches = await this.orm.searchRead("tailoring.order", domain, ["id"], { limit: 2, context });
            if (!matches.length) {
                this.state.message = _t("No matching orders found.");
                return;
            }
            const openOrder = (resId) => this.action.doAction({
                type: "ir.actions.act_window",
                name: _t("Orders — %s", code),
                res_model: "tailoring.order", views: [[false, "form"]],
                res_id: resId, domain, context,
            });
            if (matches.length === 1) {
                await openOrder(matches[0].id);
            } else {
                this.dialog.add(SelectCreateDialog, {
                    title: _t("Choose Order — %s", code),
                    resModel: "tailoring.order", domain, context,
                    noCreate: true, multiSelect: false,
                    onSelected: (resIds) => resIds.length ? openOrder(resIds[0]) : undefined,
                });
            }
        } catch {
            this.notification.add(_t("Unable to search orders. Please try again."), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
}

registry.category("view_widgets").add("tailoring_customer_search", {
    component: CustomerIdSearch,
});
