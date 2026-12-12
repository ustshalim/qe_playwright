orders = [
    {"po": "4500000101", "material": "MAT-1001", "qty": 20, "status": "Closed"},
    {"po": "4500000102", "material": "MAT-1002", "qty": 55,  "status": "Open"},
]

open_qty = 0
for order in orders:
    if order["status"] == "Open":
        open_qty += order["qty"]

print(f"Open quantity: {open_qty}")