/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

/**
 * Dashboard de conciliación.
 * - Con params.carga_id muestra la foto de una carga del historial.
 * - Sin carga_id muestra el estado actual (incluye pagos recibidos por aviso).
 * Los datos vienen de sudcorp.carga.get_dashboard (Python) y los gráficos
 * se dibujan con Chart.js, la misma librería que usan las vistas de Odoo.
 */
export class SudcorpDashboard extends Component {
    static template = "sudcorp_conciliacion.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = useState({ data: null });
        this.canvasEstados = useRef("canvasEstados");
        this.canvasEmpresas = useRef("canvasEmpresas");
        this.canvasMonedas = useRef("canvasMonedas");
        this.charts = [];
        const params = this.props.action?.params || {};
        this.cargaId = params.carga_id || false;

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            this.state.data = await this.orm.call("sudcorp.carga", "get_dashboard", [this.cargaId]);
        });
        onMounted(() => this.dibujarGraficos());
        onWillUnmount(() => this.charts.forEach((c) => c.destroy()));
    }

    // ---------------------------------------------------------------- formato
    dinero(valor, moneda) {
        try {
            return new Intl.NumberFormat("es-EC", {
                style: "currency", currency: moneda, maximumFractionDigits: moneda === "COP" ? 0 : 2,
            }).format(valor || 0);
        } catch {
            return `${moneda} ${(valor || 0).toFixed(2)}`;
        }
    }

    claseEstado(estado) {
        return {
            "Pagada": "text-bg-success",
            "Pago parcial": "text-bg-warning",
            "Pendiente": "text-bg-secondary",
            "Pago en exceso": "sudcorp_badge_exceso",
            "Observada": "text-bg-danger",
        }[estado] || "text-bg-light";
    }

    claseAviso(resultado) {
        return { aceptado: "text-bg-success", duplicado: "text-bg-warning", rechazado: "text-bg-danger" }[resultado];
    }

    get alertas() {
        return this.state.data.facturas.filter((f) => !["Pagada", "Pendiente"].includes(f.estado));
    }

    get pendientes() {
        return this.state.data.facturas.filter((f) => f.saldo > 0.005);
    }

    // ---------------------------------------------------------------- gráficos
    dibujarGraficos() {
        const Chart = window.Chart;
        const d = this.state.data;
        if (!Chart || !d || !d.facturas.length) {
            return;
        }
        const colores = Object.fromEntries(d.estados.map((e) => [e.estado, e.color]));

        // 1. Dona: facturas por estado
        this.charts.push(new Chart(this.canvasEstados.el, {
            type: "doughnut",
            data: {
                labels: d.estados.map((e) => e.estado),
                datasets: [{ data: d.estados.map((e) => e.cantidad), backgroundColor: d.estados.map((e) => e.color) }],
            },
            options: { maintainAspectRatio: false, plugins: { legend: { position: "right" } }, cutout: "60%" },
        }));

        // 2. Barras apiladas: estado de las facturas por empresa
        this.charts.push(new Chart(this.canvasEmpresas.el, {
            type: "bar",
            data: {
                labels: d.empresas.map((e) => e.empresa),
                datasets: d.estados.map((e) => ({
                    label: e.estado,
                    data: d.empresas.map((emp) => emp.conteo[e.estado] || 0),
                    backgroundColor: colores[e.estado],
                })),
            },
            options: {
                maintainAspectRatio: false, indexAxis: "y",
                scales: { x: { stacked: true, ticks: { precision: 0 } }, y: { stacked: true } },
                plugins: { legend: { position: "bottom" } },
            },
        }));

        // 3. % cobrado de lo facturado, por moneda (comparable aunque las monedas sean distintas)
        this.charts.push(new Chart(this.canvasMonedas.el, {
            type: "bar",
            data: {
                labels: d.monedas.map((m) => m.moneda),
                datasets: [
                    { label: "% cobrado", data: d.monedas.map((m) => m.porcentaje), backgroundColor: "#28a745" },
                    {
                        label: "% pendiente",
                        data: d.monedas.map((m) => m.facturado ? Math.round(1000 * m.saldo_pendiente / m.facturado) / 10 : 0),
                        backgroundColor: "#dc3545",
                    },
                ],
            },
            options: {
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, ticks: { callback: (v) => `${v}%` } } },
                plugins: { legend: { position: "bottom" } },
            },
        }));
    }

    // ---------------------------------------------------------------- acciones
    abrirCarga(cargaId) {
        this.actionService.doAction({
            type: "ir.actions.client", tag: "sudcorp_dashboard",
            name: "Dashboard", params: { carga_id: cargaId },
        });
    }

    verActual() {
        this.actionService.doAction({ type: "ir.actions.client", tag: "sudcorp_dashboard", name: "Dashboard" });
    }

    nuevaCarga() {
        this.actionService.doAction("sudcorp_conciliacion.action_importar");
    }

    verHistorial() {
        this.actionService.doAction("sudcorp_conciliacion.action_carga");
    }

    abrirRegistroCarga() {
        this.actionService.doAction({
            type: "ir.actions.act_window", res_model: "sudcorp.carga", res_id: this.cargaId,
            views: [[false, "form"]],
        });
    }

    descargarResultado() {
        const url = this.cargaId
            ? `/web/content?model=sudcorp.carga&id=${this.cargaId}&field=resultado_csv&filename=resultado.csv&download=true`
            : "/sudcorp/resultado.csv";
        this.actionService.doAction({ type: "ir.actions.act_url", url, target: "download" });
    }
}

registry.category("actions").add("sudcorp_dashboard", SudcorpDashboard);
