import { Component, onWillStart, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ProfitDetails } from "./profit_details";

class OwnerDashboard extends Component {
    static template = "nx_sales_commission_management.OwnerDashboard";
    static props = ["*"];
    static components = { ProfitDetails };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menu = useService("menu");
        this.notification = useService("notification");
        this.state = useState({
            period: "month", company: "", start: "", end: "", companies: [], data: null, loading: false, error: false,
            navOpen: false, openingShop: false, page: "dashboard",
            settings: { sections: [], loading: false, error: false },
            workshop: { role: "all", period: "month", query: "", offset: 0, rows: [], hasMore: false, loading: false, error: false, canAdd: false, unmappedProfiles: 0 },
            workshopProfile: { id: null, record: null, period: "month", tab: "profile", loading: false, error: "", editing: false, saving: false, draft: {}, options: {} },
            salesmen: { period: "month", query: "", offset: 0, rows: [], hasMore: false, canManage: false, error: false, errorMessage: "", loading: false },
            salesman: { period: "month", tab: "sales", record: null, id: null, editing: false, draft: {}, options: {}, loading: false, error: "", saving: false },
            tables: Object.fromEntries(["salesmen", "workers"].map((key) => [key, {
                query: "", offset: 0, rows: [], hasMore: false, loading: false, error: false,
            }])),
        });
        this.requestId = 0;
        this.salesmanRequest = 0;
        this.workshopRequest = 0;
        this.salesmanPeriods = [["today", _t("Today")], ["week", _t("Week")], ["month", _t("Month")], ["year", _t("Year")]];
        this.salesmanFields = [
            ["name", _t("Full Name")], ["phone", _t("Phone")], ["street", _t("Street")],
            ["street2", _t("Street 2")], ["city", _t("City")], ["zip", _t("Postal Code")],
        ];
        this.tableRequests = { salesmen: 0, workers: 0 };
        this.destinations = {
            pos: "point_of_sale.menu_pos_dashboard",
            tailoring: "nx_tailoring_management.menu_tailoring_order_list",
        };
        this.navigation = [
            ["dashboard", _t("Dashboard"), "home"],
            ["salesman", _t("Salesman"), "user-o"],
            ["cutter", _t("Cutters"), "cut"],
            ["tailor", _t("Tailors"), "scissors"],
            ["pos", _t("Shop"), "shopping-bag"],
            ["profit_loss", _t("Profit & Loss"), "line-chart"],
            ["settings", _t("Settings"), "cog"],
        ];
        this.workspaces = [
            ["salesman", _t("Salesman"), _t("Manage sales and earn commission."), "user-o"],
            ["cutter", _t("Cutter"), _t("Handle cutting work and earnings."), "pencil"],
            ["tailor", _t("Tailor"), _t("Handle stitching work and earnings."), "scissors"],
        ];
        this.highlights = [
            ["sales", _t("Total Sales"), "database"],
            ["pos", _t("Total Commission"), "percent"],
            ["worker_count", _t("Total Workers"), "users"],
            ["profit_loss", _t("Profit & Loss"), "bar-chart"],
        ];
        this.quickActions = [
            ["pos", _t("Go to POS (Sales)"), "shopping-cart"],
            ["tailoring", _t("Go to Tailoring (Orders)"), "scissors"],
        ];
        this.salesmanColumns = [_t("Salesman ID"), _t("Salesman"), _t("Net Quantity Sold"),
            _t("Commission Per Unit"), _t("Earned Commission"), _t("Net Sales")];
        this.tables = [
            ["salesmen", _t("Salesmen"), "bar-chart", this.salesmanColumns],
            ["workers", _t("Workers (Cutter / Tailor / Both)"), "scissors",
                [_t("ID"), _t("Worker"), _t("Role"), _t("Contact"), _t("Earnings")]],
        ];
        this.cards = [
            ["sales", _t("Total POS Sales")],
            ["pos", _t("POS Commissions")],
            ["cutting", _t("Cutting Earnings")],
            ["stitching", _t("Stitching Earnings")],
            ["cut_units", _t("Cut Units")],
            ["stitched_units", _t("Stitched Units")],
            ["sold_suits", _t("Net POS Suit Units")],
            ["salary", _t("Approved Monthly Salary")],
            ["earned", _t("Total Worker Earnings")],
            ["paid", _t("Total Worker Payments")],
            ["outstanding", _t("Outstanding Worker Balance")],
            ["margin", _t("Owner Margin")],
        ];
        onWillStart(() => this.refresh());
    }

    updateFilter(key, event) {
        this.state[key] = event.target.value;
        return this.refresh();
    }

    async refresh() {
        const { period, company, start, end } = this.state;
        const request = ++this.requestId;
        this.state.error = false;
        for (const key of Object.keys(this.state.tables)) {
            this.tableRequests[key]++;
            Object.assign(this.state.tables[key], { offset: 0, rows: [], hasMore: false, loading: false, error: false });
        }
        if (period === "custom" && (!start || !end || start > end)) {
            this.state.loading = false;
            this.state.data = null;
            return;
        }
        this.state.loading = true;
        try {
            const data = await this.orm.call("nx.commission.company.policy", "get_owner_dashboard",
                [period, company ? Number(company) : null, start, end]);
            if (request === this.requestId) {
                this.state.data = data;
                this.state.company = String(data.company_id);
                this.state.companies = data.companies;
                await Promise.all(Object.keys(this.state.tables).map((key) => this.loadTable(key)));
            }
        } catch {
            if (request === this.requestId) {
                this.state.data = null;
                this.state.error = true;
            }
        } finally {
            if (request === this.requestId) {
                this.state.loading = false;
            }
        }
    }

    value(bucket, key) {
        if (key === "margin" || key === "pending" || (key === "sales" && !this.state.data.pos_available)) {
            return _t("Not Available");
        }
        const quantity = ["cut_units", "stitched_units", "sold_suits"].includes(key);
        return new Intl.NumberFormat(undefined, {
            minimumFractionDigits: quantity ? 0 : bucket.decimals,
            maximumFractionDigits: quantity ? 2 : bucket.decimals,
        }).format(bucket[key]);
    }

    highlightValues(key) {
        const data = this.state.data;
        if (this.state.loading || !data) {
            return [this.state.loading ? _t("Loading…") : _t("Not Available")];
        }
        if (key === "profit_loss") {
            const result = data.profit_loss;
            if (result.net === null) return [_t("Not Available — incomplete financial data")];
            const label = result.net > 0 ? _t("Net Profit") : result.net < 0 ? _t("Net Loss") : _t("Break-even");
            return [`${label} · ${this.amounts([{ ...result, value: Math.abs(result.net) }])}`];
        }
        if (key === "worker_count") {
            return [new Intl.NumberFormat().format(data.worker_count)];
        }
        if (["sales", "pos"].includes(key) && (key !== "sales" || data.pos_available)) {
            return data.currencies.map((bucket) => `${bucket.name} ${this.value(bucket, key)}`);
        }
        return [_t("Not Available")];
    }

    amounts(values) {
        if (!values.length) {
            return _t("Not Available");
        }
        return values.map(({ currency, decimals, value }) => `${currency} ${new Intl.NumberFormat(undefined, {
            maximumFractionDigits: decimals,
        }).format(value)}`).join(" · ");
    }

    defaultPOSCommission(rate) {
        if (!rate) return _t("No approved default rate");
        if (rate.method === "percentage") {
            return _t("%s of eligible net sales", new Intl.NumberFormat(undefined, {
                style: "percent", maximumFractionDigits: 4,
            }).format(rate.value / 100));
        }
        return _t("%s per eligible unit", this.amounts([{ ...rate, decimals: Math.max(rate.decimals, 4) }]));
    }

    salesmanCommissionRate({ rate, scopes, scoped_count }) {
        if (scoped_count > 1 || (rate && scoped_count)) {
            return _t("Multiple Rates");
        }
        if (scoped_count) {
            return scopes.includes("product") ? _t("Product Rate") : _t("Category Rate");
        }
        if (!rate) {
            return _t("Not Configured");
        }
        if (rate.method === "percentage") {
            return new Intl.NumberFormat(undefined, {
                style: "percent", maximumFractionDigits: 4,
            }).format(rate.value / 100);
        }
        return _t("%s / unit", this.amounts([{ ...rate, decimals: Math.max(rate.decimals, 4) }]));
    }

    workerRole(row) {
        if (row.cutter && row.tailor) {
            return _t("Both (Cutter & Tailor)");
        }
        return row.cutter ? _t("Cutter") : _t("Tailor");
    }

    async loadTable(key, offset = 0) {
        const data = this.state.data;
        if (!data) {
            return;
        }
        const table = this.state.tables[key];
        const request = ++this.tableRequests[key];
        table.loading = true;
        table.error = false;
        try {
            const result = await this.orm.call("nx.commission.company.policy", "get_owner_dashboard_rows",
                [data.company_id, data.date_from, data.date_to, key, table.query.trim(), offset]);
            if (request === this.tableRequests[key]) {
                Object.assign(table, { rows: result.rows, hasMore: result.has_more, offset });
            }
        } catch {
            if (request === this.tableRequests[key]) {
                table.error = true;
            }
        } finally {
            if (request === this.tableRequests[key]) {
                table.loading = false;
            }
        }
    }

    destination(key) {
        const menu = this.menu.getAll().find((item) => item.xmlid === this.destinations[key]);
        return menu?.actionID ? menu : undefined;
    }

    workshopCall(method, ...args) {
        return this.orm.call("nx.commission.company.policy", method, [Number(this.state.company), ...args]);
    }

    async openWorkshopRates(kind, id) {
        const profile = this.state.workshopProfile;
        try {
            const action = await this.workshopCall("open_workshop_profile_rates", kind, id);
            await this.action.doAction(action, { onClose: () => this.openWorkshopWorker(
                profile.id, profile.tab, profile.period, profile.record?.source_kind ? {
                    kind: profile.record.source_kind, id: profile.record.source_id,
                } : null, profile.range) });
        } catch (error) {
            profile.error = this.rpcErrorMessage(error, _t("Garment rates could not be opened."));
        }
    }

    async openWorkers(role = this.state.workshop.role, offset = 0) {
        this.state.page = "workers";
        this.state.navOpen = false;
        const list = this.state.workshop;
        list.role = role;
        list.loading = true;
        list.error = false;
        const request = ++this.workshopRequest;
        try {
            const result = await this.workshopCall("get_workshop_workers_workspace", role, list.period, list.query.trim(), offset);
            if (this.workshopRequest === request) {
                Object.assign(list, { rows: result.rows, hasMore: result.has_more, canAdd: result.can_add,
                    unmappedProfiles: result.unmapped_profiles || 0,
                    currency: result.currency, offset });
            }
        } catch {
            if (this.workshopRequest === request) list.error = true;
        } finally {
            if (this.workshopRequest === request) list.loading = false;
        }
    }

    openDashboardWorker(row) {
        const source = row.central ? null : { kind: row.profile_kind, id: row.profile_id, name: row.name, phone: row.phone };
        const { period, data } = this.state;
        // The worker profile receives the same reporting window as the dashboard.
        const range = period === "custom" ? { start: data.date_from, end: data.date_to } : null;
        return this.openWorkshopWorker(row.id, "work", period, source, range);
    }

    async openWorkshopWorker(id, tab = "profile", period = "month", source = null, range = null) {
        this.state.page = "workshopWorker";
        const profile = this.state.workshopProfile;
        const request = ++this.workshopRequest;
        const draft = id ? {} : {
            role: source?.kind || (this.state.workshop.role === "tailor" ? "tailor" : "cutter"),
            name: source?.name || "", phone: source?.phone || "",
            ...(source ? { [`${source.kind}_id`]: source.id, [`${source.kind}_label`]: source.name } : {}),
        };
        Object.assign(profile, { id, period, tab, editing: !id, loading: Boolean(id), error: "",
            source, range, draft, options: {} });
        if (!id || profile.record?.id !== id) profile.record = null;
        if (!id) return;
        try {
            const record = source
                ? await this.workshopCall("get_unmapped_workshop_worker_profile", source.kind, source.id, period, range?.start || null, range?.end || null)
                : await this.workshopCall("get_workshop_worker_profile", id, period, range?.start || null, range?.end || null);
            if (this.workshopRequest === request) profile.record = record;
        } catch {
            if (this.workshopRequest === request) profile.error = _t("The worker profile could not be loaded.");
        } finally {
            if (this.workshopRequest === request) profile.loading = false;
        }
    }

    setWorkshopFilter(field, value) {
        this.state.workshop[field] = value;
        return this.openWorkers(this.state.workshop.role, 0);
    }

    workshopWorkerRole(row) {
        return row.cutter && row.tailor ? _t("Both") : row.cutter ? _t("Cutter") : _t("Tailor");
    }

    workerOrders(row) {
        return row.completed_orders === false ? _t("Not Available") : new Intl.NumberFormat().format(row.completed_orders);
    }

    workerRoleLabel(record) {
        return record.cutter && record.tailor ? _t("Cutter & Tailor") : record.cutter ? _t("Cutter") : _t("Tailor");
    }

    setWorkshopTab(tab) {
        this.state.workshopProfile.tab = tab;
    }

    rateSummary(operation) {
        const rules = operation.rates || [];
        const values = [...new Set(rules.map((rule) => `${rule.value.currency}:${rule.value.value}`))];
        if (values.length > 1) return _t("Varies by Garment");
        if (rules.length) return this.amounts([rules[0].value]);
        return _t("Not Configured");
    }

    async editWorkshopWorker() {
        const record = this.state.workshopProfile.record;
        if (!record?.can_edit) return;
        const profile = this.state.workshopProfile;
        profile.draft = { name: record.name, phone: record.phone, street: record.street || "", city: record.city || "" };
        profile.editing = true;
    }

    async saveWorkshopWorker() {
        const profile = this.state.workshopProfile;
        if (profile.saving) return;
        profile.saving = true;
        profile.error = "";
        const request = this.workshopRequest;
        try {
            if (profile.id) {
                await this.workshopCall("update_workshop_worker_workspace", profile.id, { ...profile.draft });
                if (this.workshopRequest === request) return this.openWorkshopWorker(profile.id, profile.tab, profile.period, null, profile.range);
            } else {
                const id = await this.workshopCall("save_workshop_worker_workspace", { ...profile.draft });
                if (this.workshopRequest === request) return this.openWorkshopWorker(id);
            }
        } catch (error) {
            if (this.workshopRequest === request) profile.error = error.data?.message || _t("The worker could not be saved.");
        } finally {
            profile.saving = false;
        }
    }

    async findWorkshopOption(kind, event) {
        const profile = this.state.workshopProfile;
        const query = event.target.value.trim();
        const request = this.workshopRequest;
        profile.options[kind] = [];
        if (query.length < 2) return;
        try {
            const result = await this.workshopCall("search_workshop_worker_options", kind, query);
            if (request === this.workshopRequest && event.target.value.trim() === query) profile.options[kind] = result;
        } catch {
            if (request === this.workshopRequest) profile.error = _t("The lookup could not be loaded.");
        }
    }

    chooseWorkshopOption(kind, option) {
        const profile = this.state.workshopProfile;
        profile.draft[`${kind}_id`] = option.id;
        profile.draft[`${kind}_label`] = option.display_name;
        if (kind === "contact" || kind === "cutter" || kind === "tailor") {
            profile.draft.name = option.name;
            profile.draft.phone = option.phone || "";
        }
        profile.options[kind] = [];
    }

    salesmanCall(method, ...args) {
        return this.orm.call("nx.commission.company.policy", method, [Number(this.state.company), ...args]);
    }

    rpcErrorMessage(error, fallback) {
        return error.data?.arguments?.[0] || error.data?.message || error.message || fallback;
    }

    async openSalesmen(offset = 0) {
        this.state.page = "salesmen";
        this.state.navOpen = false;
        const list = this.state.salesmen;
        const request = ++this.salesmanRequest;
        list.loading = true;
        list.error = false;
        list.errorMessage = "";
        try {
            const result = await this.salesmanCall("get_salesmen_workspace", list.period, list.query.trim(), offset);
            if (this.salesmanRequest === request) {
                Object.assign(list, { rows: result.rows, hasMore: result.has_more, canManage: result.can_manage,
                    currency: result.currency, offset });
                return result;
            }
            return undefined;
        } catch (error) {
            if (this.salesmanRequest === request) {
                list.error = true;
                list.errorMessage = this.rpcErrorMessage(error, _t("Salesmen could not be loaded."));
            }
            return undefined;
        } finally {
            if (this.salesmanRequest === request) {
                list.loading = false;
            }
        }
    }

    selectSalesmanPeriod(period) {
        this.state.salesmen.period = period;
        return this.openSalesmen();
    }

    async openSalesman(id, period = "month", tab = "sales") {
        this.state.page = "salesman";
        const profile = this.state.salesman;
        const request = ++this.salesmanRequest;
        Object.assign(profile, { id, period, tab: id ? tab : "profile", editing: !id,
            loading: Boolean(id), error: "", draft: { commission_mode: "disabled", scope: "all" }, options: {} });
        if (!id || profile.record?.id !== id) {
            profile.record = null;
        }
        if (!id) {
            document.querySelector(".nx_owner_dashboard")?.scrollTo({ top: 0, behavior: "smooth" });
            return;
        }
        try {
            const record = await this.salesmanCall("get_salesman_workspace_profile", id, period);
            if (this.salesmanRequest === request) {
                profile.record = record;
            }
        } catch {
            if (this.salesmanRequest === request) {
                profile.error = _t("The salesman profile could not be loaded.");
            }
        } finally {
            if (this.salesmanRequest === request) {
                profile.loading = false;
            }
        }
    }

    editSalesman() {
        const profile = this.state.salesman;
        const draft = Object.fromEntries(this.salesmanFields.map(([key]) => [key, profile.record[key]]));
        profile.draft = { ...draft, user_id: profile.record.user_id, user_label: profile.record.user_name };
        profile.options = {};
        profile.editing = true;
    }

    setSalesmanTab(tab) {
        if (["profile", "sales", "payments", "documents"].includes(tab)) {
            this.state.salesman.tab = tab;
        }
    }

    async openSalesmanCommission() {
        const profile = this.state.salesman;
        const request = ++this.salesmanRequest;
        profile.tab = "commission";
        profile.commissionLoading = true;
        profile.rules = [];
        profile.error = "";
        profile.ruleEditing = false;
        try {
            const rules = await this.salesmanCall("get_salesman_commission_rules", profile.id);
            if (request === this.salesmanRequest) profile.rules = rules;
        } catch (error) {
            if (request === this.salesmanRequest) profile.error = this.rpcErrorMessage(error, _t("Commission rules could not be loaded."));
        } finally {
            if (request === this.salesmanRequest) profile.commissionLoading = false;
        }
    }

    editSalesmanCommission(rule = null) {
        const profile = this.state.salesman;
        profile.error = "";
        profile.options = {};
        profile.ruleEditing = true;
        profile.commissionRule = rule;
        profile.draft = rule ? {
            commission_mode: rule.method, scope: rule.scope, value: rule.value, counts_suits: rule.counts_suits,
            date_start: rule.state === "approved" ? rule.revision_start : rule.start,
            date_end: rule.state === "approved" ? "" : rule.date_end,
        } : { commission_mode: "fixed", scope: "all", value: "" };
    }

    salesmanCommissionValues(draft) {
        const { commission_mode: method, scope, value, product_id, category_id, counts_suits, date_start, date_end } = draft;
        return { method, scope, value, product_id, category_id, counts_suits: scope === "product" && counts_suits,
            date_start, date_end };
    }

    async submitSalesmanCommission(rule = null) {
        const profile = this.state.salesman;
        if (profile.saving) return;
        const request = this.salesmanRequest;
        profile.saving = true;
        profile.error = "";
        try {
            if (rule) {
                await this.salesmanCall("approve_salesman_commission_request", profile.id, rule.id);
            } else {
                await this.salesmanCall("save_salesman_commission_request", profile.id,
                    this.salesmanCommissionValues(profile.draft), profile.commissionRule?.id || false);
            }
            if (request === this.salesmanRequest) await this.openSalesmanCommission();
        } catch (error) {
            if (request === this.salesmanRequest) profile.error = this.rpcErrorMessage(error, _t("The commission change could not be saved."));
        } finally {
            profile.saving = false;
        }
    }

    async exportSalesmanHistory() {
        const { record, period } = this.state.salesman;
        if (!record || !Array.isArray(record.history)) {
            return;
        }
        try {
            const history = await this.salesmanCall("get_salesman_workspace_history_export", record.id, period);
            const rows = [
                [_t("Date"), _t("POS Order"), _t("Product"), _t("Quantity"), _t("Net Sales"), _t("Applied Commission Rate"), _t("Earned Commission"), _t("Commission Status")],
                ...history.map((row) => [
                    row.date, row.reference || row.order, row.products?.join(", ") || "", row.quantity ?? "",
                    this.amounts(row.net_sales || []), row.applied_rate ? this.defaultPOSCommission(row.applied_rate) : "",
                    this.amounts(row.commission), row.commission_status?.join(" · ") || "",
                ]),
            ];
            this.downloadCsv(`salesman-${record.reference || record.id}-${period}.csv`, rows);
        } catch (error) {
            this.state.salesman.error = error.data?.message || _t("The selected sales history could not be exported.");
        }
    }

    async exportWorkshopHistory(operation) {
        const { record, period } = this.state.workshopProfile;
        if (!record || !Array.isArray(operation?.history)) {
            return;
        }
        try {
            const history = await this.workshopCall("get_workshop_worker_history_export", record.id, operation.operation, period, record.start, record.end);
            const rows = [
                [_t("Date"), _t("Order / Job No."), _t("Garment"), _t("Suits"), _t("Rate Per Suit"), _t("Earnings")],
                ...history.map((row) => [row.date, row.order, row.garment, row.quantity,
                    this.amounts(row.rate), this.amounts([row.earnings])]),
            ];
            this.downloadCsv(`worker-${record.reference || record.id}-${operation.operation}-${period}.csv`, rows);
        } catch (error) {
            this.state.workshopProfile.error = error.data?.message || _t("The selected work history could not be exported.");
        }
    }

    downloadCsv(filename, rows) {
        const csvCell = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
        const csv = `\ufeff${rows.map((row) => row.map(csvCell).join(",")).join("\r\n")}`;
        const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    async uploadProfileDocument(kind, event) {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) return;
        const isSalesman = kind === "salesman";
        const profile = isSalesman ? this.state.salesman : this.state.workshopProfile;
        if (!profile.record?.id) return;
        if (file.size > 10 * 1024 * 1024) {
            profile.error = _t("Files must be no larger than 10 MB.");
            return;
        }
        profile.saving = true;
        profile.error = "";
        try {
            const encoded = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
                reader.onerror = () => reject(new Error(_t("The selected document could not be read.")));
                reader.readAsDataURL(file);
            });
            const payload = { name: file.name, mimetype: file.type, datas: encoded };
            if (isSalesman) {
                await this.salesmanCall("upload_salesman_profile_document", profile.id, payload);
                await this.openSalesman(profile.id, profile.period, "documents");
            } else {
                await this.workshopCall("upload_workshop_profile_document", profile.id, payload);
                await this.openWorkshopWorker(profile.id, "documents", profile.period);
            }
        } catch (error) {
            profile.error = error.data?.message || error.message || _t("The document could not be uploaded.");
        } finally {
            profile.saving = false;
        }
    }

    async findSalesmanOption(kind, event) {
        const query = event.target.value.trim();
        const profile = this.state.salesman;
        const request = this.salesmanRequest;
        profile.options[kind] = [];
        if (query.length >= 2) {
            try {
                const options = await this.salesmanCall("search_salesman_workspace_options", kind, query);
                if (this.salesmanRequest === request && event.target.value.trim() === query) {
                    profile.options[kind] = options;
                }
            } catch {
                if (this.salesmanRequest === request) {
                    profile.error = _t("The lookup could not be loaded.");
                }
            }
        }
    }

    chooseSalesmanOption(kind, option) {
        const profile = this.state.salesman;
        const key = { contact: "partner", user: "user", product: "product", category: "category" }[kind];
        profile.draft[`${key}_id`] = option.id;
        profile.draft[`${key}_label`] = option.display_name;
        profile.options[kind] = [];
    }

    async saveSalesman() {
        const profile = this.state.salesman;
        if (profile.saving) {
            return;
        }
        profile.saving = true;
        profile.error = "";
        const request = this.salesmanRequest;
        try {
            const { name, phone, street, street2, city, zip, user_id, salary } = profile.draft;
            const values = { name, phone, street, street2, city, zip, user_id, salary };
            const commission = !profile.id && profile.draft.commission_mode !== "disabled"
                ? this.salesmanCommissionValues(profile.draft) : null;
            const id = await this.salesmanCall("save_salesman_workspace_profile", profile.id, values);
            if (this.salesmanRequest === request) {
                if (profile.id) {
                    return this.openSalesman(id, "month", "profile");
                }
                let commissionError = "";
                if (commission) {
                    try {
                        await this.salesmanCall("save_salesman_commission_request", id, commission);
                    } catch (error) {
                        commissionError = this.rpcErrorMessage(error, _t("The commission draft could not be created."));
                    }
                }
                const list = this.state.salesmen;
                list.query = "";
                list.offset = 0;
                const result = await this.openSalesmen(0);
                const visible = result?.rows?.some((row) => row.id === id);
                if (visible && !commissionError) {
                    this.notification.add(_t("Salesman saved and verified in the Salesmen list."), { type: "success" });
                } else if (visible && commissionError) {
                    this.notification.add(_t("Salesman saved and listed. Commission draft was not saved: ") + commissionError, {
                        type: "warning", sticky: true,
                    });
                } else {
                    const message = _t("Salesman was saved, but the refreshed Salesmen list did not confirm it. ")
                        + (list.errorMessage || (_t("Worker ID") + ` ${id}. `
                            + _t("Check the selected company and list access.")));
                    list.errorMessage = message;
                    this.notification.add(message, { type: "warning", sticky: true });
                }
            }
        } catch (error) {
            if (this.salesmanRequest === request) {
                profile.error = this.rpcErrorMessage(error, _t("The salesman profile could not be saved."));
            }
        } finally {
            profile.saving = false;
        }
    }

    openFinancialDetails(mode) {
        if (this.state.data && !this.state.loading) {
            this.state.page = mode;
            this.state.navOpen = false;
        }
    }

    closeFinancialDetails() {
        this.state.page = "dashboard";
    }

    toggleNavigation() {
        this.state.navOpen = !this.state.navOpen;
    }

    get activeSection() {
        const { openingShop, page, workshop } = this.state;
        if (openingShop) return "pos";
        if (page === "salesmen") return "salesman";
        if (page === "workers" || page === "workshopWorker") return workshop.role;
        return page;
    }

    async savePOSPaymentApproval(setting, event) {
        const checkbox = event.target;
        setting.saving = true;
        setting.error = "";
        try {
            setting.required = await this.orm.call("nx.commission.company.policy", "set_pos_payment_approval",
                [setting.company_id, checkbox.checked]);
        } catch (error) {
            checkbox.checked = setting.required;
            setting.error = this.rpcErrorMessage(error, _t("The POS payment policy could not be saved."));
        } finally {
            setting.saving = false;
        }
    }

    sidebarDisabled(key) {
        if (["dashboard", "salesman", "cutter", "tailor"].includes(key)) return false;
        if (key === "profit_loss") return this.state.loading || !this.state.data;
        if (key === "settings") return !this.state.data?.can_open_settings;
        return !this.destination(key);
    }

    async navigate(key) {
        if (key === "profit_loss") {
            return this.openFinancialDetails(key);
        }
        if (key === "dashboard") {
            this.salesmanRequest++;
            this.state.page = "dashboard";
            this.state.navOpen = false;
            return this.refresh();
        }
        if (key === "salesman") {
            return this.openSalesmen();
        }
        if (key === "cutter" || key === "tailor") {
            return this.openWorkers(key);
        }
        if (key === "settings") {
            if (!this.state.data?.can_open_settings) return;
            this.state.page = "settings";
            this.state.navOpen = false;
            const settings = this.state.settings;
            settings.loading = true;
            settings.error = false;
            settings.sections = [];
            try {
                settings.sections = await this.orm.call("nx.commission.company.policy", "get_owner_settings_sections",
                    [this.state.data.company_id]);
            } catch {
                settings.error = true;
            } finally {
                settings.loading = false;
            }
            return;
        }
        const menu = this.destination(key);
        if (!menu) return;
        if (key !== "pos") return this.menu.selectMenu(menu);
        this.state.openingShop = true;
        try {
            return await this.menu.selectMenu(menu);
        } finally {
            this.state.openingShop = false;
        }
    }

    openSettingsAction(shortcut) {
        if (!this.state.settings.sections.some((section) => section.actions.some((action) => action.id === shortcut.id))) {
            return;
        }
        return this.action.doAction(shortcut.id);
    }
}

registry.category("actions").add("nx_commission_owner_dashboard", OwnerDashboard);
