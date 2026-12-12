import { Component, onWillStart, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";

const MODEL = "nx.commission.company.policy";

function money(bucket, amount) {
    if (amount === null || amount === undefined) {
        return _t("Not Available");
    }
    return new Intl.NumberFormat(undefined, {
        style: "currency", currency: bucket.currency, currencyDisplay: "code",
        minimumFractionDigits: bucket.decimals, maximumFractionDigits: bucket.decimals,
    }).format(amount);
}

class ProfitTransaction extends Component {
    static template = "nx_sales_commission_management.ProfitTransaction";
    static components = { Dialog };
    static props = { close: Function, row: Object };

    setup() {
        this.action = useService("action");
    }

    money(amount) {
        return money(this.props.row, amount);
    }

    openSource() {
        const { model, record_id: res_id } = this.props.row;
        return this.action.doAction({
            type: "ir.actions.act_window", res_model: model, res_id,
            views: [[false, "form"]], target: "current",
        });
    }
}

export class ProfitDetails extends Component {
    static template = "nx_sales_commission_management.ProfitDetails";
    static props = { company: Number, companies: Array, back: Function, downloadCsv: Function };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = useState({
            company: this.props.company, period: "month", start: "", end: "",
            source: "all", search: "", query: "", sort: "date", descending: true,
            loading: false, exporting: false, error: "", report: null,
        });
        this.request = 0;
        this.periods = [
            ["today", _t("Today")], ["week", _t("Week")], ["month", _t("Month")],
            ["year", _t("Year")], ["custom", _t("Custom Date Range")],
        ];
        this.tabs = [
            ["all", _t("All Transactions")], ["pos", _t("POS Sales")],
            ["tailoring", _t("Tailoring / Stitching")], ["gain", _t("Profit History")],
            ["loss_history", _t("Loss History")], ["expenses", _t("Expenses")], ["income", _t("Posted Income")],
        ];
        onWillStart(() => this.load());
    }

    get range() {
        const { company, period, start, end } = this.state;
        return [company, period, start || null, end || null];
    }

    get filters() {
        const { source, query, sort, descending } = this.state;
        return [...this.range, source, query, sort, descending];
    }

    async load(page = 1) {
        const request = ++this.request;
        this.state.error = "";
        if (this.state.period === "custom" && (!this.state.start || !this.state.end || this.state.start > this.state.end)) {
            this.state.error = _t("Select a valid start and end date.");
            this.state.report = null;
            this.state.loading = false;
            return;
        }
        this.state.loading = true;
        try {
            const report = await this.orm.call(MODEL, "get_owner_profit_report", [...this.filters, page, true, "combined"]);
            if (request === this.request) this.state.report = report;
        } catch (error) {
            if (request === this.request) {
                this.state.report = null;
                this.state.error = error.data?.message || _t("Profit & Loss could not be loaded.");
            }
        } finally {
            if (request === this.request) this.state.loading = false;
        }
    }

    setPeriod(period) {
        if (period === "custom" && this.state.report) {
            this.state.start = this.state.report.date_from;
            this.state.end = this.state.report.date_to;
        }
        this.state.period = period;
        return this.load();
    }

    update(key, value) {
        if (key === "source" && this.isAccountingSource(value)) {
            this.state.sort = "date";
            this.state.descending = true;
        }
        this.state[key] = value;
        return this.load();
    }

    isAccountingSource(source) {
        return source.startsWith("mapped_") || ["expenses", "income", "other_income", "operating", "depreciation", "cost_of_revenue"].includes(source);
    }

    search() {
        return this.update("query", this.state.search.trim());
    }

    sortBy(key) {
        this.state.descending = key === this.state.sort ? !this.state.descending : true;
        return this.update("sort", key);
    }

    money(bucket, value) {
        return money(bucket, value);
    }

    percentage(value) {
        return value === null ? _t("Not Available") : `${new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value)}%`;
    }

    get resultLabel() {
        const total = this.state.report?.accounting.net;
        if (total === null || total === undefined) return _t("Net Result");
        return total > 0 ? _t("Net Profit") : total < 0 ? _t("Net Loss") : _t("Break-even");
    }

    get chart() {
        const series = this.state.report.chart;
        const max = Math.max(0, ...series.flatMap((month) => [month.revenue, month.cost]));
        return max ? series.map((month) => ({
            ...month,
            label: new Intl.DateTimeFormat(undefined, { month: "short", timeZone: "UTC" })
                .format(new Date(month.month + "T00:00:00Z")),
            revenueHeight: 100 * month.revenue / max,
            costHeight: 100 * month.cost / max,
        })) : [];
    }

    shiftMonth(direction) {
        const date = new Date(this.state.report.date_to + "T00:00:00Z");
        const first = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + direction, 1));
        const last = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0));
        Object.assign(this.state, {
            period: "custom", start: first.toISOString().slice(0, 10), end: last.toISOString().slice(0, 10),
        });
        return this.load();
    }

    openBreakdown(line) {
        const report = this.state.report;
        if (line.key.startsWith("ledger_")) {
            return this.action.doAction({
                type: "ir.actions.act_window", name: line.label, res_model: "nx.commission.earning",
                views: [[false, "list"], [false, "form"]], domain: [
                    ["company_id", "=", this.state.company], ["operation", "=", line.key.slice(7)],
                    ["earning_date", ">=", report.date_from], ["earning_date", "<=", report.date_to],
                    ["state", "=", "posted"], "|", ["kind", "=", "work"], ["request_id.state", "=", "approved"],
                ],
            });
        }
        if (line.key === "salary") {
            const from = new Date(report.date_from + "T00:00:00Z");
            const through = new Date(report.date_to + "T00:00:00Z");
            if (from.getUTCDate() !== 1) from.setUTCMonth(from.getUTCMonth() + 1, 1);
            through.setUTCDate(through.getUTCDate() + 1);
            through.setUTCDate(1);
            return this.action.doAction({
                type: "ir.actions.act_window", name: line.label, res_model: "nx.commission.settlement",
                views: [[false, "list"], [false, "form"]], domain: [
                    ["company_id", "=", this.state.company], ["state", "in", ["approved", "partial", "paid"]],
                    ["month", ">=", from.toISOString().slice(0, 10)], ["month", "<", through.toISOString().slice(0, 10)],
                ],
            });
        }
        if (line.source) return this.update("source", line.source);
    }

    async openTransaction(row) {
        const request = this.request;
        const [company, period, start, end] = this.range;
        try {
            const detail = await this.orm.call(MODEL, "get_owner_profit_detail",
                [company, row.source, row.id, period, start, end, "combined"]);
            if (request === this.request) this.dialog.add(ProfitTransaction, { row: detail });
        } catch (error) {
            this.notification.add(error.data?.message || _t("The transaction is unavailable."), { type: "warning" });
        }
    }

    async exportReport(format) {
        this.state.exporting = true;
        const { date_from, date_to } = this.state.report;
        const filename = `profit-loss-${this.state.company}-${date_from}-${date_to}.${format}`;
        try {
            if (format === "csv") {
                const rows = await this.orm.call(MODEL, "get_owner_profit_export", [...this.filters, "combined"]);
                const safe = rows.map((row) => row.map((value) =>
                    typeof value === "string" && /^[\s\uFEFF]*[=+@-]|^[\t\r\n]/.test(value) ? "'" + value : value
                ));
                this.props.downloadCsv(filename, safe);
            } else {
                const result = await this.orm.call(MODEL, "get_owner_profit_file", [...this.filters, format]);
                const mime = format === "pdf" ? "application/pdf" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
                const url = URL.createObjectURL(new Blob(
                    [Uint8Array.from(atob(result.data), (character) => character.charCodeAt(0))], { type: mime }
                ));
                const link = document.createElement("a");
                link.href = url;
                link.download = filename;
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
            }
        } catch (error) {
            this.notification.add(error.data?.message || _t("The export could not be generated."), { type: "danger" });
        } finally {
            this.state.exporting = false;
        }
    }
}
