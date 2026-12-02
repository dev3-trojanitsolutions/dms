// Copyright (c) 2026, Trojan Technologies and contributors
// For license information, please see license.txt

frappe.query_reports["Sales Order Reservation"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
		},
		{
			fieldname: "sales_order",
			label: __("Sales Order"),
			fieldtype: "Link",
			options: "Sales Order",
			get_query: () => ({ filters: { docstatus: ["in", [0, 1]], reserve_stock: 1 } }),
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "item_code",
			label: __("Item Code"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nDraft\nTo Deliver and Bill\nTo Deliver\nTo Bill\nOn Hold\nCompleted\nClosed",
		},
		{
			fieldname: "only_shortage",
			label: __("Only Shortage"),
			fieldtype: "Check",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;

		if (column.fieldname === "available_qty") {
			const color = flt(data.available_qty) >= flt(data.to_reserve_qty) ? "green" : "red";
			return `<span style="color: var(--${color}-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "so_balance") {
			const color = flt(data.so_balance) >= 0 ? "green" : "red";
			return `<span style="color: var(--${color}-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "to_reserve_qty" && flt(data.to_reserve_qty) > 0) {
			return `<span style="color: var(--orange-600)">${value}</span>`;
		}
		return value;
	},
};
