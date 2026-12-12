/** @odoo-module **/

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { KanbanHeader } from "@web/views/kanban/kanban_header";
import { KanbanRenderer } from "@web/views/kanban/kanban_renderer";
import { kanbanView } from "@web/views/kanban/kanban_view";

export class TailoringKanbanModel extends kanbanView.Model {
    load(params = {}) {
        // Only this board includes Cancelled; native active_test still hides archives.
        return super.load({
            ...params,
            context: { ...this.config.context, ...params.context, include_cancelled: true },
        });
    }
}

export class TailoringKanbanHeader extends KanbanHeader {
    static template = "nx_tailoring_management.KanbanHeader";

    get isStateGroup() {
        return this.group?.groupByField?.name === "state";
    }

    get stageKey() {
        return this.isStateGroup ? this.group.value : "";
    }

    get stageLabel() {
        if (!this.isStateGroup) return this.group.displayName;
        let name = this.group.displayName;
        switch (this.group.value) {
            case "pending": name = _t("Pending"); break;
            case "stitching": name = _t("Stitching"); break;
            case "done": name = _t("Stitched Suits"); break;
            case "delivered": name = _t("Delivered"); break;
            case "cancelled": name = _t("Cancelled"); break;
        }
        const count = this.group.count ?? (this.group.list ? this.group.list.count : 0);
        return count !== undefined && count !== null ? `${name} (${count})` : name;
    }
}

export class TailoringKanbanRenderer extends KanbanRenderer {
    static components = { ...KanbanRenderer.components, KanbanHeader: TailoringKanbanHeader };
}

registry.category("views").add("nx_tailoring_kanban", {
    ...kanbanView,
    Model: TailoringKanbanModel,
    Renderer: TailoringKanbanRenderer,
});
