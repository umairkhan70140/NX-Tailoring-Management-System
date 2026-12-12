/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Many2One } from "@web/views/fields/many2one/many2one";
import { Many2OneField } from "@web/views/fields/many2one/many2one_field";
import { _t } from "@web/core/l10n/translation";

// Reuse the native component, searches and Search More dialog. Odoo's default
// seven suggestions truncate the nine configured garments; XML options do not
// expose searchLimit. Scope the larger list to garment selection fields only.
class GarmentMany2One extends Many2One {
    get many2XAutocompleteProps() {
        const props = { ...super.many2XAutocompleteProps, searchLimit: 1000 };
        if (['gents', 'ladies', 'both'].includes(this.props.context?.nx_order_department)) return props;
        const warn = () => {
            this.departmentNotice?.();
            this.departmentNotice = this.notification.add(
                _t('Please select Department / Suit Type first.'), { type: 'warning' });
        };
        return {
            ...props,
            activeActions: { ...props.activeActions, create: false, createEdit: false },
            quickCreate: null,
            getDomain: () => { warn(); return [['id', '=', false]]; },
            update: (records) => {
                if (records?.length) { warn(); return; }
                return props.update(records);
            },
        };
    }
}

class GarmentMany2OneField extends Many2OneField {
    static components = { ...Many2OneField.components, Many2One: GarmentMany2One };
}

registry.category("fields").add("tailoring_garment_many2one", {
    ...registry.category("fields").get("many2one"),
    component: GarmentMany2OneField,
});
