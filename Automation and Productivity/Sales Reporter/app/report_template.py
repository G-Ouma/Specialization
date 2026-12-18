from html import escape

def generate_html_report(metrics, low_stock, currency="KES", business_name="My Business", period=None):
    low_stock_rows = "".join(
        f"<tr><td>{escape(str(item))}</td><td>{row['stock_on_hand']}</td><td>{row['restock_level']}</td></tr>"
        for item, row in low_stock.iterrows()
    )

    if not low_stock_rows:
        low_stock_rows = "<tr><td colspan='3'>No items require restocking.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8">
        <title>Daily Sales Report</title>
    </head>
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


def generate_text_report(metrics, low_stock, currency="KES", business_name="My Business", period=None):
    """Plain-text version of the report, sent alongside the HTML so both parts say the same thing."""
    lines = ["Daily Sales Report", str(business_name)]
    if period:
        lines.append(f"Period: {period}")
    lines += [
        "",
        "Sales Summary",
        f"Total Revenue: {currency} {metrics['total_revenue']:,.2f}",
        f"Total Transactions: {metrics['total_transactions']}",
        f"Top Selling Item: {metrics['top_selling_item']} ({metrics['top_selling_quantity']} units)",
        "",
        "Low Stock Alert",
    ]
    if low_stock.empty:
        lines.append("No items require restocking.")
    else:
        for item, row in low_stock.iterrows():
            lines.append(f"- {item}: {row['stock_on_hand']} in stock (restock at {row['restock_level']})")
    return "\n".join(lines) + "\n"


def todo_section_html(todos):
    """The to-do list as an HTML block, for the reminder email or the top of a combined report."""
    if not todos:
        items = "<li>Nothing on your list today.</li>"
    else:
        items = "".join(f"<li style='margin:4px 0;'>{escape(str(todo))}</li>" for todo in todos)
    return f"""<h3>Today's To-do List</h3>
            <ul style="padding-left:20px;">{items}</ul>"""


def todo_section_text(todos):
    lines = ["Today's To-do List"]
    lines += [f"[ ] {todo}" for todo in todos] if todos else ["Nothing on your list today."]
    return "\n".join(lines) + "\n"


def generate_html_todo_email(todos, business_name="My Business"):
    return f"""<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8">
        <title>To-do List</title>
    </head>
        <body style="font-family: Arial, sans-serif; color: #333;">
            <h2 style="color:#176B45;">Good morning</h2>
            <p><b>{escape(str(business_name))}</b></p>
            {todo_section_html(todos)}
        </body>
    </html>
    """


def generate_text_todo_email(todos, business_name="My Business"):
    return f"Good morning\n{business_name}\n\n{todo_section_text(todos)}"


def add_todos_to_report(html, text, todos):
    """Put the to-do list at the top of a report, for the combined morning email."""
    marker = "<h3>Sales Summary</h3>"
    html = html.replace(marker, f"{todo_section_html(todos)}\n            {marker}", 1)
    first_blank = text.find("\n\n")
    text = text[:first_blank + 2] + todo_section_text(todos) + "\n" + text[first_blank + 2:] if first_blank != -1 else todo_section_text(todos) + "\n" + text
    return html, text
