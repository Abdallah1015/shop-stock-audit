# Shop Stock Audit — Which Shops Will Run Out First?

Live dashboard: https://shop-stock-audit-qjiy87prujytkjvtxusufp.streamlit.app/

Real anonymised audit data: 11,324 rows, one row = one product in one shop, mostly drinks. Shop and auditor names are codes.

## Question
Which shops and products are likely to run out, and how much should each shop order?

## Method
- July Sales = Opening Stock + July_Pur - Closing Stock
- Days Left = Closing Stock / (July Sales / 31)
- Order 14 days = ceil(July Sales/31*14 - Closing Stock), minimum 0
- Zero sales = Days Left undefined, marked "No sales in July"

## Cleaning Log
- Store Type merged: "Kiosk " -> "Kiosk", "Hotels" -> "Hotel", "Provision Store NA" -> "Provision Store"
- Dropped 6 exact duplicate StoreID+SKU rows
- 948 blank Opening Stock (same rows missing June_Pur) set aside, not filled with 0
- 374 negative July Sales set aside as counting errors
- 58 July_Pur >1,000 flagged as outliers (max 172,872) and set aside
- Price: 2 blank, 5 <50, 17 >2,000 flagged as likely entry errors

## Findings
- Valid rows: 9,944
- Median days left: 5.9 days
- Urgent ≤7 days: 5,857 (58.9%)
- Total 14-day order needed: 466,133 units

## Assumptions & Limitations
No year, currency, or count method given. July = 31 days. Sales assumed even across month. No lead time, expiry, shrinkage, or reason for zero sales in data.

## Run Locally
pip install -r requirements.txt
streamlit run app.py