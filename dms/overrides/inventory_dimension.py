"""Add Sales Order Item to ERPNext's Inventory Dimension, next to Sales Invoice / Delivery Note.

ERPNext only lists doctypes with a Batch / Serial No field as inventory
documents, so Sales Order Item is left out. This override:

- lists Sales Order Item in the Inventory Dimension "Document Type" dropdown;
- creates the dimension fields on Sales Order Item with ERPNext's own field
  layout, both for "Apply to All Inventory Documents" and when Sales Order
  Item is picked as the Document Type.

Deleting a dimension is handled by ERPNext's own on_trash, which removes the
field from every doctype (or from the selected Document Type).
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from erpnext.stock.doctype.inventory_dimension.inventory_dimension import (
	InventoryDimension,
	get_inventory_documents as erpnext_get_inventory_documents,
)

SALES_ORDER_ITEM = "Sales Order Item"


class CustomInventoryDimension(InventoryDimension):
	def add_custom_fields(self):
		super().add_custom_fields()
		self.add_sales_order_fields()

	def add_sales_order_fields(self):
		if not (self.apply_to_all_doctypes or self.document_type == SALES_ORDER_ITEM):
			return

		existing = set(
			frappe.get_all("Custom Field", filters={"dt": SALES_ORDER_ITEM}, pluck="fieldname")
		)
		fields = [
			field
			for field in self.get_dimension_fields(SALES_ORDER_ITEM)
			if field["fieldname"] not in existing
		]
		if fields:
			create_custom_fields({SALES_ORDER_ITEM: fields})


@frappe.whitelist()
def get_inventory_documents(
	doctype=None, txt=None, searchfield=None, start=None, page_len=None, filters=None
):
	documents = erpnext_get_inventory_documents(doctype, txt, searchfield, start, page_len, filters)

	matches_search = not txt or txt.lower() in SALES_ORDER_ITEM.lower()
	already_listed = any(row[0] == SALES_ORDER_ITEM for row in documents)
	if matches_search and not already_listed and not frappe.utils.cint(start):
		documents = [[SALES_ORDER_ITEM], *documents]

	return documents


def create_sales_order_dimension_fields():
	"""Add Sales Order Item fields for existing dimensions. Runs on install and migrate."""
	if not frappe.db.table_exists("Inventory Dimension"):
		return

	for name in frappe.get_all("Inventory Dimension", pluck="name"):
		frappe.get_doc("Inventory Dimension", name).add_sales_order_fields()
