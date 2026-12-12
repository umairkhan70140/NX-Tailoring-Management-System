/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { IntegerField, integerField } from "@web/views/fields/integer/integer_field";

export class GarmentQuantity extends Component {
    static template = "nx_tailoring_management.GarmentQuantity";
    static components = { IntegerField };
    static props = { ...IntegerField.props };
    static defaultProps = { ...IntegerField.defaultProps };

    setup() { this.state = useState({ custom: false }); }
    get choices() { return Array.from({ length: 10 }, (_, index) => index + 1); }
    get quantity() { return this.props.record.data[this.props.name]; }
    get isCustom() { return this.state.custom || !this.choices.includes(this.quantity); }
    get selection() { return this.isCustom ? "custom" : String(this.quantity); }

    async select(event) {
        if (this.props.readonly) return;
        const value = event.target.value;
        if (value === "custom") { this.state.custom = true; return; }
        const quantity = Number(value);
        if (!this.choices.includes(quantity)) return;
        this.state.custom = false;
        await this.props.record.update({ [this.props.name]: quantity });
    }
}

registry.category("fields").add("tailoring_garment_quantity", {
    ...integerField, component: GarmentQuantity,
});
