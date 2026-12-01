from types import SimpleNamespace
from unittest.mock import patch

from frappe.tests import UnitTestCase

from dms.api import stock_location
from dms.overrides.sales_order import CustomSalesOrder

WH = "_Test Warehouse"
DIMS = [
	{"fieldname": "rack", "source_fieldname": "rack", "label": "Rack"},
	{"fieldname": "shelf", "source_fieldname": "shelf", "label": "Shelf"},
]


def _location(rows):
	with (
		patch.object(stock_location, "_inventory_dimension_fields", return_value=DIMS),
		patch.object(stock_location, "_get_dimension_breakdown", return_value={WH: rows}),
	):
		return stock_location.get_unique_dimension_values("ITEM", WH)


class TestUniqueDimensionValues(UnitTestCase):
	def test_one_location_fills_both(self):
		self.assertEqual(_location([{"rack": "A", "shelf": "1", "qty": 5}]), {"rack": "A", "shelf": "1"})

	def test_same_rack_two_shelves_fills_rack_only(self):
		rows = [{"rack": "A", "shelf": "1", "qty": 5}, {"rack": "A", "shelf": "2", "qty": 3}]
		self.assertEqual(_location(rows), {"rack": "A"})

	def test_two_racks_fills_nothing(self):
		rows = [{"rack": "A", "shelf": "1", "qty": 5}, {"rack": "B", "shelf": "1", "qty": 3}]
		self.assertEqual(_location(rows), {"shelf": "1"})
		rows = [{"rack": "A", "shelf": "1", "qty": 5}, {"rack": "B", "shelf": "2", "qty": 3}]
		self.assertEqual(_location(rows), {})

	def test_untagged_stock_makes_it_ambiguous(self):
		rows = [{"rack": "A", "shelf": None, "qty": 5}, {"rack": None, "shelf": None, "qty": 3}]
		self.assertEqual(_location(rows), {})

	def test_negative_stock_is_ignored(self):
		rows = [{"rack": "A", "shelf": "1", "qty": 5}, {"rack": "B", "shelf": "2", "qty": -3}]
		self.assertEqual(_location(rows), {"rack": "A", "shelf": "1"})

	def test_no_stock_or_no_warehouse(self):
		self.assertEqual(_location([]), {})
		self.assertEqual(stock_location.get_unique_dimension_values("ITEM", None), {})


class TestSalesOrderFill(UnitTestCase):
	def _row(self, **values):
		meta = SimpleNamespace(has_field=lambda f: f in ("rack", "shelf"))
		row = SimpleNamespace(item_code="ITEM", warehouse=WH, meta=meta, **values)
		row.get = lambda f: getattr(row, f, None)
		row.set = lambda f, v: setattr(row, f, v)
		return row

	def test_fills_only_empty_fields(self):
		manual = self._row(rack="Z", shelf=None)
		empty = self._row(rack=None, shelf=None)
		so = SimpleNamespace(items=[manual, empty], company=None)

		with patch(
			"dms.overrides.sales_order.get_unique_dimension_values",
			return_value={"rack": "A", "shelf": "1"},
		) as lookup:
			CustomSalesOrder.fill_inventory_dimensions_from_stock(so)

		self.assertEqual((manual.rack, manual.shelf), ("Z", "1"))
		self.assertEqual((empty.rack, empty.shelf), ("A", "1"))
		lookup.assert_called_once()  # same item + warehouse is looked up once
