from tax import vat

def invoice(amount: int):
    if amount < 0:
        raise ValueError()
    return amount + vat(amount)
