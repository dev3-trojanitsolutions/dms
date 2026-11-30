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
