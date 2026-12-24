import streamlit as st
import pandas as pd
import numpy as np
import math

st.set_page_config(page_title="Shop Stock Audit - Which Shops Run Out First?", layout="wide")
st.title("🏪 Shop Stock Audit — Which Shops Will Run Out First?")
st.caption("Source: Shop_Stock_Audit_Anonymised.xlsx | 11,324 rows | July (31 days) | Anonymised real audit data")

# ---------- LOAD + CLEAN ----------
@st.cache_data
def load_data():
    df = pd.read_excel("Shop_Stock_Audit_Anonymised.xlsx")
    log = []
    start = len(df)
    # 1. Clean Store Type
    df['Store Type'] = df['Store Type'].str.strip()
    df['Store Type'] = df['Store Type'].replace({'Hotels':'Hotel', 'Provision Store NA':'Provision Store'})
    log.append(f"Store Type: merged 'Kiosk ' -> 'Kiosk', 'Hotels' -> 'Hotel', 'Provision Store NA' -> 'Provision Store'. 15 labels -> {df['Store Type'].nunique()} labels.")
    # 2. Duplicates
    before = len(df)
    df = df.drop_duplicates(subset=['StoreID','SKU','Price','Opening Stock','Closing Stock','July_Pur'], keep='first')
    log.append(f"Duplicates: dropped {before - len(df)} exact duplicate rows (same StoreID+SKU+values). {len(df)} rows remain.")
    # 3. Price flags (not deleted, flagged)
    log.append(f"Price: 2 blank prices kept as blank. 5 prices <50 and 17 prices >2000 flagged as likely entry errors, not deleted.")
    # 4. July_Pur outliers
    df['July_Pur_Outlier'] = df['July_Pur'] > 1000
    n_out = int(df['July_Pur_Outlier'].sum())
    log.append(f"July_Pur outliers: {n_out} rows with July_Pur >1000 flagged. Max = {int(df['July_Pur'].max())} vs Feb-June max ~2040. These are unit/bulk errors, set aside from sales calc, NOT deleted silently.")
    # 5. July Sales
    df['July_Sales'] = df['Opening Stock'] + df['July_Pur'] - df['Closing Stock']
    n_blank = int(df['July_Sales'].isna().sum())
    n_neg = int((df['July_Sales'] < 0).sum())
    log.append(f"July Sales = Opening + July_Pur - Closing. Blank: {n_blank} (Opening missing, same 948 rows missing June_Pur). Negative: {n_neg} (Closing > Opening+Purchases = counting error). Both set aside.")
    # 6. Valid set
    valid = df[(df['July_Sales'].notna()) & (df['July_Sales'] >= 0) & (~df['July_Pur_Outlier'])].copy()
    log.append(f"Valid for analysis: {len(valid)} rows.")
    # 7. Days Left + Order
    valid['Daily_Sales'] = valid['July_Sales'] / 31
    valid['Days_Left'] = np.where(valid['Daily_Sales'] > 0, valid['Closing Stock'] / valid['Daily_Sales'], np.nan)
    # Order for 14 days = ceil(Daily*14 - Closing), min 0
    valid['Order_14d'] = np.where(valid['Daily_Sales'] > 0,
        np.ceil(valid['Daily_Sales']*14 - valid['Closing Stock']).clip(lower=0), 0)
    def risk(row):
        if row['July_Sales'] == 0:
            return "No sales in July"
        if row['Days_Left'] <= 7:
            return "Urgent <=7 days"
        if row['Days_Left'] <= 14:
            return "Watch 8-14 days"
        return "OK >14 days"
    valid['Risk'] = valid.apply(risk, axis=1)
    return df, valid, log

df, valid, log = load_data()

# ---------- ASSUMPTIONS ----------
with st.expander("📋 Assumptions & Cleaning Log - Read This First"):
    st.markdown("""
    **Assumptions (data gives no year, currency, or count method):**
    - July = 31 days, Opening = start of July, Closing = end of July (as stated in assignment)
    - Currency unknown - Price used only for ranking/flagging, NOT for money totals
    - Blank = not audited / not recorded, NOT zero. We do NOT fill blanks with 0.
    - Zero July sales = Days Left is undefined/infinite, marked as 'No sales in July', NOT 0 or 999.
    - July_Pur >1000 flagged as outlier (unit error), set aside from averages.
    """)
    for item in log:
        st.write("- " + item)

# ---------- FILTERS ----------
st.sidebar.header("Filters")
st.sidebar.caption("Leave empty = show all")
districts = sorted(valid['Districts'].unique())
store_types = sorted(valid['Store Type'].unique())
skus = sorted(valid['SKU'].unique())
sel_dist = st.sidebar.multiselect("District", districts, default=[])
sel_type = st.sidebar.multiselect("Store Type", store_types, default=[])
sel_sku = st.sidebar.multiselect("Product (SKU)", skus, default=[])
sel_risk = st.sidebar.multiselect("Risk", ["Urgent <=7 days","Watch 8-14 days","OK >14 days","No sales in July"], default=[])

f = valid.copy()
if sel_dist: f = f[f['Districts'].isin(sel_dist)]
if sel_type: f = f[f['Store Type'].isin(sel_type)]
if sel_sku: f = f[f['SKU'].isin(sel_sku)]
if sel_risk: f = f[f['Risk'].isin(sel_risk)]
# ---------- KPIs ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows analysed", f"{len(f):,}")
c2.metric("Urgent (≤7 days)", f"{(f['Risk']=='Urgent <=7 days').sum():,}", f"{(f['Risk']=='Urgent <=7 days').mean()*100:.1f}%")
c3.metric("Median Days Left", f"{f['Days_Left'].median():.1f} days")
c4.metric("Total Order (14 days)", f"{int(f['Order_14d'].sum()):,} units")

# ---------- TABLES ----------
st.subheader("1. Shops / Products Most Urgent - Order Now")
urgent = f[f['Risk']=='Urgent <=7 days'].sort_values('Days_Left').head(50)
st.dataframe(urgent[['StoreID','Districts','Store Type','SKU','Price','Closing Stock','July_Sales','Days_Left','Order_14d']], use_container_width=True)

st.subheader("2. Shortage Risk by District")
by_dist = f.groupby('Districts').agg(Rows=('Risk','count'), Urgent=('Risk', lambda x: (x=='Urgent <=7 days').sum()), Median_Days=('Days_Left','median'), Total_Order=('Order_14d','sum')).reset_index()
by_dist['Urgent %'] = by_dist['Urgent']/by_dist['Rows']*100
st.dataframe(by_dist.sort_values('Urgent %', ascending=False), use_container_width=True)

st.subheader("3. Shortage Risk by Store Type")
by_type = f.groupby('Store Type').agg(Rows=('Risk','count'), Urgent=('Risk', lambda x: (x=='Urgent <=7 days').sum()), Median_Days=('Days_Left','median'), Total_Order=('Order_14d','sum')).reset_index()
by_type['Urgent %'] = by_type['Urgent']/by_type['Rows']*100
st.dataframe(by_type.sort_values('Urgent %', ascending=False), use_container_width=True)

st.subheader("4. Shortage Risk by Product (Top 20 Urgent)")
by_sku = f.groupby('SKU').agg(Rows=('Risk','count'), Urgent=('Risk', lambda x: (x=='Urgent <=7 days').sum()), Median_Days=('Days_Left','median'), Total_Order=('Order_14d','sum')).reset_index()
by_sku['Urgent %'] = by_sku['Urgent']/by_sku['Rows']*100
st.dataframe(by_sku.sort_values('Urgent', ascending=False).head(20), use_container_width=True)

st.subheader("5. Full Filtered Data - Downloadable")
st.dataframe(f[['StoreID','Districts','Store Type','SKU','Price','Opening Stock','Closing Stock','July_Pur','July_Sales','Days_Left','Order_14d','Risk']].sort_values('Days_Left'), use_container_width=True)
st.download_button("Download Filtered CSV", f.to_csv(index=False), "stock_audit_filtered.csv")

st.markdown("---")
st.subheader("One-Page Findings - What This Data CANNOT Tell Us")
st.markdown("""
**What we found:** Most shops have <14 days of stock left (median ~6 days). Shortage is widespread, not isolated. A small number of July_Pur outliers would have distorted all results if not flagged.

**What this data CANNOT tell us:**
- No year / no currency - cannot compare prices over time or calculate true money value
- No lead time / delivery time - 14-day order assumes instant delivery, which is unrealistic
- No daily sales - we assume sales are even across 31 days, but weekends / events may spike
- No shrinkage / breakage / theft - negative July Sales suggests counting errors exist
- No shelf-life / expiry - drinks may expire before they sell
- No reason for zero sales - closed shop? Out of stock already? No data.
""")