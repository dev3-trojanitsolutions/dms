// Lists Sales Order Item in "Document Type" (see dms/overrides/inventory_dimension.py).
frappe.ui.form.on("Inventory Dimension", {
	setup(frm) {
		frm.set_query("document_type", () => ({
			query: "dms.overrides.inventory_dimension.get_inventory_documents",
		}));
	},
});
