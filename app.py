from flask import Flask, request, redirect, render_template_string

app = Flask(__name__)

# Temporary in-memory storage
inventory = []

# HTML Template (Frontend + CSS inside)
template = """
<!DOCTYPE html>
<html>
<head>
    <title>Retail Warehouse Management</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            background-color: #f4f6f9;
            margin: 0;
            padding: 0;
        }

        header {
            background-color: #2c3e50;
            color: white;
            padding: 15px;
            text-align: center;
        }

        .container {
            width: 80%;
            margin: 30px auto;
        }

        .card {
            background: white;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0px 2px 8px rgba(0,0,0,0.1);
        }

        input {
            padding: 8px;
            margin: 5px;
            width: 200px;
        }

        button {
            padding: 8px 15px;
            background-color: #27ae60;
            color: white;
            border: none;
            cursor: pointer;
            border-radius: 5px;
        }

        button:hover {
            background-color: #219150;
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        th, td {
            padding: 10px;
            border-bottom: 1px solid #ddd;
            text-align: center;
        }

        th {
            background-color: #34495e;
            color: white;
        }
    </style>
</head>
<body>

<header>
    <h1>Retail Warehouse Management System</h1>
</header>

<div class="container">

    <div class="card">
        <h2>Add Product</h2>
        <form method="POST" action="/add">
            <input type="text" name="name" placeholder="Product Name" required>
            <input type="number" name="quantity" placeholder="Quantity" required>
            <input type="number" name="price" placeholder="Price" required>
            <button type="submit">Add Product</button>
        </form>
    </div>

    <div class="card">
        <h2>Inventory Dashboard</h2>
        <table>
            <tr>
                <th>Product Name</th>
                <th>Quantity</th>
                <th>Price</th>
            </tr>
            {% for item in inventory %}
            <tr>
                <td>{{ item.name }}</td>
                <td>{{ item.quantity }}</td>
                <td>₹ {{ item.price }}</td>
            </tr>
            {% endfor %}
        </table>
    </div>

</div>

</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(template, inventory=inventory)

@app.route("/add", methods=["POST"])
def add_product():
    name = request.form["name"]
    quantity = request.form["quantity"]
    price = request.form["price"]

    inventory.append({
        "name": name,
        "quantity": quantity,
        "price": price
    })

    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)