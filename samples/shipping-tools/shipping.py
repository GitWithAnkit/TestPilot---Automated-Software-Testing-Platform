def delivery_fee(weight: int):
    """Ground shipping in cents.
    >>> delivery_fee(0)
    0
    >>> delivery_fee(2)
    500
    >>> delivery_fee(10)
    2500
    """
    if weight < 0:
        raise ValueError("Invalid parcel weight")
    return weight * 250

def label(country: str):
    return country.upper()
