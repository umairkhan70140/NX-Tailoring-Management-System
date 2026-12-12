import { Component, onMounted, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";

export class SalespersonPopup extends Component {
    static template = "nx_sales_commission_management.SalespersonPopup";
    static components = { Dialog };
    static props = {
        workers: Array,
        loadPreview: Function,
        selectedId: { type: Number, optional: true },
        getPayload: Function,
        close: Function,
        title: { type: String, optional: true },
    };

    setup() {
        this.state = useState({ query: "", loading: true, preview: null });
        onMounted(async () => {
            try {
                this.state.preview = await this.props.loadPreview();
            } catch {
                this.state.preview = null;
            } finally {
                this.state.loading = false;
            }
        });
    }

    get filteredWorkers() {
        const query = this.state.query.trim().toLowerCase();
        if (!query) {
            return this.props.workers;
        }
        return this.props.workers.filter((worker) =>
            [worker.reference, worker.name, worker.phone]
                .some((value) => String(value || "").toLowerCase().includes(query))
        );
    }

    canSelect(worker) {
        const quote = this.state.preview?.quotes[worker.id];
        return worker.active && Boolean(quote) && !quote.block_reason;
    }

    approvalStatus(worker) {
        const quote = this.state.preview?.quotes[worker.id];
        if (!worker.active || (!this.state.loading && this.state.preview && !quote)) {
            return _t("Salesman unavailable");
        }
        if (!quote) {
            return this.state.loading ? _t("Verifying…") : _t("Verification unavailable");
        }
        if (quote.missing || quote.errors.length) {
            return _t("Commission approval pending");
        }
        if (quote.block_reason) {
            return _t("Not authorized");
        }
        return quote.eligible ? _t("Commission approved") : _t("Commission rate not required");
    }

    estimate(worker) {
        if (this.state.loading) {
            return _t("Estimating…");
        }
        const preview = this.state.preview;
        const quote = preview?.quotes[worker.id];
        if (!quote) {
            return _t("Estimate unavailable");
        }
        if (quote.block_reason) {
            return quote.block_reason;
        }
        if (!quote.eligible) {
            return _t("No eligible cart lines");
        }
        if (!quote.rates.length) {
            return quote.errors.join(" · ") || _t("No applicable approved rate");
        }
        const money = (value, decimals = preview.decimals) =>
            `${preview.currency} ${new Intl.NumberFormat(undefined, { maximumFractionDigits: decimals }).format(value)}`;
        const estimate = _t("%s estimated", money(quote.amount));
        const details = quote.rates.map((rate) => {
            if (rate.method === "percentage") {
                const percentage = new Intl.NumberFormat(undefined, {
                    style: "percent", maximumFractionDigits: 4,
                }).format(rate.value / 100);
                return _t("%s of %s net sales", percentage, money(rate.basis_amount));
            }
            const qty = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 }).format(rate.quantity);
            return _t("%s eligible × %s per unit", qty, money(rate.value, Math.max(preview.decimals, 4)));
        });
        if (quote.missing) {
            details.push(_t("Some lines have no applicable approved rate"));
        }
        details.push(...quote.errors);
        return [quote.rates.length > 1 ? _t("Mixed rates — %s", estimate) : estimate, ...details].join(" · ");
    }

    select(worker) {
        if (this.canSelect(worker)) {
            this.props.getPayload(worker.id);
            this.props.close();
        }
    }

    emptyMessage() {
        return this.state.query.trim() ? _t("No Salesmen match this search.") : _t("No active Salesmen are configured for this POS company.");
    }
}
