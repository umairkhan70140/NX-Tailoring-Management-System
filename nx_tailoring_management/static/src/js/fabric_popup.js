/** @odoo-module **/

import { Component, onWillStart, useState, useEffect } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { formatFloat } from "@web/views/fields/formatters";
import { FormController } from "@web/views/form/form_controller";
import { formView } from "@web/views/form/form_view";
import { ImageField, imageField } from "@web/views/fields/image/image_field";

export function configuredSwatchStyle(value) {
    const color = String(value || "").trim();
    const rgb = color.match(/^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i);
    return /^#(?:[\da-f]{3}|[\da-f]{6})$/i.test(color) || (rgb && rgb.slice(1).every(v => Number(v) <= 255))
        ? `background-color: ${color}` : "";
}

export function nextFabricContext(context, lineId) {
    // Carry the parent order, never a previous piece's receipt/default values.
    return {
        ...Object.fromEntries(Object.entries(context || {}).filter(([key]) => !key.startsWith("default_"))),
        default_order_line_id: lineId || false,
    };
}

export class FabricColorPalette extends Component {
    static template = "nx_tailoring_management.FabricColorPalette";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ colors: [], adding: false, name: "", hex: "#B87D18", saving: false, error: "" });
        onWillStart(async () => {
            // Fresh per form: no global cache to hide newly configured colors.
            const colors = await this.orm.searchRead("tailoring.fabric.color", [["active", "=", true]],
                ["display_name", "color_code", "active"], { order: "sequence, name" });
            const selected = this.selected;
            if (selected && !colors.some(color => color.id === selected.id)) {
                colors.push(...await this.orm.read("tailoring.fabric.color", [selected.id], ["display_name", "color_code", "active"]));
            }
            this.state.colors = colors;
        });
    }

    get selected() { return this.props.record.data[this.props.name]; }
    swatchStyle(color) { return configuredSwatchStyle(color.color_code); }
    get validHex() { return /^#[\da-f]{6}$/i.test(this.state.hex); }
    get pickerHex() { return this.validHex ? this.state.hex : "#B87D18"; }

    async saveColor() {
        if (this.props.readonly || this.state.saving) return;
        this.state.error = "";
        if (!this.state.name.trim() || !this.validHex) {
            this.state.error = "Enter a color name and a six-digit HEX code.";
            return;
        }
        this.state.saving = true;
        try {
            const color = await this.orm.call("tailoring.fabric.color", "get_or_create_palette_color",
                [this.state.name.trim(), this.state.hex.toUpperCase()]);
            if (!this.state.colors.some(item => item.id === color.id)) this.state.colors.unshift(color);
            await this.select(color);
            this.state.adding = false;
            this.state.name = "";
        } catch (error) {
            this.state.error = error.data?.message || error.message || "Unable to save this color.";
        } finally {
            this.state.saving = false;
        }
    }

    async select(color) {
        if (!this.props.readonly && !(color?.active === false && color.id !== this.selected?.id)) {
            await this.props.record.update({
                [this.props.name]: color ? { id: color.id, display_name: color.display_name } : false,
            });
        }
    }
}

export class FabricSourceChoice extends Component {
    static template = "nx_tailoring_management.FabricSourceChoice";
    static props = { ...standardFieldProps };
    get choices() { return this.props.record.fields[this.props.name].selection.filter(([value]) => ["customer", "store", "custom"].includes(value)); }
    get value() {
        const value = this.props.record.data[this.props.name];
        return value === "shop" ? "store" : value === "purchased" ? "custom" : value;
    }
    async select(value) {
        if (!this.props.readonly) await this.props.record.update({ [this.props.name]: value });
    }
}

export class FabricReferenceImage extends ImageField {
    static template = "nx_tailoring_management.FabricReferenceImage";
}

// Present metres without relabelling historical quantities stored in yards.
export class FabricReceivedMetres extends Component {
    static template = "nx_tailoring_management.FabricReceivedMetres";
    static props = { ...standardFieldProps };
    setup() { this.state = useState({ custom: false }); }
    get presets() { return Array.from({ length: 8 }, (_, i) => (i + 1) / 2); }
    get receipt() { return this.props.name === 'length_received'; }
    get custom() { return this.state?.custom || !this.presets.includes(this.value); }
    async chooseLength(ev) {
        if (this.props.readonly) return;
        this.state.custom = ev.target.value === 'custom';
        if (!this.state.custom) await this.change({ target: { valueAsNumber: Number(ev.target.value) } });
    }
    get factor() { return this.props.record.data.length_unit === "yard" ? 0.9144 : 1; }
    get value() { return Number((Number(this.props.record.data[this.props.name] || 0) * this.factor).toFixed(4)); }
    async change(ev) {
        const metres = ev.target.valueAsNumber;
        if (this.props.readonly || !Number.isFinite(metres)) return;
        await this.props.record.update({ [this.props.name]: metres / this.factor });
    }
}

export class FabricReceiptBalance extends Component {
    static template = "nx_tailoring_management.FabricReceiptBalance";
    static props = { ...standardFieldProps };
    get required() { return Number(this.props.record.data.suggested_length_m || 0); }
    get shortage() { return Number(this.props.record.data.fabric_shortage_m || 0); }
    get isShort() { return this.shortage > 0.0001; }
    get amount() { return formatFloat(this.shortage, { digits: [16, 2] }); }
}

export class FabricFormController extends FormController {
    static template = "nx_tailoring_management.FabricFormView";
    setup() {
        super.setup();
        useEffect(() => {
            const fabric = this.model.root;
            if (fabric.data.delivery_locked && fabric.isInEdition) fabric.switchMode('readonly');
        }, () => [this.model.root, this.model.root.data.delivery_locked]);
        this.fabricUI = useState({ saving: false, generation: 0 });
    }

    async saveFabric(addAnother = false) {
        if (this.fabricUI.saving) return false;
        this.fabricUI.saving = true;
        try {
            const lineId = this.model.root.data.order_line_id?.id;
            const saved = await super.saveButtonClicked({ closable: !addAnother, saveAndNew: addAnother });
            if (saved) this.env?.bus?.trigger("NX_FABRIC_SAVED", { orderId: this.props.context.fabric_order_id });
            if (saved && addAnother) {
                if (!this.props.saveRecord) {
                    await this.model.load({ resId: false, context: nextFabricContext(this.props.context, lineId) });
                }
                // A new renderer resets the native notebook to Fabric Details
                // and loads fresh color configuration for this new piece.
                this.fabricUI.generation++;
            }
            if (saved && !addAnother && !this.props.saveRecord && this.env.inDialog) {
                // Action dialogs do not supply FormViewDialog's saveRecord
                // callback. Native save() ignores `closable` in Odoo 19.
                await this.env.dialogData.close();
            }
            return saved;
        } finally {
            this.fabricUI.saving = false;
        }
    }
}

registry.category("fields").add("tailoring_fabric_palette", {
    component: FabricColorPalette, supportedTypes: ["many2one"],
});
registry.category("fields").add("tailoring_fabric_balance", {
    component: FabricReceiptBalance, supportedTypes: ["float"],
});
registry.category("fields").add("tailoring_fabric_source", {
    component: FabricSourceChoice, supportedTypes: ["selection"],
});
registry.category("fields").add("tailoring_fabric_image", {
    ...imageField, component: FabricReferenceImage,
});
registry.category("fields").add("tailoring_received_metres", {
    component: FabricReceivedMetres, supportedTypes: ["float"],
});
registry.category("views").add("tailoring_fabric_form", {
    ...formView, Controller: FabricFormController,
    buttonTemplate: "nx_tailoring_management.FabricFormButtons",
});
