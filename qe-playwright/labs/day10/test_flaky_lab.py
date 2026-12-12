"""Day 10 flaky lab. These three tests pass most of the time and fail in flaky mode.
Stabilise them WITHOUT time.sleep, wait_for_timeout or retries, so that they pass 5 runs in a row in flaky mode:
    pytest labs/day10 --count 5
"""
import time
from playwright.sync_api import Page, expect


def test_delivery_status_is_in_transit(signed_in: Page):
    signed_in.get_by_role("link", name="Track Deliveries").click()
    signed_in.get_by_label("Delivery").fill("80000123")
    signed_in.get_by_role("button", name="Track").click()
    time.sleep(0.5)
    status = signed_in.get_by_role("region", name="Tracking details").get_by_label("Status").input_value()
    assert status == "In transit"


def test_stock_of_mat_1004(signed_in: Page):
    signed_in.get_by_role("link", name="Stock Overview").click()
    frame = signed_in.frame_locator("#appFrame")
    frame.get_by_label("Material").fill("MAT-1004")
    frame.get_by_role("button", name="Go").click()
    time.sleep(0.3)
    first_row = frame.get_by_role("row").nth(1).inner_text()
    assert "MAT-1004" in first_row


def test_purchase_order_list_shows_seed_orders(signed_in: Page):
    signed_in.get_by_role("link", name="Manage Purchase Orders").click()
    expect(signed_in.get_by_role("heading", name="Purchase Orders")).to_be_visible()
    rows = signed_in.get_by_role("row").count()
    assert rows >= 7          # header + 6 seed orders
