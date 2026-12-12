/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { FormController } from "@web/views/form/form_controller";
import { ListController } from "@web/views/list/list_controller";
import { KanbanController } from "@web/views/kanban/kanban_controller";

// Reuse the native Delete action in every order view, with one server-backed
// confirmation showing current saved financial values. Other models are untouched.
for (const Controller of [FormController, ListController, KanbanController]) {
    patch(Controller.prototype, {
        setup() {
            super.setup(...arguments);
            if (this.props.resModel !== "tailoring.order") return;
            const orm = useService("orm");
            const action = useService("action");
            let opening = false;
            this.deleteRecordsWithConfirmation = async (_props, records) => {
                if (opening) return;
                opening = true;
                try {
                    const ids = records ? records.map((record) => record.resId).filter(Boolean)
                        : await this.model.root.getResIds(true);
                    if (!ids.length) return;
                    const confirmation = await orm.call("tailoring.order", "action_open_deletion_wizard", [ids]);
                    if (confirmation) await action.doAction(confirmation);
                } finally {
                    opening = false;
                }
            };
        },
    });
}
