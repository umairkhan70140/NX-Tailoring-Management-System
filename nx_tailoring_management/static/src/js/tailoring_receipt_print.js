/** @odoo-module **/

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";

// One pending document per copy/order, shared by repeated client actions.
const pendingPrints = new Map();

export function printTailoringReceipt(env, action) {
    const { url, close_after_print: closeAfterPrint } = action.params || {};
    if (!url) return;
    if (pendingPrints.has(url)) return pendingPrints.get(url);

    const operation = new Promise((resolve, reject) => {
        const iframe = document.createElement("iframe");
        iframe.className = "tailoring-print-frame";
        iframe.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;";
        let started = false;
        const cleanup = () => { clearTimeout(loadTimeout); iframe.remove(); };
        const fail = (error) => { cleanup(); reject(error); };
        const loadTimeout = setTimeout(() => fail(new Error(_t("The receipt could not be loaded. Please try again."))), 60000);
        iframe.onerror = () => fail(new Error(_t("The receipt could not be loaded. Please try again.")));
        iframe.onload = async () => {
            if (started) return;
            started = true;
            try {
                const doc = iframe.contentDocument;
                if (doc?.body?.dataset.tailoringReceiptReady !== "1") {
                    throw new Error(_t("The receipt could not be generated. Please check your access and try again."));
                }
                if (doc.fonts) await doc.fonts.ready;
                clearTimeout(loadTimeout);
                const win = iframe.contentWindow;
                // Keep this copy locked until the native print dialog finishes
                // (including cancellation), so a double click cannot print twice.
                win.addEventListener("afterprint", () => { cleanup(); resolve(); }, { once: true });
                win.focus();
                win.print();
                if (closeAfterPrint) {
                    await env.services.action.doAction({ type: "ir.actions.act_window_close" });
                }
            } catch (error) { fail(error); }
        };
        iframe.src = url;
        document.body.appendChild(iframe);
    }).catch(error => {
        env.services.notification.add(error.message || _t("Unable to print this receipt."), { type: "danger" });
    }).finally(() => pendingPrints.delete(url));
    pendingPrints.set(url, operation);
    return operation;
}

registry.category("actions").add("tailoring_print_receipt", printTailoringReceipt);
