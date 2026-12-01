"""Pick the Inventory Dimension values (Rack, Shelf, ...) of a Sales Order row from stock.

A dimension gets a value only when all stock of the item in the row's warehouse
sits under that one value. With stock in Rack A / Shelf 1 and Rack A / Shelf 2,
Rack is "A" and Shelf stays empty.
"""

import frappe

from dms.api.item_stock_hover import _get_dimension_breakdown, _inventory_dimension_fields


@frappe.whitelist(methods=["GET"])
def get_row_stock_location(item_code: str, warehouse: str, company: str | None = None) -> dict:
	frappe.has_permission("Item", "read", throw=True)
	return get_unique_dimension_values(item_code, warehouse, company)


def get_unique_dimension_values(item_code: str, warehouse: str, company: str | None = None) -> dict:
	"""Return {Sales Order Item fieldname: value} for dimensions with exactly one stock location."""
	if not (item_code and warehouse):
		return {}

	dims = [d for d in _inventory_dimension_fields() if d.get("source_fieldname")]
	breakdown = _get_dimension_breakdown(item_code, company, dims, warehouse=warehouse)
	rows = [r for r in breakdown.get(warehouse, []) if r["qty"] > 0]
	if not rows:
		return {}

	result = {}
	for dim in dims:
		values = {r.get(dim["fieldname"]) for r in rows}
		if len(values) == 1:
			value = values.pop()
			if value:
				result[dim["source_fieldname"]] = value
	return result
