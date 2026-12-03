import frappe
from frappe.permissions import add_permission, update_permission_property

ROLE = "Sales Rep"
DOCTYPE = "Payment Entry"
# Reps record cash advances as drafts; accounts submit them. No submit, cancel or amend.
RIGHTS = ("read", "write", "create", "delete", "print")


def execute():
	"""Sales Reps create, change, delete and print only their own draft Payment Entries."""
	if not frappe.db.exists("Role", ROLE):
		return
	add_permission(DOCTYPE, ROLE, 0, "read")
	for right in RIGHTS:
		update_permission_property(DOCTYPE, ROLE, 0, right, 1)
	update_permission_property(DOCTYPE, ROLE, 0, "if_owner", 1)
	for right in ("submit", "cancel", "amend"):
		update_permission_property(DOCTYPE, ROLE, 0, right, 0)
