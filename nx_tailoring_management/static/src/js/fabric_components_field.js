/** @odoo-module **/

import { registry } from "@web/core/registry";
import { X2ManyField, x2ManyField } from "@web/views/fields/x2many/x2many_field";
import { ListRenderer } from "@web/views/list/list_renderer";

export class FabricComponentsRenderer extends ListRenderer {
    getFormattedValue(column, record) {
        const val = super.getFormattedValue(column, record);
        if (
            (val === undefined || val === null || val === "" || (typeof val === "string" && !val.trim())) &&
            ["tailor_id", "cutter_id", "cutting_date"].includes(column.name)
        ) {
            return "—";
        }
        return val;
    }
}

// Only this Fabric Details table opts out of selector column so records start cleanly with Garment.
export class FabricComponentsField extends X2ManyField {
    static components = {
        ...X2ManyField.components,
        ListRenderer: FabricComponentsRenderer,
    };

    get rendererProps() {
        return { ...super.rendererProps, allowSelectors: false };
    }
}

registry.category("fields").add("tailoring_fabric_components", {
    ...x2ManyField,
    component: FabricComponentsField,
});
