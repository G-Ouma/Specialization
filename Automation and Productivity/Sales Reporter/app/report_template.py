from html import escape

def generate_html_report(metrics, low_stock, currency="KES", business_name="My Business", period=None):
    low_stock_rows = "".join(
        f"<tr><td>{escape(str(item))}</td><td>{row['stock_on_hand']}</td><td>{row['restock_level']}</td></tr>"
        for item, row in low_stock.iterrows()
    )

    if not low_stock_rows:
        low_stock_rows = "<tr><td colspan='3'>No items require restocking.</td></tr>"

    return f"""
    <html>
        <body style="font-family: Arial, sans-serif; color: #333;">
            <h2 style="color:#176B45;"> Daily Sales Report</h2>
            <p><b>{escape(str(business_name))}</b></p>
            {f"<p>Period: {escape(str(period))}</p>" if period else ""}
            <h3>Sales Summary</h3>
            <p><strong>Total Revenue:</strong> {currency} {metrics['total_revenue']:,.2f}</p>
            <p><strong>Total Transactions:</strong> {metrics['total_transactions']}</p>
            <p><strong>Top Selling Item:</strong> {escape(str(metrics['top_selling_item']))} ({metrics['top_selling_quantity']} units)</p>
            <h3>Low Stock Alert</h3>
            <table border="1" cellpadding="8" cellspacing="0">
                <tr><th>Item</th><th>Stock on Hand</th><th>Restock Level</th></tr>
                {low_stock_rows}
            </table>
        </body>
    </html>
    """
