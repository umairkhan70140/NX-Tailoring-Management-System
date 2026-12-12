/** @odoo-module **/

import { Component, onMounted, onWillStart, onWillUnmount, useEffect, useExternalListener, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const PERIOD_OPTIONS = [
    { key: "this_month", label: "This Month" },
    { key: "this_week", label: "This Week" },
    { key: "today", label: "Today" },
    { key: "this_year", label: "This Year" },
    { key: "all_time", label: "All Time" },
];

export class TailoringDashboard extends Component {
    static template = "nx_tailoring_management.Dashboard";
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.periodDropdownRef = useRef("periodDropdown");
        this.revenueChartRef = useRef("revenueChartCanvas");
        this.statusChartRef = useRef("statusChartCanvas");

        this.revenueChartInstance = null;
        this.statusChartInstance = null;
        this.chartLibLoaded = false;
        this._loadRequestId = 0;

        this.state = useState({
            period: "this_month",
            periodMenuOpen: false,
            loading: false,
            error: null,
            userName: "",
            currentDate: "",
            currencyCode: "USD",
            cards: [],
            workflowStages: [],
            revenueTrend: {
                labels: [],
                month_ranges: [],
                revenue: [],
                orders: [],
                currency_code: "USD",
                revenue_accessible: true,
            },
            statusDistribution: {
                total: 0,
                items: [],
            },
            quickActions: {
                can_create_order: true,
                can_create_customer: true,
                can_record_measurements: true,
                can_create_invoice: true,
                can_open_pos: true,
            },
            todaysDeliveries: {
                items: [],
                total_count: 0,
                domain: [],
            },
            tailorWorkload: {
                items: [],
                total_active_jobs: 0,
            },
            recentOrders: [],
            insights: {
                garments: [],
                styles: [],
                default_image_url: false,
            },
            insightsTab: "garments",
            selectedInsightImage: false,
            renderToken: 0,
        });

        useExternalListener(document, "click", (ev) => {
            const el = this.periodDropdownRef.el;
            if (el && !el.contains(ev.target)) {
                this.state.periodMenuOpen = false;
            }
        });

        useExternalListener(window, "keydown", (ev) => {
            if (ev.key === "Escape") {
                this.state.periodMenuOpen = false;
            }
        });

        onWillStart(async () => {
            await Promise.all([
                loadBundle("web.chartjs_lib").then(() => {
                    this.chartLibLoaded = true;
                }),
                this.loadDashboardData(),
            ]);
        });

        onMounted(() => {
            this._renderCharts();
        });

        useEffect(
            () => {
                this._renderCharts();
            },
            () => [this.state.renderToken]
        );

        onWillUnmount(() => {
            this._destroyCharts();
        });
    }

    get periodOptions() {
        return PERIOD_OPTIONS;
    }

    get currentPeriodLabel() {
        const found = PERIOD_OPTIONS.find((opt) => opt.key === this.state.period);
        return found ? found.label : "This Month";
    }

    async loadDashboardData() {
        const requestId = ++this._loadRequestId;
        this.state.loading = true;
        this.state.error = null;
        try {
            const data = await this.orm.call("tailoring.order", "get_dashboard_kpis", [
                this.state.period,
            ]);
            if (requestId !== this._loadRequestId) {
                return;
            }
            this.state.userName = data.user_name || "Admin";
            this.state.currentDate = data.current_date || "";
            this.state.currencyCode = data.currency_code || "USD";
            this.state.cards = data.cards || [];
            this.state.workflowStages = data.workflow_stages || [];
            this.state.revenueTrend = data.revenue_trend || this.state.revenueTrend;
            this.state.statusDistribution = data.status_distribution || { total: 0, items: [] };
            this.state.quickActions = data.quick_actions || this.state.quickActions;
            this.state.todaysDeliveries = data.todays_deliveries || { items: [], total_count: 0, domain: [] };
            this.state.tailorWorkload = data.tailor_workload || { items: [], total_active_jobs: 0 };
            this.state.recentOrders = data.recent_orders || [];
            this.state.insights = data.insights || { garments: [], styles: [], default_image_url: false };
            this.state.selectedInsightImage = this.state.insights.default_image_url || false;
            this.state.renderToken += 1;
        } catch (err) {
            if (requestId !== this._loadRequestId) {
                return;
            }
            console.error("Failed to load Tailoring Dashboard data:", err);
            this.state.error = "Unable to load dashboard metrics. Please try again.";
        } finally {
            if (requestId === this._loadRequestId) {
                this.state.loading = false;
            }
        }
    }

    _destroyCharts() {
        if (this.revenueChartInstance) {
            this.revenueChartInstance.destroy();
            this.revenueChartInstance = null;
        }
        if (this.statusChartInstance) {
            this.statusChartInstance.destroy();
            this.statusChartInstance = null;
        }
    }

    _renderCharts() {
        if (!this.chartLibLoaded || typeof window.Chart === "undefined") {
            return;
        }
        this._renderRevenueChart();
        this._renderStatusChart();
    }

    _renderRevenueChart() {
        const canvas = this.revenueChartRef.el;
        if (!canvas) {
            return;
        }
        if (this.revenueChartInstance) {
            this.revenueChartInstance.destroy();
            this.revenueChartInstance = null;
        }

        const trend = this.state.revenueTrend;
        const labels = trend.labels || [];
        const revenueData = trend.revenue || [];
        const ordersData = trend.orders || [];
        const currencyCode = trend.currency_code || this.state.currencyCode || "USD";

        const ctx = canvas.getContext("2d");
        this.revenueChartInstance = new window.Chart(ctx, {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        type: "line",
                        label: "Orders",
                        data: ordersData,
                        yAxisID: "y1",
                        borderColor: "#f0dbb2",
                        backgroundColor: "#ffffff",
                        borderWidth: 2.5,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                        pointBackgroundColor: "#ffffff",
                        pointBorderColor: "#d9b372",
                        pointBorderWidth: 2,
                        tension: 0.25,
                        order: 1,
                    },
                    {
                        type: "bar",
                        label: "Revenue",
                        data: revenueData,
                        yAxisID: "y",
                        backgroundColor: "#b8862b",
                        hoverBackgroundColor: "#9f701f",
                        borderRadius: { topLeft: 5, topRight: 5, bottomLeft: 0, bottomRight: 0 },
                        borderSkipped: false,
                        barPercentage: 0.56,
                        categoryPercentage: 0.78,
                        order: 2,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    mode: "index",
                    intersect: false,
                },
                onClick: (_event, elements) => {
                    if (elements && elements.length > 0) {
                        const hit = elements[0];
                        const range = (trend.month_ranges || [])[hit.index];
                        if (!range) {
                            return;
                        }
                        if (hit.datasetIndex === 1) {
                            this.openInvoicesForMonth(range);
                        } else {
                            this.openOrdersForMonth(range);
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false,
                    },
                    tooltip: {
                        backgroundColor: "#3d2614",
                        titleColor: "#ffffff",
                        bodyColor: "#faf4e8",
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {
                            label: (context) => {
                                if (context.dataset.yAxisID === "y") {
                                    const val = Math.round(context.parsed.y || 0).toLocaleString();
                                    return ` Revenue: ${currencyCode} ${val}`;
                                }
                                return ` Orders: ${context.parsed.y || 0}`;
                            },
                        },
                    },
                },
                scales: {
                    x: {
                        grid: {
                            display: false,
                        },
                        border: {
                            color: "#e6dac6",
                        },
                        ticks: {
                            color: "#5d4a39",
                            font: { size: 11, weight: "500" },
                        },
                    },
                    y: {
                        type: "linear",
                        position: "left",
                        beginAtZero: true,
                        suggestedMax: 100,
                        title: {
                            display: true,
                            text: `Revenue (${currencyCode})`,
                            color: "#5d4a39",
                            font: { size: 10.5, weight: "600" },
                        },
                        grid: {
                            color: "#f0e7d8",
                        },
                        border: {
                            display: false,
                        },
                        ticks: {
                            color: "#6d5c4e",
                            font: { size: 10.5 },
                            callback: (val) => Number(val).toLocaleString(),
                        },
                    },
                    y1: {
                        type: "linear",
                        position: "right",
                        beginAtZero: true,
                        suggestedMax: 10,
                        title: {
                            display: true,
                            text: "Orders",
                            color: "#5d4a39",
                            font: { size: 10.5, weight: "600" },
                        },
                        grid: {
                            drawOnChartArea: false,
                        },
                        border: {
                            display: false,
                        },
                        ticks: {
                            color: "#6d5c4e",
                            font: { size: 10.5 },
                            precision: 0,
                        },
                    },
                },
            },
        });
    }

    _renderStatusChart() {
        const canvas = this.statusChartRef.el;
        if (!canvas) {
            return;
        }
        if (this.statusChartInstance) {
            this.statusChartInstance.destroy();
            this.statusChartInstance = null;
        }

        const dist = this.state.statusDistribution || { total: 0, items: [] };
        const items = dist.items || [];
        const hasData = (dist.total || 0) > 0;

        const dataValues = hasData ? items.map((i) => i.count) : [1];
        const bgColors = hasData ? items.map((i) => i.color) : ["#efe6d6"];
        const labels = hasData ? items.map((i) => i.label) : ["No Orders"];

        const ctx = canvas.getContext("2d");
        this.statusChartInstance = new window.Chart(ctx, {
            type: "doughnut",
            data: {
                labels,
                datasets: [
                    {
                        data: dataValues,
                        backgroundColor: bgColors,
                        borderColor: "#ffffff",
                        borderWidth: hasData ? 2 : 0,
                        hoverOffset: hasData ? 4 : 0,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                onClick: (_event, elements) => {
                    if (hasData && elements && elements.length > 0) {
                        const idx = elements[0].index;
                        const stageItem = items[idx];
                        if (stageItem) {
                            this.openStageOrders(stageItem);
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false,
                    },
                    tooltip: {
                        enabled: hasData,
                        backgroundColor: "#3d2614",
                        titleColor: "#ffffff",
                        bodyColor: "#faf4e8",
                        padding: 9,
                        cornerRadius: 8,
                        callbacks: {
                            label: (context) => {
                                const item = items[context.dataIndex];
                                if (!item) return "";
                                return ` ${item.label}: ${item.count} (${item.percentage_display})`;
                            },
                        },
                    },
                },
            },
        });
    }

    togglePeriodMenu() {
        this.state.periodMenuOpen = !this.state.periodMenuOpen;
    }

    async selectPeriod(periodKey) {
        this.state.periodMenuOpen = false;
        if (this.state.period === periodKey) {
            return;
        }
        this.state.period = periodKey;
        await this.loadDashboardData();
    }

    async openStageOrders(stage) {
        if (!stage) return;
        const domain = stage.domain || [["id", "in", stage.order_ids || []]];
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `${stage.label} Orders`,
            res_model: "tailoring.order",
            views: [[false, "list"], [false, "kanban"], [false, "form"]],
            domain,
            target: "current",
        });
    }

    async openInvoicesForMonth(range) {
        if (!range) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `Posted Invoices — ${range.label}`,
            res_model: "account.move",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"],
                ["tailoring_order_id", "!=", false],
                ["invoice_date", ">=", range.start],
                ["invoice_date", "<=", range.end],
            ],
            target: "current",
        });
    }

    async openOrdersForMonth(range) {
        if (!range) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `Tailoring Orders — ${range.label}`,
            res_model: "tailoring.order",
            views: [[false, "list"], [false, "kanban"], [false, "form"]],
            domain: [
                ["state", "!=", "cancelled"],
                ["order_date", ">=", range.start],
                ["order_date", "<=", range.end],
            ],
            target: "current",
        });
    }

    async onCardClick(card) {
        if (!card) return;
        if (card.key === "active_customers") {
            await this.actionService.doAction("nx_tailoring_management.action_tailoring_customers");
            return;
        }
        if (card.key === "orders_in_stitching") {
            await this.actionService.doAction({
                type: "ir.actions.act_window",
                name: "Orders in Stitching",
                res_model: "tailoring.order",
                views: [[false, "kanban"], [false, "list"], [false, "form"]],
                domain: [["state", "=", "stitching"]],
                target: "current",
            });
            return;
        }
        if (card.key === "pending_deliveries") {
            await this.actionService.doAction({
                type: "ir.actions.act_window",
                name: "Pending Deliveries",
                res_model: "tailoring.order",
                views: [[false, "list"], [false, "kanban"], [false, "form"]],
                domain: [["state", "in", ["pending", "stitching", "done"]]],
                target: "current",
            });
            return;
        }
        if (card.key === "delivered_today") {
            await this.actionService.doAction({
                type: "ir.actions.act_window",
                name: "Delivered Orders",
                res_model: "tailoring.order",
                views: [[false, "list"], [false, "kanban"], [false, "form"]],
                domain: [["state", "=", "delivered"]],
                target: "current",
            });
            return;
        }
        await this.actionService.doAction("nx_tailoring_management.action_tailoring_order");
    }

    // Phase 4 Quick Actions
    async onQuickNewOrder() {
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "New Tailoring Order",
            res_model: "tailoring.order",
            views: [[false, "form"]],
            target: "current",
        });
    }

    async onQuickAddCustomer() {
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "New Customer",
            res_model: "res.partner",
            views: [[false, "form"]],
            context: { default_is_tailoring_customer: true },
            target: "current",
        });
    }

    async onQuickRecordMeasurements() {
        await this.actionService.doAction("nx_tailoring_management.action_measurement_type");
    }

    async onQuickCreateInvoice() {
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Orders Ready for Invoicing",
            res_model: "tailoring.order",
            views: [[false, "list"], [false, "form"]],
            domain: [["state", "!=", "cancelled"], ["invoice_id", "=", false]],
            target: "current",
        });
    }

    async onQuickOpenPos() {
        try {
            const action = await this.orm.call("tailoring.order", "action_open_pos", []);
            if (action) {
                await this.actionService.doAction(action);
            }
        } catch (err) {
            console.error("Failed to open POS:", err);
            this.state.error = "Point of Sale is unavailable or you lack POS access.";
        }
    }

    // Phase 4 Drill-Downs
    async openOrderForm(orderId) {
        if (!orderId) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "tailoring.order",
            res_id: orderId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openCustomerForm(partnerId) {
        if (!partnerId) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "res.partner",
            res_id: partnerId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openAllTodaysDeliveries() {
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Today's Deliveries",
            res_model: "tailoring.order",
            views: [[false, "list"], [false, "kanban"], [false, "form"]],
            domain: this.state.todaysDeliveries.domain || [["state", "!=", "cancelled"]],
            target: "current",
        });
    }

    async openTailorRecord(tailorId) {
        if (!tailorId) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "tailoring.tailor",
            res_id: tailorId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openTailorJobs(tailor) {
        if (!tailor) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `${tailor.name} — Active Jobs`,
            res_model: "tailoring.order.line",
            views: [[false, "list"], [false, "form"]],
            domain: tailor.jobs_domain || [["tailor_id", "=", tailor.tailor_id]],
            target: "current",
        });
    }

    async openAllTailors() {
        await this.actionService.doAction("nx_tailoring_management.action_tailoring_tailor");
    }

    async openAllOrders() {
        await this.actionService.doAction("nx_tailoring_management.action_tailoring_order");
    }

    setInsightsTab(tab) {
        this.state.insightsTab = tab;
    }

    onHoverGarmentInsight(garment) {
        if (garment && garment.image_url) {
            this.state.selectedInsightImage = garment.image_url;
        }
    }

    async openInsightLines(item, titlePrefix) {
        if (!item || !item.domain) return;
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `${titlePrefix}: ${item.name}`,
            res_model: "tailoring.order.line",
            views: [[false, "list"], [false, "form"]],
            domain: item.domain,
            target: "current",
        });
    }
}

registry.category("actions").add("nx_tailoring_management.dashboard", TailoringDashboard);
