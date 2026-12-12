/** @odoo-module **/

import { registry } from "@web/core/registry";
import { DateTimeField, dateField } from "@web/views/fields/datetime/datetime_field";

// Keep Odoo's date editing, parsing and calendar. Only the resting display changes:
// unlike the standard abbreviated date, this always includes the stored year.
export class TailoringFullDateField extends DateTimeField {
    getFormattedValue(valueIndex, numeric = this.props.numeric) {
        const value = this.values[valueIndex];
        if (!value || numeric) {
            return super.getFormattedValue(valueIndex, numeric);
        }
        return value.toLocaleString({ month: "short", day: "numeric", year: "numeric" });
    }
}

registry.category("fields").add("nx_full_date", {
    ...dateField,
    component: TailoringFullDateField,
});
