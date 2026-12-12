/** @odoo-module **/

import { NavBar } from "@web/webclient/navbar/navbar";
import { router } from "@web/core/browser/router";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { debounce } from "@web/core/utils/timing";
import { onWillDestroy, onWillUnmount, useExternalListener, useRef, useState } from "@odoo/owl";

const TAILORING_APP_XMLID = "nx_tailoring_management.menu_tailoring_root";
const DASHBOARD_MENU_XMLID = "nx_tailoring_management.menu_tailoring_dashboard";

const SECTION_ICON_MAP = {
    "nx_tailoring_management.menu_tailoring_dashboard": "dashboard",
    "nx_tailoring_management.menu_tailoring_orders": "orders",
    "nx_tailoring_management.menu_tailoring_customers": "customers",
    "nx_tailoring_management.menu_tailoring_workshop": "workshop",
    "nx_tailoring_management.menu_tailoring_reports": "reports",
    "nx_tailoring_management.menu_tailoring_config": "config",
};

function treeContainsMenu(node, targetId) {
    if (!node || !targetId) {
        return false;
    }
    if (node.id === targetId) {
        return true;
    }
    return (node.childrenTree || []).some((child) => treeContainsMenu(child, targetId));
}

function treeContainsAction(node, actionId) {
    if (!node || !actionId) {
        return false;
    }
    if (node.actionID === actionId) {
        return true;
    }
    return (node.childrenTree || []).some((child) => treeContainsAction(child, actionId));
}

patch(NavBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.orm = useService("orm");
        this.tailoringSearchRef = useRef("tailoringSearchRoot");
        this.tailoringState = useState({
            activeSectionId: null,
            searchQuery: "",
            searchOrders: [],
            searchCustomers: [],
            searchOpen: false,
            searchLoading: false,
            searchActiveIndex: -1,
            mobileDrawerOpen: false,
            mobileSearchOpen: false,
        });

        const debouncedSearch = debounce(this._performTailoringSearch.bind(this), 200);
        this._debouncedTailoringSearch = debouncedSearch;
        onWillDestroy(() => debouncedSearch.cancel());

        const syncActiveSection = () => this._syncTailoringActiveSection();
        this.env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", syncActiveSection);
        this.env.bus.addEventListener("MENUS:APP-CHANGED", syncActiveSection);
        onWillUnmount(() => {
            this.env.bus.removeEventListener("ACTION_MANAGER:UI-UPDATED", syncActiveSection);
            this.env.bus.removeEventListener("MENUS:APP-CHANGED", syncActiveSection);
        });

        useExternalListener(document, "click", (ev) => {
            if (!this.isTailoringApp) {
                return;
            }
            const rootEl = this.tailoringSearchRef.el;
            if (rootEl && !rootEl.contains(ev.target)) {
                this.tailoringState.searchOpen = false;
                this.tailoringState.searchActiveIndex = -1;
            }
        });

        useExternalListener(window, "keydown", (ev) => {
            if (ev.key === "Escape" && this.isTailoringApp) {
                this.tailoringState.searchOpen = false;
                this.tailoringState.searchActiveIndex = -1;
                this.tailoringState.mobileDrawerOpen = false;
            }
        });

        this._syncTailoringActiveSection();
    },

    get isTailoringApp() {
        return this.currentApp?.xmlid === TAILORING_APP_XMLID;
    },

    get tailoringSections() {
        return this.currentAppSections.map((section) => ({
            ...section,
            iconKey: SECTION_ICON_MAP[section.xmlid] || this._inferSectionIconKey(section),
        }));
    },

    get flatSearchResults() {
        return [...this.tailoringState.searchOrders, ...this.tailoringState.searchCustomers];
    },

    _inferSectionIconKey(section) {
        const name = (section.name || "").toLowerCase();
        if (name.includes("dashboard")) return "dashboard";
        if (name.includes("order")) return "orders";
        if (name.includes("customer")) return "customers";
        if (name.includes("workshop")) return "workshop";
        if (name.includes("report")) return "reports";
        if (name.includes("config")) return "config";
        return "dashboard";
    },

    _syncTailoringActiveSection() {
        if (!this.isTailoringApp) {
            return;
        }
        const sections = this.currentAppSections;
        if (!sections.length) {
            return;
        }
        const menuId = Number(router.current?.menu_id) || null;
        if (menuId) {
            const matchedByMenu = sections.find((s) => treeContainsMenu(s, menuId));
            if (matchedByMenu) {
                this.tailoringState.activeSectionId = matchedByMenu.id;
                return;
            }
        }
        const currentController = this.actionService.currentController;
        const actionId = currentController?.action?.id;
        const actionTag = currentController?.action?.tag;
        if (actionTag === "nx_tailoring_management.dashboard") {
            const dash = sections.find((s) => s.xmlid === DASHBOARD_MENU_XMLID);
            if (dash) {
                this.tailoringState.activeSectionId = dash.id;
                return;
            }
        }
        if (actionId) {
            const matchedByAction = sections.find((s) => treeContainsAction(s, actionId));
            if (matchedByAction) {
                this.tailoringState.activeSectionId = matchedByAction.id;
                return;
            }
        }
        if (!this.tailoringState.activeSectionId) {
            const dash = sections.find((s) => s.xmlid === DASHBOARD_MENU_XMLID) || sections[0];
            this.tailoringState.activeSectionId = dash?.id || null;
        }
    },

    isTailoringSectionActive(section) {
        if (this.tailoringState.activeSectionId) {
            return this.tailoringState.activeSectionId === section.id;
        }
        return section.xmlid === DASHBOARD_MENU_XMLID;
    },

    onNavBarDropdownItemSelection(menu) {
        if (this.isTailoringApp && menu) {
            const topSection = this.currentAppSections.find((s) => treeContainsMenu(s, menu.id));
            if (topSection) {
                this.tailoringState.activeSectionId = topSection.id;
            }
            this.tailoringState.mobileDrawerOpen = false;
        }
        return super.onNavBarDropdownItemSelection(...arguments);
    },

    onTailoringBrandClick() {
        const dash = this.currentAppSections.find((s) => s.xmlid === DASHBOARD_MENU_XMLID) || this.currentAppSections[0];
        if (dash) {
            this.onNavBarDropdownItemSelection(dash);
        }
    },

    toggleTailoringMobileDrawer() {
        this.tailoringState.mobileDrawerOpen = !this.tailoringState.mobileDrawerOpen;
    },

    closeTailoringMobileDrawer() {
        this.tailoringState.mobileDrawerOpen = false;
    },

    toggleTailoringMobileSearch() {
        this.tailoringState.mobileSearchOpen = !this.tailoringState.mobileSearchOpen;
        if (!this.tailoringState.mobileSearchOpen) {
            this.tailoringState.searchOpen = false;
        }
    },

    onTailoringSearchFocus() {
        if (this.tailoringState.searchQuery.trim().length > 0) {
            this.tailoringState.searchOpen = true;
        }
    },

    onTailoringSearchInput(ev) {
        const value = ev.target.value;
        this.tailoringState.searchQuery = value;
        this.tailoringState.searchActiveIndex = -1;
        if (!value.trim()) {
            this._debouncedTailoringSearch.cancel();
            this.tailoringState.searchOrders = [];
            this.tailoringState.searchCustomers = [];
            this.tailoringState.searchOpen = false;
            this.tailoringState.searchLoading = false;
            return;
        }
        this.tailoringState.searchOpen = true;
        this.tailoringState.searchLoading = true;
        this._debouncedTailoringSearch(value.trim());
    },

    async _performTailoringSearch(query) {
        try {
            const res = await this.orm.call("tailoring.order", "search_header_records", [query, 6]);
            if (this.tailoringState.searchQuery.trim() !== query) {
                return;
            }
            this.tailoringState.searchOrders = res?.orders || [];
            this.tailoringState.searchCustomers = res?.customers || [];
            this.tailoringState.searchOpen = true;
        } catch (err) {
            console.error("Tailoring header search failed:", err);
            this.tailoringState.searchOrders = [];
            this.tailoringState.searchCustomers = [];
        } finally {
            this.tailoringState.searchLoading = false;
        }
    },

    onTailoringSearchKeydown(ev) {
        const items = this.flatSearchResults;
        if (ev.key === "ArrowDown") {
            if (!items.length) return;
            ev.preventDefault();
            this.tailoringState.searchOpen = true;
            this.tailoringState.searchActiveIndex =
                (this.tailoringState.searchActiveIndex + 1) % items.length;
        } else if (ev.key === "ArrowUp") {
            if (!items.length) return;
            ev.preventDefault();
            this.tailoringState.searchOpen = true;
            this.tailoringState.searchActiveIndex =
                this.tailoringState.searchActiveIndex <= 0
                    ? items.length - 1
                    : this.tailoringState.searchActiveIndex - 1;
        } else if (ev.key === "Enter") {
            const item = items[this.tailoringState.searchActiveIndex] || items[0];
            if (item && this.tailoringState.searchOpen) {
                ev.preventDefault();
                this.onSelectSearchResult(item);
            }
        } else if (ev.key === "Escape") {
            this.tailoringState.searchOpen = false;
            this.tailoringState.searchActiveIndex = -1;
        }
    },

    async onSelectSearchResult(item) {
        this.tailoringState.searchOpen = false;
        this.tailoringState.searchActiveIndex = -1;
        this.tailoringState.mobileSearchOpen = false;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: item.res_model,
            res_id: item.id,
            views: [[false, "form"]],
            target: "current",
        });
    },
});
