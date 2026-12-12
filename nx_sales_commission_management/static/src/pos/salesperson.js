import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";
import { SalespersonPopup } from "./salesperson_popup";

function requiresSalesperson(pos, order) {
    return Boolean((order?.config || pos.config)?.nx_commission_enabled
        && order?.lines.some((line) => line.qty > 0)
        && !order.lines.some((line) => line.qty < 0 || line.refunded_orderline_id));
}

async function verifySalesperson(loadPreview, workerId, dialog) {
    try {
        const preview = await loadPreview(workerId);
        const quote = preview.quotes[workerId];
        if (quote && !quote.block_reason) {
            return true;
        }
        dialog.add(AlertDialog, {
            title: _t("Salesman verification required"),
            body: quote?.block_reason || _t("The selected Salesman is unavailable. Select another Salesman."),
        });
    } catch (error) {
        dialog.add(AlertDialog, {
            title: _t("Salesman verification required"),
            body: error.data?.arguments?.[0] || _t("The Salesman could not be verified. Check your connection and try again."),
        });
    }
    return false;
}

async function selectSalesperson(pos, order, dialog, force = false) {
    const config = order.config || pos.config;
    const workers = config.nx_commission_identity?.choices || [];
    const loadPreview = (workerId = false) => {
        const cart = order.lines.map((line) => ({
            product_id: line.product_id.id,
            qty: line.qty,
            price_unit: line.price_unit,
            discount: line.discount || 0,
            tax_ids: line.tax_ids.map((tax) => tax.id),
            refund: Boolean(line.refunded_orderline_id),
            reward_id: line.reward_id?.id || false,
        }));
        return pos.env.services.orm.silent.call("pos.config", "nx_preview_salesperson_commission",
            [[config.id], order.session_id.id, cart, order.fiscal_position_id?.id || false,
                order.partner_id?.id || false, workerId]);
    };
    if (!force && order.nx_salesperson_key) {
        return verifySalesperson(loadPreview, order.nx_salesperson_key, dialog);
    }
    if (!workers.length) {
        dialog.add(AlertDialog, {
            title: _t("Salesman required"),
            body: _t("No active Salesmen are configured for this POS company. Ask a manager to configure a Salesman before payment."),
        });
        return false;
    }
    const selectedId = await makeAwaitable(dialog, SalespersonPopup, {
        title: _t("Select Salesman"),
        workers,
        loadPreview,
        selectedId: order.nx_salesperson_key || undefined,
    });
    if (!selectedId || order.state !== "draft" || !await verifySalesperson(loadPreview, selectedId, dialog)) {
        return false;
    }
    order.update({ nx_salesperson_key: selectedId });
    return true;
}

patch(PosStore.prototype, {
    async pay(...args) {
        const order = this.getOrder();
        if (!order?.canPay()) {
            return super.pay(...args);
        }
        if (requiresSalesperson(this, order)
            && !await selectSalesperson(this, order, this.env.services.dialog)) {
            return;
        }
        return super.pay(...args);
    },

    async validateOrderFast(...args) {
        const order = this.getOrder();
        if (requiresSalesperson(this, order)
            && !await selectSalesperson(this, order, this.env.services.dialog)) {
            return;
        }
        return super.validateOrderFast(...args);
    },
});

patch(ControlButtons.prototype, {
    get nxSalespersonLabel() {
        const key = this.currentOrder?.nx_salesperson_key;
        const worker = this.pos.config.nx_commission_identity?.choices?.find((item) => item.id === key);
        return worker ? `${worker.reference} · ${worker.name}` : this.currentOrder?.nx_salesperson_label || _t("Salesman required");
    },
    async nxSelectSalesperson() {
        if (this.currentOrder?.state === "draft") {
            await selectSalesperson(this.pos, this.currentOrder, this.dialog, true);
        }
    },
});

patch(PaymentScreen.prototype, {
    get nxCanChangeSalesperson() {
        return this.currentOrder?.state === "draft" && requiresSalesperson(this.pos, this.currentOrder);
    },

    async nxChangeSalesperson() {
        if (this.nxCanChangeSalesperson && !this.pos.paymentTerminalInProgress) {
            await selectSalesperson(this.pos, this.currentOrder, this.dialog, true);
        }
    },

    async addNewPaymentLine(paymentMethod) {
        const order = this.currentOrder;
        if ((paymentMethod.use_payment_terminal || paymentMethod.payment_method_type === "qr_code")
            && requiresSalesperson(this.pos, order)
            && !await selectSalesperson(this.pos, order, this.dialog)) {
            return false;
        }
        return super.addNewPaymentLine(paymentMethod);
    },

    async sendPaymentRequest(line) {
        const order = line.pos_order_id;
        if (requiresSalesperson(this.pos, order) && !await selectSalesperson(this.pos, order, this.dialog)) {
            return;
        }
        return super.sendPaymentRequest(line);
    },
});

patch(OrderPaymentValidation.prototype, {
    async isOrderValid(...args) {
        if (requiresSalesperson(this.pos, this.order)
            && !await selectSalesperson(this.pos, this.order, this.pos.env.services.dialog)) {
            return false;
        }
        return super.isOrderValid(...args);
    },
});
