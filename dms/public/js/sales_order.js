// Item stock hover comes from item_stock_hover.js (loaded first via doctype_js).
frappe.ui.form.on("Sales Order", {
	onload_post_render(frm) {
		dms_item_stock_hover.setup(frm);
	},
	refresh(frm) {
		dms_item_stock_hover.setup(frm);
	},
	after_save() {
		dms_item_stock_hover.clear_cache();
	},
});

// Fill Inventory Dimensions (Rack, Shelf, ...) from where the item's stock is.
// The server does the same on save (dms/overrides/sales_order.py); this only
// shows the values earlier. Only empty fields are filled.
frappe.ui.form.on("Sales Order Item", {
	item_code(frm, cdt, cdn) {
		// ERPNext sets the row warehouse from the item defaults after item_code.
		setTimeout(() => dms_fill_stock_location(frm, cdt, cdn), 500);
	},
	warehouse(frm, cdt, cdn) {
		dms_fill_stock_location(frm, cdt, cdn);
	},
});

async function dms_fill_stock_location(frm, cdt, cdn) {
	if (frm.doc.docstatus !== 0) return;
	const row = locals[cdt]?.[cdn];
	if (!row) return;

	// Remove values this script set for an earlier item / warehouse; keep manual picks.
	const previous = row.__dms_auto_dims || {};
	row.__dms_auto_dims = {};
	for (const [field, value] of Object.entries(previous)) {
		if (row[field] === value) await frappe.model.set_value(cdt, cdn, field, null);
	}

	if (!row.item_code || !row.warehouse) return;
	const request = `${row.item_code}::${row.warehouse}`;
	row.__dms_location_request = request;

	let values;
	try {
		const r = await frappe.call({
			method: "dms.api.stock_location.get_row_stock_location",
			type: "GET",
			args: { item_code: row.item_code, warehouse: row.warehouse, company: frm.doc.company },
		});
		values = r.message || {};
	} catch (e) {
		return;
	}
	// The item or warehouse changed while the request was running.
	if (row.__dms_location_request !== request) return;

	for (const [field, value] of Object.entries(values)) {
		if (row[field] || !frappe.meta.has_field(cdt, field)) continue;
		await frappe.model.set_value(cdt, cdn, field, value);
		row.__dms_auto_dims[field] = value;
	}
}
