# Copyright (c) 2026, Trojan Technologies and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

OPEN_STATUSES = ("Draft", "To Deliver and Bill", "To Deliver", "To Bill", "On Hold")


def execute(filters: dict | None = None):
	"""Show draft and submitted Sales Order lines with Reserve Stock checked and their stock availability."""
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	return columns, data, None, None, get_report_summary(data)


def get_columns() -> list[dict]:
	return [
		{"label": _("Sales Order"), "fieldname": "sales_order", "fieldtype": "Link", "options": "Sales Order", "width": 150},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 130},
		{"label": _("Date"), "fieldname": "transaction_date", "fieldtype": "Date", "width": 100},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 150},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 160},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 180},
		{"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
		{"label": _("Ordered Qty"), "fieldname": "ordered_qty", "fieldtype": "Float", "width": 110},
		{"label": _("Delivered Qty"), "fieldname": "delivered_qty", "fieldtype": "Float", "width": 110},
		{"label": _("Pending Qty"), "fieldname": "pending_qty", "fieldtype": "Float", "width": 110},
		{"label": _("Reserved Qty (This SO)"), "fieldname": "so_reserved_qty", "fieldtype": "Float", "width": 150},
		{"label": _("To Reserve Qty"), "fieldname": "to_reserve_qty", "fieldtype": "Float", "width": 120},
		{"label": _("Stock Balance Qty"), "fieldname": "actual_qty", "fieldtype": "Float", "width": 130},
		{"label": _("Total Reserved in Warehouse"), "fieldname": "warehouse_reserved_qty", "fieldtype": "Float", "width": 180},
		{"label": _("Available Qty"), "fieldname": "available_qty", "fieldtype": "Float", "width": 120},
		{"label": _("In Draft Orders"), "fieldname": "draft_qty", "fieldtype": "Float", "width": 130},
		{"label": _("SO Balance"), "fieldname": "so_balance", "fieldtype": "Float", "width": 120},
	]


def get_data(filters: frappe._dict) -> list[dict]:
	"""One row per reserve-stock SO line (draft or submitted), joined with the warehouse stock balance (Bin).

	Drafts hold no reservation yet, so their whole pending qty shows as To Reserve.
	"""
	conditions, values = _get_conditions(filters)
	rows = frappe.db.sql(
		f"""
		SELECT
			so.name AS sales_order, so.status, so.transaction_date,
			so.customer, so.customer_name,
			soi.item_code, soi.item_name, soi.warehouse, soi.stock_uom,
			soi.stock_qty AS ordered_qty,
			soi.delivered_qty * soi.conversion_factor AS delivered_qty,
			soi.stock_reserved_qty AS so_reserved_qty,
			COALESCE(bin.actual_qty, 0) AS actual_qty,
			COALESCE(bin.reserved_stock, 0) AS warehouse_reserved_qty
		FROM `tabSales Order Item` soi
		INNER JOIN `tabSales Order` so ON so.name = soi.parent
		LEFT JOIN `tabBin` bin ON bin.item_code = soi.item_code AND bin.warehouse = soi.warehouse
		WHERE so.docstatus IN (0, 1)
			AND so.reserve_stock = 1
			AND soi.reserve_stock = 1
			{conditions}
		ORDER BY so.transaction_date DESC, so.name, soi.idx
		""",
		values,
		as_dict=True,
	)

	draft_map = _get_draft_qty_map(list({r.item_code for r in rows}))
	for row in rows:
		row.pending_qty = max(flt(row.ordered_qty) - flt(row.delivered_qty), 0)
		row.to_reserve_qty = max(row.pending_qty - flt(row.so_reserved_qty), 0)
		# Free stock that is not reserved against any order
		row.available_qty = flt(row.actual_qty) - flt(row.warehouse_reserved_qty)
		# Items added in all draft orders for this item + warehouse (not reserved yet)
		row.draft_qty = draft_map.get((row.item_code, row.warehouse), 0)
		row.so_balance = row.available_qty - row.draft_qty

	if filters.get("only_shortage"):
		rows = [r for r in rows if r.to_reserve_qty > r.available_qty]

	return rows


def _get_draft_qty_map(item_codes: list, warehouse: str | None = None, exclude_order: str | None = None) -> dict:
	"""Return {(item_code, warehouse): stock qty} added in all draft Sales Orders."""
	if not item_codes:
		return {}
	conditions, values = "", {"codes": item_codes}
	if warehouse:
		conditions += " AND soi.warehouse = %(warehouse)s"
		values["warehouse"] = warehouse
	if exclude_order:
		conditions += " AND so.name != %(exclude_order)s"
		values["exclude_order"] = exclude_order
	rows = frappe.db.sql(
		f"""SELECT soi.item_code, soi.warehouse, SUM(soi.stock_qty) AS qty
		   FROM `tabSales Order Item` soi
		   INNER JOIN `tabSales Order` so ON so.name = soi.parent
		   WHERE so.docstatus = 0 AND soi.item_code IN %(codes)s {conditions}
		   GROUP BY soi.item_code, soi.warehouse""",
		values,
		as_dict=True,
	)
	return {(r.item_code, r.warehouse): flt(r.qty) for r in rows}


def _get_conditions(filters: frappe._dict) -> tuple[str, dict]:
	conditions = []
	field_map = {
		"company": "so.company",
		"customer": "so.customer",
		"sales_order": "so.name",
		"item_code": "soi.item_code",
		"warehouse": "soi.warehouse",
		"status": "so.status",
	}
	for key, column in field_map.items():
		if filters.get(key):
			conditions.append(f"{column} = %({key})s")

	if not filters.get("status") and not filters.get("sales_order"):
		conditions.append("so.status IN %(open_statuses)s")
	if filters.get("from_date"):
		conditions.append("so.transaction_date >= %(from_date)s")
	if filters.get("to_date"):
		conditions.append("so.transaction_date <= %(to_date)s")

	values = dict(filters)
	values["open_statuses"] = OPEN_STATUSES
	return "".join(f" AND {c}" for c in conditions), values


def get_available_qty_map(
	item_codes: list | None = None, warehouse: str | None = None, exclude_order: str | None = None
) -> dict:
	"""Return {(item_code, warehouse): SO Balance} = stock balance - reserved stock - draft order qty.

	Same "SO Balance" as this report; used by the sales-order portal page.
	exclude_order leaves out the draft being edited so its own qty is not counted twice.
	"""
	conditions, values = [], {}
	if item_codes:
		conditions.append("item_code IN %(codes)s")
		values["codes"] = item_codes
	if warehouse:
		conditions.append("warehouse = %(warehouse)s")
		values["warehouse"] = warehouse
	where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

	rows = frappe.db.sql(
		f"""SELECT item_code, warehouse, actual_qty - COALESCE(reserved_stock, 0) AS available_qty
		    FROM `tabBin` {where}""",
		values,
		as_dict=True,
	)
	codes = item_codes or list({r.item_code for r in rows})
	draft_map = _get_draft_qty_map(codes, warehouse, exclude_order)
	return {
		(r.item_code, r.warehouse): max(0, flt(r.available_qty) - draft_map.get((r.item_code, r.warehouse), 0))
		for r in rows
	}


def get_report_summary(data: list[dict]) -> list[dict]:
	return [
		{"label": _("Sales Orders"), "value": len({r.sales_order for r in data}), "datatype": "Int"},
		{
			"label": _("Draft Orders"),
			"value": len({r.sales_order for r in data if r.status == "Draft"}),
			"datatype": "Int",
			"indicator": "Grey",
		},
		{"label": _("Reserved Qty"), "value": sum(flt(r.so_reserved_qty) for r in data), "datatype": "Float"},
		{
			"label": _("To Reserve Qty"),
			"value": sum(flt(r.to_reserve_qty) for r in data),
			"datatype": "Float",
			"indicator": "Orange",
		},
	]
