// Copyright (c) 2026, Trojan Technologies and contributors
// For license information, please see license.txt

frappe.ui.form.on("Sales Management Settings", {
	setup(frm) {
		frm.set_query("default_sales_warehouse", () => ({
			filters: { is_group: 0, disabled: 0 },
		}));
	},
});
