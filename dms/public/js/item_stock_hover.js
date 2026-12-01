// ---------------------------------------------------------------------------
// Item stock hover: show stock per warehouse and inventory dimension
// (Rack, Shelf, ...) when the user hovers the Item Code cell in the Items grid.
// Used by Sales Invoice, Sales Order and Delivery Note (see doctype_js in hooks.py).
// ---------------------------------------------------------------------------
// Each doctype_js file runs in the global scope, so keep everything inside this
// object to allow the file to load on more than one form in a session.
window.dms_item_stock_hover ??= (() => {
	const item_stock_hover = {
		cache: new Map(),
		CACHE_TTL_MS: 60 * 1000,
		HOVER_DELAY_MS: 300,
		timer: null,
		cell: null, // item_code cell the popover belongs to
	};

	function setup_item_stock_hover(frm) {
		const grid_wrapper = frm.fields_dict.items?.grid?.wrapper;
		if (!grid_wrapper || grid_wrapper.data("dms-stock-hover")) return;
		grid_wrapper.data("dms-stock-hover", true);
		inject_item_stock_hover_style();

		// Match only the grid column; the input and control inside it carry the same data-fieldname.
		const cell_selector = '.grid-row .grid-static-col[data-fieldname="item_code"]';
		grid_wrapper.on("mouseenter", cell_selector, function () {
			if (item_stock_hover.cell === this) return;

			const row = get_hovered_item_row(frm, $(this));
			if (!row?.item_code) return;

			hide_item_stock_popover();
			const cell = this;
			item_stock_hover.timer = setTimeout(() => show_item_stock_popover(frm, cell, row), item_stock_hover.HOVER_DELAY_MS);
		});
		grid_wrapper.on("mouseleave", cell_selector, hide_item_stock_popover);
		// Item has "Show Preview Popup" on, so Frappe's link preview (bound on document.body)
		// would open a second popup on this cell. Keep mouseover from reaching it.
		grid_wrapper.on("mouseover", cell_selector, (e) => e.stopPropagation());
		grid_wrapper.on("click", hide_item_stock_popover);
		frappe.router.on("change", hide_item_stock_popover);
	}

	function get_hovered_item_row(frm, $cell) {
		const name = $cell.closest(".grid-row").attr("data-name");
		const child_doctype = frm.fields_dict.items.grid.doctype;
		return name ? locals[child_doctype]?.[name] : null;
	}

	async function show_item_stock_popover(frm, cell, row) {
		item_stock_hover.cell = cell;

		const data = await fetch_item_stock(row.item_code, frm.doc.company);
		// The user may have moved to another cell while the request was running.
		if (item_stock_hover.cell !== cell || !data) return;

		const $cell = $(cell);
		$cell.popover({
			html: true,
			sanitize: false,
			trigger: "manual",
			placement: "right",
			fallbackPlacement: ["bottom", "top", "left"],
			container: "body",
			customClass: "dms-stock-popover",
			title: render_stock_popover_title(data),
			content: render_stock_popover_body(data, row),
		});
		$cell.popover("show");

		// Close as soon as the pointer is outside the cell. This also covers a grid
		// re-render, where the old cell is removed and gets no mouseleave.
		$(document).on("mousemove.dms_stock_hover", (e) => {
			if (!cell.isConnected || !cell.contains(e.target)) hide_item_stock_popover();
		});
		$(document).on("keydown.dms_stock_hover", hide_item_stock_popover);
		window.addEventListener("scroll", hide_item_stock_popover, true);
	}

	function hide_item_stock_popover() {
		clearTimeout(item_stock_hover.timer);
		$(document).off(".dms_stock_hover");
		window.removeEventListener("scroll", hide_item_stock_popover, true);

		const cell = item_stock_hover.cell;
		item_stock_hover.cell = null;
		if (cell) $(cell).popover("dispose");
	}

	async function fetch_item_stock(item_code, company) {
		const key = `${item_code}::${company || ""}`;
		const cached = item_stock_hover.cache.get(key);
		if (cached && Date.now() - cached.at < item_stock_hover.CACHE_TTL_MS) return cached.data;

		try {
			const r = await frappe.call({
				method: "dms.api.item_stock_hover.get_item_stock_breakdown",
				type: "GET",
				args: { item_code, company },
			});
			item_stock_hover.cache.set(key, { at: Date.now(), data: r.message });
			return r.message;
		} catch (e) {
			return null;
		}
	}

	function render_stock_popover_title(data) {
		const esc = frappe.utils.escape_html;
		return `${esc(data.item_code)} <span class="text-muted">· ${esc(data.item_name || "")} (${esc(data.stock_uom || "")})</span>`;
	}

	function render_stock_popover_body(data, row) {
		return render_row_dimensions(data.accounting_dimensions, row) + render_stock_table(data, row);
	}

	function render_row_dimensions(dimensions, row) {
		const esc = frappe.utils.escape_html;
		const pills = dimensions
			.filter((d) => row[d.fieldname])
			.map((d) => `<span class="dms-stock-dim"><span class="text-muted">${esc(__(d.label))}:</span> ${esc(row[d.fieldname])}</span>`)
			.join("");
		return pills ? `<div class="dms-stock-dims">${pills}</div>` : "";
	}

	function render_stock_table(data, row) {
		if (!data.warehouses.length) {
			return `<div class="text-muted">${__("No stock")}</div>`;
		}

		const esc = frappe.utils.escape_html;
		const qty = (v) => format_number(v, null, 2);
		const dims = data.inventory_dimensions;
		const colspan = dims.length + 1;

		const body = data.warehouses
			.map((wh) => {
				const is_row_wh = wh.warehouse === row.warehouse;
				const lines = (wh.breakdown.length ? wh.breakdown : [{ qty: wh.actual_qty }])
					.map((b) => {
						const dim_cells = dims
							.map((d) => `<td>${b[d.fieldname] ? esc(b[d.fieldname]) : `<span class="text-muted">${__("Not Set")}</span>`}</td>`)
							.join("");
						return `<tr><td></td>${dim_cells}<td class="text-right">${qty(b.qty)}</td></tr>`;
					})
					.join("");
				return `<tbody class="${is_row_wh ? "dms-stock-current" : ""}">
					<tr class="dms-stock-wh">
						<td colspan="${colspan}">${esc(wh.warehouse)}
							<div class="text-muted small">${__("Reserved")}: ${qty(wh.reserved)} · ${__("Projected")}: ${qty(wh.projected_qty)}</div>
						</td>
						<td class="text-right">${qty(wh.actual_qty)}</td>
					</tr>
					${lines}
				</tbody>`;
			})
			.join("");

		const total = data.warehouses.reduce((sum, wh) => sum + wh.actual_qty, 0);
		const dim_headers = dims.map((d) => `<th>${esc(__(d.label))}</th>`).join("");
		return `<div>
			<table class="table table-sm dms-stock-table">
				<thead><tr><th>${__("Warehouse")}</th>${dim_headers}<th class="text-right">${__("Qty")}</th></tr></thead>
				${body}
				<tfoot><tr><th colspan="${colspan}">${__("Total")}</th><th class="text-right">${qty(total)}</th></tr></tfoot>
			</table>
		</div>`;
	}

	function inject_item_stock_hover_style() {
		if (document.getElementById("dms-stock-hover-style")) return;
		const style = document.createElement("style");
		style.id = "dms-stock-hover-style";
		style.textContent = `
			/* The popover can open over the cell (small screens). Let the pointer pass
			   through it, so it never steals the hover and makes the popover blink. */
			.dms-stock-popover { max-width: 460px; pointer-events: none; }
			.dms-stock-popover .popover-body { padding: 8px 10px; }
			.dms-stock-dims { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
			.dms-stock-dim { background: var(--subtle-fg); border-radius: 6px; padding: 2px 8px; font-size: var(--text-xs); }
			.dms-stock-table { margin: 0; font-size: var(--text-xs); }
			.dms-stock-table td, .dms-stock-table th { padding: 3px 6px; }
			.dms-stock-wh td { font-weight: 600; border-top: 1px solid var(--border-color); }
			.dms-stock-current .dms-stock-wh td { color: var(--primary); }
		`;
		document.head.appendChild(style);
	}

	return {
		setup: setup_item_stock_hover,
		clear_cache: () => item_stock_hover.cache.clear(),
	};
})();
