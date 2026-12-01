"""Sales Order with Inventory Dimension rules suited to an order (not a stock transaction).

- Drafts can be saved without dimensions; ERPNext's mandatory check (Reqd /
  Mandatory Depends On (Backend)) runs on submit only.
- "Fetch from Parent" fills empty item rows from the Sales Order header before
  that check, for every dimension, so new dimensions work without code changes.
- On draft save, empty dimension fields are filled from stock when the item's
  stock in the row warehouse sits under one value only (see dms/api/stock_location.py).
"""

import frappe

from erpnext.selling.doctype.sales_order.sales_order import SalesOrder

from dms.api.stock_location import get_unique_dimension_values


class CustomSalesOrder(SalesOrder):
	def validate_inventory_dimension_mandatory(self):
		self.fetch_inventory_dimensions_from_parent()

		if self.docstatus == 0:
			self.fill_inventory_dimensions_from_stock()

		if self.docstatus == 1:
			super().validate_inventory_dimension_mandatory()

	def fill_inventory_dimensions_from_stock(self):
		"""Fill empty dimension fields (Rack, Shelf, ...) when the stock sits in one place only."""
		lookups = {}
		for row in self.items:
			if not (row.item_code and row.warehouse):
				continue

			key = (row.item_code, row.warehouse)
			if key not in lookups:
				lookups[key] = get_unique_dimension_values(row.item_code, row.warehouse, self.company)

			for fieldname, value in lookups[key].items():
				if row.meta.has_field(fieldname) and not row.get(fieldname):
					row.set(fieldname, value)

	def fetch_inventory_dimensions_from_parent(self):
		dimensions = frappe.get_all(
			"Inventory Dimension",
			filters={"fetch_from_parent": ("is", "set")},
			or_filters={"document_type": "Sales Order Item", "apply_to_all_doctypes": 1},
			fields=["source_fieldname", "fetch_from_parent"],
		)

		for dimension in dimensions:
			value = self.get_parent_dimension_value(dimension.fetch_from_parent)
			if not value:
				continue

			for row in self.items:
				if not row.get(dimension.source_fieldname):
					row.set(dimension.source_fieldname, value)

	def get_parent_dimension_value(self, fetch_from_parent):
		"""Same lookup as StockController.update_inventory_dimensions."""
		if self.get(fetch_from_parent):
			return self.get(fetch_from_parent)

		fieldname = next(
			(f.fieldname for f in self.meta.fields if f.options == fetch_from_parent),
			None,
		)
		return self.get(fieldname) if fieldname else None
