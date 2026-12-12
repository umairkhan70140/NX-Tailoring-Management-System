/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { formatDate } from "@web/core/l10n/dates";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { SelectCreateDialog } from "@web/views/view_dialogs/select_create_dialog";
import { FormController } from "@web/views/form/form_controller";
import { formView } from "@web/views/form/form_view";
import { ListController } from "@web/views/list/list_controller";
import { listView } from "@web/views/list/list_view";
import { Dialog } from "@web/core/dialog/dialog";
import { CustomerIdSearch } from "./customer_id_search";
import { PakistaniPhoneInput } from "./customer_phone_field";
import { parsePakistaniPhone } from "./phone_format_utils";

export class CustomerProfileSearch extends CustomerIdSearch {
    static template = "nx_tailoring_management.CustomerProfileSearch";
    // Also mounted directly by the scoped customer list, outside a form record.
    static props = { ...standardWidgetProps, record: { type: Object, optional: true } };

    setup() {
        super.setup();
        this.ui = useState(useService("ui"));
    }

    async search() {
        if (this.state.busy) return;
        const text = this.state.code.trim();
        const numeric = /^[+\d\s()-]+$/.test(text);
        const digits = text.replace(/\D/g, "");
        if (!text || numeric && digits.length < 4 || !numeric && text.length < 2) {
            this.state.message = _t("Enter a four-digit Customer ID, customer name, or phone number.");
            return;
        }
        this.state.busy = true;
        this.state.message = "";
        try {
            const phone = numeric ? await this.phone.identity(text) : "";
            const domain = [["is_tailoring_customer", "=", true], ...(numeric && digits.length === 4
                ? [["tailoring_customer_id", "=", digits]]
                : numeric ? ["|", ["phone", "ilike", text], ["tailoring_phone_key", "=", phone]]
                    : [["name", "ilike", text]])];
            const context = {
                active_test: false,
                form_view_ref: "nx_tailoring_management.view_tailoring_customer_form",
                list_view_ref: "nx_tailoring_management.view_tailoring_customer_list",
                search_view_ref: "nx_tailoring_management.view_tailoring_customer_search",
            };
            const matches = await this.orm.searchRead("res.partner", domain, ["id"], { limit: 2, context });
            if (!matches.length) {
                this.state.message = _t("No matching customers found.");
                return;
            }
            const open = (resId) => this.action.doAction({
                type: "ir.actions.act_window", name: _t("Customer Profile"),
                res_model: "res.partner", res_id: resId, views: [[false, "form"]], context,
            });
            if (matches.length === 1) await open(matches[0].id);
            else this.dialog.add(SelectCreateDialog, {
                title: _t("Choose Customer — %s", text), resModel: "res.partner", domain, context,
                multiSelect: false, noCreate: true,
                onSelected: (ids) => ids.length ? open(ids[0]) : undefined,
            });
        } catch {
            this.notification.add(_t("Unable to search customers. Please try again."), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
}
registry.category("view_widgets").add("tailoring_customer_profile_search", { component: CustomerProfileSearch });

export class CustomerListController extends ListController {
    static template = "nx_tailoring_management.CustomerListView";
    static components = { ...ListController.components, CustomerProfileSearch };
}
registry.category("views").add("tailoring_customer_list", { ...listView, Controller: CustomerListController });

export class CustomerProfileController extends FormController {
    get modelParams() {
        const params = super.modelParams;
        if (this.props.resId) params.config.mode = "readonly";
        return params;
    }
}
registry.category("views").add("tailoring_customer_profile_form", { ...formView, Controller: CustomerProfileController });


export class CustomerEditDialog extends Component {
    static template = "nx_tailoring_management.CustomerEditDialog";
    static components = { Dialog, PakistaniPhoneInput };
    static props = {
        record: Object,
        close: Function,
    };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");

        const data = this.props.record?.data || {};
        this.countries = [];
        this.states = [];

        this.state = useState({
            name: data.name || "",
            customerId: data.tailoring_customer_id || "",
            phone: data.phone || "",
            department: data.tailoring_department || false,
            email: data.email || "",
            street: data.street || "",
            street2: data.street2 || "",
            city: data.city || "",
            stateId: data.state_id ? (Array.isArray(data.state_id) ? data.state_id[0] : data.state_id) : false,
            zip: data.zip || "",
            countryId: data.country_id ? (Array.isArray(data.country_id) ? data.country_id[0] : data.country_id) : false,
            active: data.active !== false,
            saving: false,
            error: "",
        });

        onWillStart(async () => {
            try {
                this.countries = await this.orm.searchRead(
                    "res.country",
                    [],
                    ["id", "name"],
                    { order: "name asc" }
                );
            } catch {
                this.countries = [];
            }

            if (this.props.record?.resId) {
                try {
                    const [partner] = await this.orm.read(
                        "res.partner",
                        [this.props.record.resId],
                        [
                            "name", "tailoring_customer_id", "phone", "tailoring_department", "email",
                            "street", "street2", "city", "state_id", "zip", "country_id", "active"
                        ]
                    );
                    if (partner) {
                        this.state.name = partner.name || "";
                        this.state.customerId = partner.tailoring_customer_id || "";
                        this.state.phone = partner.phone || "";
                        this.state.department = partner.tailoring_department || false;
                        this.state.email = partner.email || "";
                        this.state.street = partner.street || "";
                        this.state.street2 = partner.street2 || "";
                        this.state.city = partner.city || "";
                        this.state.stateId = partner.state_id ? partner.state_id[0] : false;
                        this.state.zip = partner.zip || "";
                        this.state.countryId = partner.country_id ? partner.country_id[0] : false;
                        this.state.active = partner.active !== false;
                        await this.loadStates();
                    }
                } catch {
                    // Retain data initialized from record.data
                }
            } else if (this.state.countryId) {
                await this.loadStates();
            }
        });
    }

    get customerIdPreview() {
        const digits = (this.state.phone || "").replace(/\D/g, "");
        if (digits.length >= 4) {
            return digits.slice(-4);
        }
        return this.state.customerId || "----";
    }

    async onCountryChange(e) {
        const val = e.target.value;
        this.state.countryId = val ? parseInt(val) : false;
        this.state.stateId = false;
        await this.loadStates();
    }

    onStateChange(e) {
        const val = e.target.value;
        this.state.stateId = val ? parseInt(val) : false;
    }

    onPhoneDraft(text, country) {
        this.state.phone = text;
    }

    onPhoneCommit(number, country) {
        this.state.phone = number;
    }

    async loadStates() {
        if (this.state.countryId) {
            try {
                this.states = await this.orm.searchRead(
                    "res.country.state",
                    [["country_id", "=", this.state.countryId]],
                    ["id", "name"],
                    { order: "name asc" }
                );
            } catch {
                this.states = [];
            }
        } else {
            this.states = [];
        }
    }

    setDepartment(dept) {
        this.state.department = this.state.department === dept ? false : dept;
    }

    setActive(active) {
        this.state.active = active;
    }

    validate() {
        const name = (this.state.name || "").trim();
        if (!name) {
            this.state.error = _t("Customer Name is required.");
            return false;
        }

        const phone = (this.state.phone || "").trim();
        if (!phone) {
            this.state.error = _t("Phone Number is required.");
            return false;
        }

        try {
            const parsed = parsePakistaniPhone(phone, undefined);
            this.state.phone = parsed.number;
        } catch (error) {
            this.state.error = _t(error.message);
            return false;
        }

        return true;
    }

    async save() {
        if (this.state.saving) return;
        if (!this.validate()) return;

        this.state.saving = true;
        this.state.error = "";

        const partnerId = this.props.record.resId;
        const vals = {
            name: this.state.name.trim(),
            phone: this.state.phone.trim(),
            tailoring_department: this.state.department || false,
            email: this.state.email ? this.state.email.trim() : false,
            street: this.state.street ? this.state.street.trim() : false,
            street2: this.state.street2 ? this.state.street2.trim() : false,
            city: this.state.city ? this.state.city.trim() : false,
            state_id: this.state.stateId ? parseInt(this.state.stateId) : false,
            zip: this.state.zip ? this.state.zip.trim() : false,
            country_id: this.state.countryId ? parseInt(this.state.countryId) : false,
            active: Boolean(this.state.active),
        };

        try {
            await this.orm.write("res.partner", [partnerId], vals);
            this.notification.add(_t("Customer profile updated successfully."), { type: "success" });
            if (this.props.record.load) {
                await this.props.record.load();
            }
            this.props.close();
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("Failed to save changes. Please try again.");
        } finally {
            this.state.saving = false;
        }
    }
}

export class CustomerEdit extends Component {
    static template = "nx_tailoring_management.CustomerEdit";
    static props = { ...standardWidgetProps };
    setup() {
        this.dialog = useService("dialog");
    }
    edit() {
        if (this.dialog && this.props.record?.resId) {
            return this.dialog.add(CustomerEditDialog, { record: this.props.record });
        }
        if (this.props.record?.switchMode) {
            return this.props.record.switchMode("edit");
        }
    }
}
registry.category("view_widgets").add("tailoring_customer_edit", { component: CustomerEdit });

export class CustomerCardEdit extends CustomerEdit {
    static template = "nx_tailoring_management.CustomerCardEdit";
}
registry.category("view_widgets").add("tailoring_customer_card_edit", { component: CustomerCardEdit });

export class CustomerBack extends Component {
    static template = "nx_tailoring_management.CustomerBack";
    static props = { ...standardWidgetProps };
    setup() { this.orm = useService("orm"); this.action = useService("action"); }
    async back() {
        const action = await this.orm.call("res.partner", "action_open_customer_list", [[]]);
        return this.action.doAction(action);
    }
}
registry.category("view_widgets").add("tailoring_customer_back", { component: CustomerBack });

export class CustomerOrderLink extends Component {
    static template = "nx_tailoring_management.CustomerOrderLink";
    static props = { ...standardFieldProps };
    setup() { this.orm = useService("orm"); this.action = useService("action"); }
    async open() {
        const action = await this.orm.call("tailoring.order", "action_open_history_order", [[this.props.record.resId]]);
        return this.action.doAction(action);
    }
}
registry.category("fields").add("tailoring_customer_order_link", { component: CustomerOrderLink, supportedTypes: ["char"] });

export class CustomerAddress extends Component {
    static template = "nx_tailoring_management.CustomerAddress";
    static props = { ...standardFieldProps };
    get text() { return (this.props.record.data[this.props.name] || "").split("\n").map(s => s.trim()).filter(Boolean).join(", "); }
}
registry.category("fields").add("tailoring_customer_address", { component: CustomerAddress, supportedTypes: ["text", "char"] });

export class CustomerMeasurementCards extends Component {
    static template = "nx_tailoring_management.CustomerMeasurementCards";
    static props = { ...standardFieldProps };
    setup() { this.action = useService("action"); }
    get records() { return this.props.record.data[this.props.name].records; }
    label(record) {
        const name = record.data.garment_type_id?.display_name || "";
        const gender = { gents: _t("Gents"), ladies: _t("Ladies"), both: _t("Both") }[record.data.gender];
        return gender && !name.toLowerCase().includes(gender.toLowerCase()) ? `${name} (${gender})` : name;
    }
    date(record) { return record.data.create_date ? formatDate(record.data.create_date, { format: "MMM dd, yyyy" }) : ""; }
    available(record) { return (record.data.values_snapshot || []).some(m => m.selected && m.value > 0); }
    open(record) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: record.resModel,
            res_id: record.resId, views: [[false, "form"]] });
    }
}
registry.category("fields").add("tailoring_customer_measurement_cards", {
    component: CustomerMeasurementCards, supportedTypes: ["many2many"],
    relatedFields: [
        { name: "garment_type_id", type: "many2one" }, { name: "gender", type: "selection" },
        { name: "create_date", type: "datetime" }, { name: "values_snapshot", type: "json" },
    ],
});
