"""Cash advance a sales rep collects with a Sales Order.

ERPNext refuses a Payment Entry that points at a draft Sales Order, and orders
mostly stay in draft. So the draft Payment Entry is made on order save as a plain
customer advance, and gets the Sales Order reference row when the order is submitted.
Accounts check the cash and submit the Payment Entry in Desk.

Everything runs with the session user's own permissions. Sales Rep may create, change,
delete and print its own Payment Entries, but not submit them
(patch dms.patches.v1_0.sales_rep_payment_entry_perms).
"""

import frappe
from frappe import _
from frappe.utils import flt, today


def order_total(so):
	return flt(so.grand_total if so.disable_rounded_total else (so.rounded_total or so.grand_total))


def set_cash_advance(so, amount):
	"""Validate the rep's amount and put it on the order (before save)."""
	amount = flt(amount, 2)
	if amount < 0:
		frappe.throw(_("Cash payment cannot be negative."))
	if amount > order_total(so):
		frappe.throw(
			_("Cash payment ({0}) cannot be more than the order total ({1}).").format(
				amount, flt(order_total(so), 2)
			)
		)
	so.cash_advance_amount = amount


def sync_advance_payment(so):
	"""Make, update or remove the draft Payment Entry to match so.cash_advance_amount (after save)."""
	amount = flt(so.cash_advance_amount)
	pe_name = so.get("advance_payment_entry")
	pe_status = frappe.db.get_value("Payment Entry", pe_name, "docstatus") if pe_name else None

	if pe_status is None:
		pe_name = None
	elif pe_status == 1:
		if flt(frappe.db.get_value("Payment Entry", pe_name, "paid_amount")) != amount:
			frappe.throw(
				_("Cash payment {0} is already approved by accounts. Ask them to change it.").format(pe_name)
			)
		return
	elif pe_status == 2:
		pe_name = None

	if not amount:
		if pe_name:
			frappe.get_doc("Payment Entry", pe_name).check_permission("delete")
		# clear the link first: Frappe will not delete a document another one links to
		_set_link(so, None)
		if pe_name:
			frappe.delete_doc("Payment Entry", pe_name)
		return

	if pe_name:
		pe = frappe.get_doc("Payment Entry", pe_name)
		pe.paid_amount = pe.received_amount = amount
		pe.save()
		return

	pe = _new_payment_entry(so, amount)
	pe.insert()
	_set_link(so, pe.name)


def _set_link(so, pe_name):
	if so.get("advance_payment_entry") != pe_name:
		so.db_set("advance_payment_entry", pe_name, update_modified=False)


def _new_payment_entry(so, amount):
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_bank_cash_account

	mode_of_payment = (
		frappe.db.get_single_value("Sales Management Settings", "advance_mode_of_payment") or "Cash"
	)
	pe = frappe.new_doc("Payment Entry")
	pe.update(
		{
			"payment_type": "Receive",
			"company": so.company,
			"posting_date": today(),
			"party_type": "Customer",
			"party": so.customer,
			"mode_of_payment": mode_of_payment,
			"paid_to": get_bank_cash_account(mode_of_payment, so.company)["account"],
			"paid_amount": amount,
			"received_amount": amount,
			"dms_sales_order": so.name,
			"remarks": _("Cash advance collected by {0} for Sales Order {1}").format(
				so.owner, so.name
			),
		}
	)
	return pe


def link_advance_to_sales_order(doc, method=None):
	"""Sales Order on_submit: add the order reference to a still-draft advance.

	A submitter without write access on the Payment Entry leaves it as a plain customer
	advance (the Sales Invoice still gets it with Get Advances) instead of blocking the submit.
	"""
	pe_name = doc.get("advance_payment_entry")
	if not pe_name or frappe.db.get_value("Payment Entry", pe_name, "docstatus") != 0:
		return
	pe = frappe.get_doc("Payment Entry", pe_name)
	if not pe.has_permission("write"):
		return
	if any(r.reference_doctype == "Sales Order" and r.reference_name == doc.name for r in pe.references):
		return
	pe.append(
		"references",
		{
			"reference_doctype": "Sales Order",
			"reference_name": doc.name,
			"allocated_amount": flt(pe.paid_amount),
		},
	)
	pe.save()


def delete_draft_advance_payment(doc, method=None):
	"""Sales Order on_cancel / on_trash: a draft advance has no meaning without its order."""
	pe_name = doc.get("advance_payment_entry")
	if not pe_name or frappe.db.get_value("Payment Entry", pe_name, "docstatus") != 0:
		return
	frappe.get_doc("Payment Entry", pe_name).check_permission("delete")
	# clear the link first: Frappe will not delete a document another one links to
	doc.db_set("advance_payment_entry", None, update_modified=False)
	frappe.delete_doc("Payment Entry", pe_name)
