/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { FloatField, floatField } from "@web/views/fields/float/float_field";

export const PRESET_PRICES = [2200, 2400, 2600, 2800, 3000];
export const DEFAULT_PRICE = 2200;

export class CustomStitchingPriceField extends FloatField {
    get formattedValue() {
        return !this.props.readonly && this.value === 0 ? '' : super.formattedValue;
    }
}

export class GarmentStitchingPrice extends Component {
    static template = "nx_tailoring_management.GarmentStitchingPrice";
    static components = { FloatField: CustomStitchingPriceField };
    static props = { ...FloatField.props };
    static defaultProps = { ...FloatField.defaultProps };

    setup() {
        this.state = useState({ custom: false, busy: false });
    }

    get price() {
        const val = this.props.record?.data?.[this.props.name];
        return typeof val === "number" ? val : (Number(val) || 0);
    }

    get isCustom() {
        if (this.state.custom) {
            return true;
        }
        if (this.props.record?.data?.is_custom_price) {
            return true;
        }
        const price = this.price;
        if (!price || price === 0) {
            return false;
        }
        return !PRESET_PRICES.includes(price);
    }

    get selection() {
        if (this.isCustom) {
            return "custom";
        }
        const price = this.price;
        if (PRESET_PRICES.includes(price)) {
            return String(price);
        }
        return String(DEFAULT_PRICE);
    }

    get formattedPrice() {
        const price = this.price;
        return `PKR ${Number(price || 0).toLocaleString("en-US", {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2,
        })}`;
    }

    async select(event) {
        if (this.props.readonly || this.state.busy) return;
        const value = event.target.value;
        const custom = value === 'custom';
        const price = custom ? 0 : Number(value);
        if (!custom && !PRESET_PRICES.includes(price)) return;
        this.state.busy = true;
        try {
            const updates = {[this.props.name]: price};
            if (this.props.record?.data && 'is_custom_price' in this.props.record.data) updates.is_custom_price = custom;
            await this.props.record.update(updates);
            this.state.custom = custom;
        } finally { this.state.busy = false; }
    }

}

registry.category("fields").add("tailoring_stitching_price", {
    ...floatField,
    component: GarmentStitchingPrice,
});

