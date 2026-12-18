from datetime import date, timedelta
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["transaction_id", "item_name", "quantity_sold", "price", "stock_on_hand", "restock_level"]

SUPPORTED_EXTENSIONS = (".csv", ".xlsx")

ALL_DATA = "All data"
CUSTOM_RANGE = "Custom range"
PERIODS = [ALL_DATA, "Today", "Yesterday", "This week", "This month"]


def period_range(period, today=None):
    """Return (start, end) dates, both inclusive, for a named period. All data returns None."""
    today = today or date.today()

    if period == ALL_DATA:
        return None
    if period == "Today":
        return today, today
    if period == "Yesterday":
        yesterday = today - timedelta(days=1)
        return yesterday, yesterday
    if period == "This week":
        return today - timedelta(days=today.weekday()), today
    if period == "This month":
        return today.replace(day=1), today

    raise ValueError(f"Unknown report period: {period}")


def describe_period(date_range):
    if date_range is None:
        return "All sales in the file"

    start, end = date_range
    if start == end:
        return start.strftime("%d %B %Y")
    return f"{start.strftime('%d %B %Y')} to {end.strftime('%d %B %Y')}"


def is_supported_sales_file(file_path):
    return Path(str(file_path)).suffix.lower() in SUPPORTED_EXTENSIONS


def read_sales_file(file_path, nrows=None):
    """Read a CSV or the first sheet of an Excel .xlsx workbook into a DataFrame."""
    suffix = Path(str(file_path)).suffix.lower()

    if suffix == ".csv":
        df = read_csv(file_path, nrows)
    elif suffix == ".xlsx":
        df = pd.read_excel(file_path, sheet_name=0, engine="openpyxl", nrows=nrows)
    else:
        raise ValueError("Use a .csv or .xlsx sales file.")

    # Excel headings can be numbers or dates; the column mapping compares text.
    df.columns = [str(column) for column in df.columns]
    return df


def read_csv(file_path, nrows=None):
    """Read a CSV saved as UTF-8 (with or without Excel's marker) or, failing that, Windows' own encoding.

    thousands="," lets prices like "1,180" through, as Excel writes them.
    """
    try:
        return pd.read_csv(file_path, nrows=nrows, encoding="utf-8-sig", thousands=",")
    except UnicodeDecodeError:
        return pd.read_csv(file_path, nrows=nrows, encoding="cp1252", thousands=",")


FIELD_LABELS = {
    "transaction_id": "Transaction ID",
    "item_name": "Product Name",
    "quantity_sold": "Quantity Sold",
    "price": "Unit Price",
    "stock_on_hand": "Stock on Hand",
    "restock_level": "Restock Level",
}


def to_numbers(values, field, column_name):
    """Convert a column to numbers, naming the first bad cell if any (row numbers match the spreadsheet)."""
    numbers = pd.to_numeric(values, errors="coerce")
    bad = numbers.isna() & values.notna() & (values.astype("string").str.strip() != "")
    if bad.any():
        row = bad.idxmax()
        raise ValueError(
            f"The {FIELD_LABELS[field]} column ('{column_name}') should only hold numbers, "
            f"but row {row + 2} has \"{values[row]}\". Fix that cell in your sales file and refresh."
        )
    return numbers


def read_column_names(file_path):
    columns = read_sales_file(file_path, nrows=0).columns.tolist()
    if not columns:
        raise ValueError("The sales file has no column headings.")
    return columns


# Headings people commonly use for each field, compared without case, spaces, dashes or underscores.
COLUMN_SYNONYMS = {
    "transaction_id": ["transaction id", "transaction", "receipt", "receipt no", "receipt number", "invoice", "invoice no", "sale id", "id"],
    "item_name": ["item name", "item", "product", "product name", "name", "description"],
    "quantity_sold": ["quantity sold", "quantity", "qty", "qty sold", "units", "units sold"],
    "price": ["price", "unit price", "selling price", "price each"],
    "stock_on_hand": ["stock on hand", "stock", "in stock", "stock left", "balance", "closing stock"],
    "restock_level": ["restock level", "reorder level", "reorder at", "reorder", "restock", "restock at", "minimum stock", "min stock"],
}


def normalise_heading(heading):
    return " ".join(str(heading).lower().replace("_", " ").replace("-", " ").split())


def guess_column_mapping(columns):
    """Match the file's headings to report fields. Returns (mapping, unmatched fields).

    Each heading is used at most once; fields with no likely heading are left out of the mapping.
    """
    by_name = {}
    for column in columns:
        by_name.setdefault(normalise_heading(column), column)

    mapping, used = {}, set()
    for field in REQUIRED_COLUMNS:
        for synonym in COLUMN_SYNONYMS[field]:
            column = by_name.get(synonym)
            if column is not None and column not in used:
                mapping[field] = column
                used.add(column)
                break

    unmatched = [field for field in REQUIRED_COLUMNS if field not in mapping]
    return mapping, unmatched


def guess_date_column(columns, exclude=()):
    return next((column for column in columns if "date" in str(column).lower() and column not in exclude), "")


def date_column_warning(config, period):
    """Why a dated period (Yesterday, Today...) will show every sale instead, or "" when it won't."""
    if config.get("date_column") or not period or period == ALL_DATA:
        return ""
    return (
        f"Your sales file has no date column chosen, so \"{period}\" will cover every sale in the file. "
        "Choose the sale date column on the Sales Data page."
    )


def load_sales_data(file_path, column_mapping=None, date_column=None):
    df = read_sales_file(file_path)
    column_mapping = column_mapping or {column: column for column in REQUIRED_COLUMNS}

    missing_mappings = set(REQUIRED_COLUMNS) - set(column_mapping)
    if missing_mappings:
        raise ValueError(f"Missing column mappings: {', '.join(sorted(missing_mappings))}")

    wanted_columns = set(column_mapping.values()) | ({date_column} if date_column else set())
    missing_columns = wanted_columns - set(df.columns)
    if missing_columns:
        raise ValueError(
            f"Missing columns in the sales file: {', '.join(sorted(missing_columns))}. "
            "If the headings changed, match them again on the Sales Data page."
        )

    dates = df[date_column] if date_column else None
    df = df.rename(columns={source: target for target, source in column_mapping.items()})

    if df.empty:
        raise ValueError("The sales file has headings but no sales yet. Add at least one sale and refresh.")

    for column in ["quantity_sold", "price", "stock_on_hand", "restock_level"]:
        df[column] = to_numbers(df[column], column, column_mapping[column])

    for column in ["item_name", "transaction_id"]:
        empty = df[column].isna()
        if empty.any():
            raise ValueError(
                f"Row {empty.idxmax() + 2} of the sales file has no {FIELD_LABELS[column]}. Fill it in and refresh."
            )

    if dates is not None:
        df["date"] = parse_dates(dates, date_column)

    return df


def parse_dates(values, column_name):
    """Parse a date column. Day-first dates (17/12/2026) and ISO dates (2026-12-17) both work."""
    text = values.astype("string").str.strip()
    # pandas reads 2026-11-07 as 11 July when dayfirst=True, so parse year-first dates separately.
    year_first = text.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}").fillna(False).astype(bool)

    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    if year_first.any():
        parsed[year_first] = pd.to_datetime(text[year_first], yearfirst=True, format="mixed", errors="coerce")
    if (~year_first).any():
        parsed[~year_first] = pd.to_datetime(text[~year_first], dayfirst=True, format="mixed", errors="coerce")

    bad_rows = [index + 2 for index in parsed[parsed.isna()].index]
    if bad_rows:
        shown = ", ".join(str(row) for row in bad_rows[:5])
        more = f" and {len(bad_rows) - 5} more" if len(bad_rows) > 5 else ""
        raise ValueError(f"Could not read the dates in column '{column_name}' on row {shown}{more}. Use a format like 17/12/2026 or 2026-12-17.")

    return parsed.dt.normalize()


def filter_by_date(df, start, end):
    dates = df["date"].dt.date
    return df[(dates >= start) & (dates <= end)]


def calculate_sales_metrics(df):
    if df.empty:
        return {"total_revenue": 0, "total_transactions": 0, "top_selling_item": "No sales", "top_selling_quantity": 0}

    df = df.copy()
    df["revenue"] = df["quantity_sold"] * df["price"]

    item_sales = df.groupby("item_name")["quantity_sold"].sum()

    return {
        "total_revenue": df["revenue"].sum(),
        "total_transactions": df["transaction_id"].nunique(),
        "top_selling_item": item_sales.idxmax(),
        "top_selling_quantity": item_sales.max()
    }


def revenue_by_item(df, limit=5):
    """The items that earned the most in df, highest first, as a Series of revenue by item name."""
    if df.empty:
        return pd.Series(dtype="float64")

    revenue = (df["quantity_sold"] * df["price"]).groupby(df["item_name"].astype(str)).sum()
    return revenue.sort_values(ascending=False, kind="stable").head(limit)


def revenue_over_time(df, max_days=31):
    """Revenue over time as ("day" or "month", [(label, revenue), ...]), oldest first.

    Ranges longer than max_days are grouped by month so the chart stays readable.
    The list is empty when there is no date column or no sales.
    """
    # A sales file can have its own "date" column of text; only a parsed date column counts.
    if df.empty or "date" not in df.columns or not pd.api.types.is_datetime64_any_dtype(df["date"]):
        return "day", []

    revenue = (df["quantity_sold"] * df["price"]).groupby(df["date"]).sum().sort_index()
    first, last = revenue.index.min(), revenue.index.max()

    if (last - first).days < max_days:
        # Fill missing days with zero so a quiet day shows as a gap, not as a skipped bar.
        days = pd.date_range(first, last, freq="D")
        revenue = revenue.reindex(days, fill_value=0)
        return "day", [(day.strftime("%d %b"), float(value)) for day, value in revenue.items()]

    monthly = revenue.groupby(revenue.index.to_period("M")).sum()
    months = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M")
    monthly = monthly.reindex(months, fill_value=0)
    return "month", [(month.strftime("%b %Y"), float(value)) for month, value in monthly.items()]


def check_inventory(df):
    if "date" in df.columns:
        df = df.sort_values("date", kind="stable")

    inventory = df.groupby("item_name").agg(
        stock_on_hand=("stock_on_hand", "last"),
        restock_level=("restock_level", "last")
    )

    return inventory[inventory["stock_on_hand"] <= inventory["restock_level"]]


def restock_list(low_stock):
    """Low-stock items as a list of dicts, most urgent first: out of stock, then lowest stock compared with its restock level."""
    rows = [
        {"item": str(item), "stock_on_hand": row["stock_on_hand"], "restock_level": row["restock_level"], "out_of_stock": row["stock_on_hand"] <= 0}
        for item, row in low_stock.iterrows()
    ]

    def urgency(row):
        level = row["restock_level"]
        share_left = row["stock_on_hand"] / level if level > 0 else 0
        return (not row["out_of_stock"], share_left, row["item"].lower())

    return sorted(rows, key=urgency)


def generate_sales_report(file_path, column_mapping=None, date_column=None, date_range=None):
    """Build the report. date_range is an inclusive (start, end) pair of dates, or None for all data.

    Sales figures cover only the chosen dates. Stock levels use the latest record up to the end date.
    """
    if date_range is not None and not date_column:
        raise ValueError("Choose a date column on the Sales Data page to filter by date.")

    df = load_sales_data(file_path, column_mapping, date_column)
    period_sales = df
    stock_records = df

    if date_range is not None:
        start, end = date_range
        period_sales = filter_by_date(df, start, end)
        stock_records = df[df["date"].dt.date <= end]

    return {
        "metrics": calculate_sales_metrics(period_sales),
        "low_stock": check_inventory(stock_records),
        "period": describe_period(date_range),
        "top_items": revenue_by_item(period_sales),
        "revenue_over_time": revenue_over_time(period_sales) if date_column else ("day", []),
    }
