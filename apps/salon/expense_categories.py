"""The fixed expense categories for beauty salons. Alphabetical, with 'Other' always last."""

OTHER = 'Other'
DRAWINGS_CATEGORY = "Owner's drawings"
STAFF_WAGES_CATEGORY = 'Staff wages'

_NAMED = [
    'Accountant & legal fees', 'Card & payment fees', 'Cleaning', 'Equipment',
    'Freelancers & agency staff', 'Insurance', 'Licences & memberships', 'Loan interest',
    'Marketing & advertising', 'Phone, internet & software', 'Products & consumables',
    'Rent, chair or room hire', 'Repairs & maintenance', 'Retail stock', 'Staff wages',
    'Stationery & printing', 'Training & courses', 'Travel & mileage', 'Uniforms & laundry',
    'Utilities & business rates',
]

EXPENSE_CATEGORIES = sorted(_NAMED, key=str.lower) + [OTHER]
EXPENSE_CATEGORY_CHOICES = [(name, name) for name in EXPENSE_CATEGORIES]
