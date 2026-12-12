/** @odoo-module **/

import { RelationalModel } from "@web/model/relational_model/relational_model";

const relational = (record, name) => ["one2many", "many2many"].includes(record.fields[name]?.type);

// Native validity is authoritative: no new required fields or numeric rules.
export function missingRequiredFields(record, trail = []) {
    const issues = [];
    // Odoo marks _unsetRequiredFields raw; isValid observes the reactive invalid
    // set so summaries also refresh when an individual input is corrected.
    const unset = record.isValid === true ? [] : record._unsetRequiredFields || [];
    for (const name of unset) {
        if (relational(record, name) && record.data[name]?.records.length) continue;
        if (record.resModel === "tailoring.order" && name === "garment_type_id"
            && record.data.order_line_ids?.records.some(child => child._unsetRequiredFields?.has("garment_type_id"))) continue;
        if (record.resModel === "tailoring.style.answer" && name === "choice_id") continue;
        issues.push({
            key: `${record.id}:${name}`, record, name, trail,
            label: [...trail.map(item => item.label), record.fields[name]?.string || name].join(" › "),
        });
    }
    for (const name of Object.keys(record.activeFields || {})) {
        if (!relational(record, name)) continue;
        for (const [index, child] of (record.data[name]?.records || []).entries()) {
            issues.push(...missingRequiredFields(child, [...trail, {
                name, child, label: `${record.fields[name].string || name} (${index + 1})`,
            }]));
        }
    }
    return issues;
}

export class TailoringRequiredRecord extends RelationalModel.Record {
    _checkValidity(options = {}) {
        const invalidChildren = [];
        // Native Array.every() stops at the first invalid child. Visit all dirty
        // children first so every missing field gets native reactive feedback.
        for (const name of Object.keys(this.activeFields)) {
            if (!relational(this, name) || this._isInvisible(name)) continue;
            for (const child of this.data[name]?.records || []) {
                if (child.resModel === "tailoring.style.answer") continue;
                if ((child.dirty || child.isNew)
                    && !child._checkValidity({ ...options, displayNotification: false })) {
                    invalidChildren.push(name);
                }
            }
        }
        const valid = super._checkValidity({ ...options, displayNotification: false });
        if (!options.silent) {
            for (const name of invalidChildren) {
                if (this._unsetRequiredFields?.add) this._unsetRequiredFields.add(name);
                if (this._invalidFields?.add) this._invalidFields.add(name);
            }
        }
        // The existing required legacy order field is filled by create() from
        // the first garment line. Expose that requirement on its editable UI,
        // instead of letting an empty order fail with a database popup.
        const missingGarment = this.resModel === "tailoring.order"
            && this.fields.garment_type_id?.required && !this.data.garment_type_id
            && !this.data.order_line_ids?.records.some(line => line.data.garment_type_id);
        if (!options.silent && (!options.removeInvalidOnly || this.nxLegacyGarmentInvalid)) {
            this.nxLegacyGarmentInvalid = Boolean(missingGarment);
            if (missingGarment) {
                if (this._unsetRequiredFields?.add) this._unsetRequiredFields.add("garment_type_id");
                if (this._invalidFields?.add) this._invalidFields.add("garment_type_id");
            }
        }
        // The scoped form renders one accessible summary for missing fields.
        // Retain native notification behavior for other kinds of invalid input.
        if (!valid && options.displayNotification && !missingRequiredFields(this).length) {
            this._closeInvalidFieldsNotification = this._displayInvalidFieldNotification();
        }
        return valid && !missingGarment && !invalidChildren.length;
    }
}

export class TailoringRequiredModel extends RelationalModel {
    static Record = TailoringRequiredRecord;
    nxRequiredFeedback = true;

    nxMissingRequired(record, name) {
        if (record.resModel === "tailoring.style.answer" && name === "choice_id") {
            return false;
        }
        if (record.resModel === "tailoring.order" && name === "order_line_ids") {
            return record.isFieldInvalid("garment_type_id") && Boolean(record._unsetRequiredFields?.has("garment_type_id"));
        }
        return record.isFieldInvalid(name) && record._unsetRequiredFields?.has(name)
            && !(relational(record, name) && record.data[name]?.records.length);
    }
}
