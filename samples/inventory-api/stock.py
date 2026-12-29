def available(quantity: int):
    if quantity < 0:
        raise ValueError("Negative quantity")
    return quantity <= 15

def reorder_level(weekly_sales: int):
    return weekly_sales * 2
