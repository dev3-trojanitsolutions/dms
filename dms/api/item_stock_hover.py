"""Stock balance for the item hover popover on the Sales Invoice and Sales Order forms."""

import frappe
from frappe.utils import flt

from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import get_accounting_dimensions
from erpnext.stock.doctype.inventory_dimension.inventory_dimension import get_inventory_dimensions


@frappe.whitelist(methods=["GET"])
def get_item_stock_breakdown(item_code: str, company: str | None = None) -> dict:
	frappe.has_permission("Item", "read", throw=True)

	item = frappe.db.get_value("Item", item_code, ["item_name", "stock_uom"], as_dict=True)
	if not item:
		frappe.throw(frappe._("Item {0} not found").format(item_code))

	inventory_dims = _inventory_dimension_fields()
	bins = _get_bin_totals(item_code, company)
	breakdown = _get_dimension_breakdown(item_code, company, inventory_dims)

	warehouses = []
	for warehouse in set(bins) | set(breakdown):
		totals = bins.get(warehouse, {})
		warehouses.append(
			{
				"warehouse": warehouse,
				"actual_qty": flt(totals.get("actual_qty")),
				"reserved": flt(totals.get("reserved")),
				"projected_qty": flt(totals.get("projected_qty")),
				"breakdown": breakdown.get(warehouse, []),
			}
		)
	warehouses.sort(key=lambda w: w["actual_qty"], reverse=True)

	return {
		"item_code": item_code,
		"item_name": item.item_name,
		"stock_uom": item.stock_uom,
		"inventory_dimensions": inventory_dims,
		"accounting_dimensions": _accounting_dimension_fields(),
		"warehouses": warehouses,
	}


def _inventory_dimension_fields() -> list[dict]:
	sle_columns = set(frappe.db.get_table_columns("Stock Ledger Entry"))
	return [
		{"fieldname": d.fieldname, "source_fieldname": d.source_fieldname, "label": d.dimension_name}
		for d in get_inventory_dimensions()
		if d.fieldname in sle_columns
	]


def _accounting_dimension_fields() -> list[dict]:
	fields = [
		{"fieldname": "cost_center", "label": frappe._("Cost Center")},
		{"fieldname": "project", "label": frappe._("Project")},
	]
	fields += [{"fieldname": d.fieldname, "label": d.label} for d in get_accounting_dimensions(as_list=False)]
	return fields


def _get_bin_totals(item_code: str, company: str | None) -> dict:
	bin_ = frappe.qb.DocType("Bin")
	query = (
		frappe.qb.from_(bin_)
		.select(
			bin_.warehouse,
			bin_.actual_qty,
			bin_.projected_qty,
			(bin_.reserved_qty + bin_.reserved_stock).as_("reserved"),
		)
		.where(bin_.item_code == item_code)
	)
	if company:
		wh = frappe.qb.DocType("Warehouse")
		query = query.join(wh).on(wh.name == bin_.warehouse).where(wh.company == company)

	return {row.warehouse: row for row in query.run(as_dict=True)}


def _get_dimension_breakdown(
	item_code: str, company: str | None, dims: list[dict], warehouse: str | None = None
) -> dict:
	"""Return {warehouse: [{<dim fieldname>: value, ..., qty}]} with non-zero qty only.

	Stock Reconciliation rows can have actual_qty = 0 and only set
	qty_after_transaction, so their change is taken from the running
	warehouse qty (as in ERPNext's Stock Balance report).
	"""
	if not dims:
		return {}

	fieldnames = [d["fieldname"] for d in dims]
	sle = frappe.qb.DocType("Stock Ledger Entry")
	query = (
		frappe.qb.from_(sle)
		.select(
			sle.warehouse,
			sle.voucher_type,
			sle.actual_qty,
			sle.qty_after_transaction,
			*[sle[f] for f in fieldnames],
		)
		.where((sle.item_code == item_code) & (sle.is_cancelled == 0))
		.orderby(sle.posting_datetime)
		.orderby(sle.creation)
	)
	if company:
		query = query.where(sle.company == company)
	if warehouse:
		query = query.where(sle.warehouse == warehouse)

	running_wh_qty = {}
	totals = {}
	for row in query.run(as_dict=True):
		qty_change = flt(row.actual_qty)
		if row.voucher_type == "Stock Reconciliation" and not qty_change:
			qty_change = flt(row.qty_after_transaction) - running_wh_qty.get(row.warehouse, 0)
		running_wh_qty[row.warehouse] = flt(row.qty_after_transaction)

		key = (row.warehouse, *(row.get(f) for f in fieldnames))
		totals[key] = totals.get(key, 0) + qty_change

	result = {}
	for (warehouse, *values), qty in totals.items():
		qty = flt(qty, 6)
		if qty:
			result.setdefault(warehouse, []).append({**dict(zip(fieldnames, values)), "qty": qty})

	for rows in result.values():
		rows.sort(key=lambda r: r["qty"], reverse=True)
	return result
