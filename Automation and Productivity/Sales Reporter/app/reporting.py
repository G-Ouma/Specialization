import pandas as pd

REQUIRED_COLUMNS = ["transaction_id", "item_name", "quantity_sold", "price", "stock_on_hand", "restock_level"]


def load_sales_data(file_path, column_mapping=None):
    df = pd.read_csv(file_path)
    column_mapping = column_mapping or {column: column for column in REQUIRED_COLUMNS}

    missing_mappings = set(REQUIRED_COLUMNS) - set(column_mapping)
    if missing_mappings:
        raise ValueError(f"Missing column mappings: {', '.join(sorted(missing_mappings))}")

    missing_columns = set(column_mapping.values()) - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing_columns))}")

    df = df.rename(columns={source: target for target, source in column_mapping.items()})

    if df.empty:
        raise ValueError("The sales CSV contains no records.")

    for column in ["quantity_sold", "price", "stock_on_hand", "restock_level"]:
        df[column] = pd.to_numeric(df[column], errors="raise")

    if df["item_name"].isna().any() or df["transaction_id"].isna().any():
        raise ValueError("Item names and transaction IDs cannot be empty.")

    return df


def calculate_sales_metrics(df):
    df = df.copy()
    df["revenue"] = df["quantity_sold"] * df["price"]

    item_sales = df.groupby("item_name")["quantity_sold"].sum()

    return {
        "total_revenue": df["revenue"].sum(),
        "total_transactions": df["transaction_id"].nunique(),
        "top_selling_item": item_sales.idxmax(),
        "top_selling_quantity": item_sales.max()
    }


def check_inventory(df):
    inventory = df.groupby("item_name").agg(
        stock_on_hand=("stock_on_hand", "last"),
        restock_level=("restock_level", "last")
    )

    return inventory[inventory["stock_on_hand"] <= inventory["restock_level"]]


def generate_sales_report(file_path, column_mapping=None):
    df = load_sales_data(file_path, column_mapping)
    metrics = calculate_sales_metrics(df)
    low_stock = check_inventory(df)

    return {
        "metrics": metrics,
        "low_stock": low_stock
    }
