import os
import getpass
import hashlib
import datetime
import re
from db_manager import (
    init_db, add_customer, get_customer_by_login, get_customer_by_email_or_phone,
    add_menu_item, update_menu_item, delete_menu_item, get_all_menu, search_menu_by_name, search_menu_by_category,
    get_menu_item, create_order, get_orders_by_user, get_all_orders, update_order_status, seed_sample_menu
)

# ----------------- Validation functions -----------------
def validate_email(email: str) -> bool:
    """
    Realistic email validation (not full RFC, but robust for real-world use).
    Accepts alphanum and . _ % + - in local part, domain labels separated by dots,
    top-level domain at least 2 letters.
    """
    pattern = r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone: str) -> bool:
    """
    Real-world phone validation:
      - Accepts:
        - 10-digit local numbers starting with 6-9 (India)
        - Optional country code like +91 or 91 or 001 followed by local number
      - Disallows letters and punctuation except leading +
    """
    phone = phone.strip()
    # remove spaces and dashes commonly used
    cleaned = re.sub(r'[\s\-]', '', phone)
    # If starts with '+', keep it; otherwise only digits
    if cleaned.startswith('+'):
        cleaned_digits = cleaned[1:]
        if not cleaned_digits.isdigit():
            return False
        # allow country code (1-3 digits) + 10 digits local OR allow variable lengths (fallback)
        if len(cleaned_digits) >= 10 and len(cleaned_digits) <= 13:
            return True
        return False
    else:
        if not cleaned.isdigit():
            return False
        # If 10 digits, ensure it starts with 6-9 (India)
        if len(cleaned) == 10 and re.match(r'^[6-9]\d{9}$', cleaned):
            return True
        # If longer (country code included), accept if 11-13 digits
        if 11 <= len(cleaned) <= 13:
            return True
        return False

def validate_password(password: str) -> bool:
    """
    Strong password:
      - at least 8 chars
      - at least 1 lowercase, 1 uppercase, 1 digit, 1 special char
    """
    if len(password) < 8:
        return False
    if not re.search(r'[a-z]', password): return False
    if not re.search(r'[A-Z]', password): return False
    if not re.search(r'\d', password): return False
    if not re.search(r'[@$!%*?&\#^()_\-+=]', password): return False
    return True

def hash_password_sha256(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

# ----------------- UI Helpers -----------------
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def pause():
    input("\nPress Enter to continue...")

def prompt_number(prompt_text, min_val=None, max_val=None):
    while True:
        v = input(prompt_text).strip()
        if not v.isdigit():
            print("Please enter a valid number.")
            continue
        n = int(v)
        if min_val is not None and n < min_val:
            print(f"Value must be >= {min_val}.")
            continue
        if max_val is not None and n > max_val:
            print(f"Value must be <= {max_val}.")
            continue
        return n

# ----------------- Customer flows -----------------
def register_flow():
    clear_screen()
    print("=== Customer Registration ===")
    login_id = input("User ID (login id): ").strip()
    if not login_id:
        print("User ID is mandatory.")
        pause(); return

    if get_customer_by_login(login_id):
        print("User ID already exists. Choose another.")
        pause(); return

    name = input("Full name: ").strip()
    if not name:
        print("Name is mandatory."); pause(); return

    # Email
    while True:
        email = input("Email: ").strip().lower()
        if not email:
            print("Email is mandatory.")
            continue
        if not validate_email(email):
            print("Invalid email format. Example: user@example.com")
            continue
        # unique check
        existing = get_customer_by_email_or_phone(email)
        if existing:
            print("Email already registered.")
            return
        break

    address = input("Address: ").strip()
    if not address:
        print("Address is mandatory."); pause(); return

    # Phone
    while True:
        phone = input("Phone (e.g. 9876543210 or +919876543210): ").strip()
        if not phone:
            print("Phone is mandatory.")
            continue
        if not validate_phone(phone):
            print("Invalid phone number. Examples: 9876543210 or +919876543210")
            continue
        existing = get_customer_by_email_or_phone(phone)
        if existing:
            print("Phone already registered.")
            return
        break

    # Password
    while True:
        try:
            pwd = getpass.getpass("Password: ")
        except Exception:
            # Fallback if getpass fails
            print("Enter password (input will be visible): ")
            pwd = input()
        if not validate_password(pwd):
            print("Password must be 8+ chars, include upper+lower+digit+special.")
            continue
        try:
            pwd2 = getpass.getpass("Confirm Password: ")
        except:
            # Fallback if getpass fails
            print("Confirm password (input will be visible): ")
            pwd2 = input()
        if pwd != pwd2:
            print("Passwords do not match.")
            continue
        break

    pwd_hash = hash_password_sha256(pwd)
    ok, err = add_customer(login_id, name, email, address, phone, pwd_hash)
    if ok:
        print("Registration successful. You can now login.")
    else:
        print(f"Registration failed: {err}")
    pause()

def login_flow():
    clear_screen()
    print("=== User Login ===")
    login_id = input("Login ID: ").strip()
    pwd = getpass.getpass("Password: ")
    row = get_customer_by_login(login_id)
    if not row:
        print("Invalid credentials.")
        pause(); return None
    stored_hash = row['password_hash']
    if stored_hash != hash_password_sha256(pwd):
        print("Invalid credentials.")
        pause(); return None
    print(f"Welcome, {row['name']}!")
    pause()
    return row  # sqlite3.Row

# ----------------- Customer Dashboard -----------------
def customer_dashboard(user_row):
    user_login = user_row['login_id']
    while True:
        clear_screen()
        print(f"=== Customer Dashboard ({user_login}) ===")
        print("1. View Menu")
        print("2. Search Menu")
        print("3. Place Order")
        print("4. Order History")
        print("5. Logout")
        ch = input("Choose: ").strip()
        if ch == '1':
            menu_view(only_available=True)
        elif ch == '2':
            menu_search_flow()
        elif ch == '3':
            place_order_flow(user_login)
        elif ch == '4':
            order_history_flow(user_login)
        elif ch == '5':
            break
        else:
            print("Invalid choice.")
            pause()

# ----------------- Menu Viewing / Searching -----------------
def menu_view(only_available=True):
    clear_screen()
    items = get_all_menu(only_available=only_available)
    print("=== Food Menu ===")
    if not items:
        print("No menu items.")
    else:
        print(f"{'ID':<4} {'Name':<25} {'Category':<15} {'Price':<8} {'Available'}")
        print("-"*70)
        for it in items:
            avail = "Yes" if it['availability'] == 1 else "No"
            print(f"{it['food_id']:<4} {it['name'][:25]:<25} {it['category'][:15]:<15} ₹{it['price']:<7.2f} {avail}")
    pause()

def menu_search_flow():
    while True:
        clear_screen()
        print("=== Search Menu ===")
        print("1. Search by name")
        print("2. Search by category")
        print("3. Back")
        ch = input("Choose: ").strip()
        if ch == '1':
            q = input("Enter name to search: ").strip()
            results = search_menu_by_name(q)
            print_results_menu(results)
            pause()
        elif ch == '2':
            q = input("Enter category to search: ").strip()
            results = search_menu_by_category(q)
            print_results_menu(results)
            pause()
        elif ch == '3':
            break
        else:
            print("Invalid choice.")
            pause()

def print_results_menu(results):
    clear_screen()
    if not results:
        print("No items found.")
        return
    print(f"{'ID':<4} {'Name':<25} {'Category':<15} {'Price':<8}")
    print("-"*60)
    for it in results:
        print(f"{it['food_id']:<4} {it['name'][:25]:<25} {it['category'][:15]:<15} ₹{it['price']:<7.2f}")

# ----------------- Place Order -----------------
def place_order_flow(user_login):
    clear_screen()
    print("=== Place Order ===")
    menu = get_all_menu(only_available=True)
    if not menu:
        print("No items available.")
        pause(); return
    print(f"{'ID':<4} {'Name':<25} {'Category':<15} {'Price':<8}")
    print("-"*60)
    for it in menu:
        print(f"{it['food_id']:<4} {it['name'][:25]:<25} {it['category'][:15]:<15} ₹{it['price']:<7.2f}")

    items_to_order = []
    while True:
        fid = input("Enter Food ID to add (or 'done'): ").strip()
        if fid.lower() in ('done', 'd'):
            break
        if not fid.isdigit():
            print("Enter a numeric Food ID.")
            continue
        fid = int(fid)
        item = get_menu_item(fid)
        if not item:
            print("Invalid Food ID or item not available.")
            continue
        qty = input("Quantity: ").strip()
        if not qty.isdigit() or int(qty) <= 0:
            print("Enter valid quantity.")
            continue
        qty = int(qty)
        items_to_order.append({
            'food_id': item['food_id'],
            'food_name': item['name'],
            'category': item['category'],
            'quantity': qty,
            'price': item['price']
        })
        print(f"Added {qty} x {item['name']}")

    if not items_to_order:
        print("No items selected. Order cancelled.")
        pause(); return

    total = sum(i['price'] * i['quantity'] for i in items_to_order)
    print(f"\nOrder Summary: Total = ₹{total:.2f}")
    confirm = input("Confirm order? (y/n): ").strip().lower()
    if confirm != 'y':
        print("Order cancelled.")
        pause(); return

    ok, out = create_order(user_login, items_to_order)
    if ok:
        print(f"Order placed successfully. Order ID: {out}")
    else:
        print(f"Failed to place order: {out}")
    pause()

# ----------------- Order History -----------------
def order_history_flow(user_login):
    clear_screen()
    print("=== Your Orders ===")
    orders = get_orders_by_user(user_login)
    if not orders:
        print("No orders found.")
        pause(); return
    for o, items in orders:
        print("-"*60)
        print(f"Order ID: {o['order_id']}  Date: {o['order_date']}  Total: ₹{o['total']:.2f}  Status: {o['status']}")
        print("Items:")
        for it in items:
            print(f"  - {it['food_name']} | {it['category']} | Qty: {it['quantity']} | ₹{it['price']:.2f}")
    print("-"*60)
    pause()

# ----------------- Admin flows -----------------
def admin_dashboard(admin_row):
    while True:
        clear_screen()
        print("=== Admin Dashboard ===")
        print("1. View All Orders")
        print("2. Manage Menu")
        print("3. Logout")
        ch = input("Choose: ").strip()
        if ch == '1':
            admin_view_all_orders()
        elif ch == '2':
            admin_manage_menu()
        elif ch == '3':
            break
        else:
            print("Invalid choice.")
            pause()

def admin_view_all_orders():
    clear_screen()
    print("=== All Orders ===")
    orders = get_all_orders()
    if not orders:
        print("No orders.")
        pause(); return
    for o, items in orders:
        print("-"*80)
        print(f"Order ID: {o['order_id']} | User: {o['user_login']} | Date: {o['order_date']} | Total: ₹{o['total']:.2f} | Status: {o['status']}")
        print("Items:")
        for it in items:
            print(f"  - {it['food_name']} | {it['category']} | Qty: {it['quantity']} | ₹{it['price']:.2f}")
        # allow update status interactively
        print("")
        ans = input("Change status to Delivered? (y/n/skip): ").strip().lower()
        if ans == 'y':
            update_order_status(o['order_id'], 'Delivered')
            print("Status updated to Delivered.")
        elif ans == 'skip':
            print("Skipped.")
        # continue to next order
    pause()

def admin_manage_menu():
    while True:
        clear_screen()
        print("=== Manage Menu ===")
        print("1. View All Menu Items")
        print("2. Add Menu Item")
        print("3. Edit Menu Item")
        print("4. Delete Menu Item")
        print("5. Toggle Availability")
        print("6. Back")
        ch = input("Choose: ").strip()
        if ch == '1':
            menu_view(only_available=False)
        elif ch == '2':
            admin_add_menu_item()
        elif ch == '3':
            admin_edit_menu_item()
        elif ch == '4':
            admin_delete_menu_item()
        elif ch == '5':
            admin_toggle_availability()
        elif ch == '6':
            break
        else:
            print("Invalid choice.")
            pause()

def admin_add_menu_item():
    clear_screen()
    print("=== Add Menu Item ===")
    name = input("Name: ").strip()
    category = input("Category: ").strip()
    try:
        price = float(input("Price (e.g. 49.99): ").strip())
    except:
        print("Invalid price.")
        pause(); return
    add_menu_item(name, category, price)
    print("Menu item added.")
    pause()

def admin_edit_menu_item():
    clear_screen()
    print("=== Edit Menu Item ===")
    menu_view(only_available=False)
    fid = input("Enter Food ID to edit: ").strip()
    if not fid.isdigit():
        print("Invalid ID.")
        pause(); return
    fid = int(fid)
    item = get_menu_item(fid)
    if not item:
        print("Item not found or not available.")
        pause(); return
    print(f"Editing {item['name']}. Press Enter to keep current value.")
    new_name = input(f"Name [{item['name']}]: ").strip() or item['name']
    new_cat = input(f"Category [{item['category']}]: ").strip() or item['category']
    price_input = input(f"Price [₹{item['price']:.2f}]: ").strip()
    try:
        new_price = float(price_input) if price_input else item['price']
    except:
        print("Invalid price.")
        pause(); return
    update_menu_item(fid, name=new_name, category=new_cat, price=new_price)
    print("Menu item updated.")
    pause()

def admin_delete_menu_item():
    clear_screen()
    print("=== Delete Menu Item ===")
    menu_view(only_available=False)
    fid = input("Enter Food ID to delete: ").strip()
    if not fid.isdigit():
        print("Invalid ID.")
        pause(); return
    fid = int(fid)
    delete_menu_item(fid)
    print("Item deleted (if existed).")
    pause()

def admin_toggle_availability():
    clear_screen()
    print("=== Toggle Availability ===")
    menu_view(only_available=False)
    fid = input("Enter Food ID to toggle availability: ").strip()
    if not fid.isdigit():
        print("Invalid ID.")
        pause(); return
    fid = int(fid)
    # fetch item to know current availability
    all_items = get_all_menu(only_available=False)
    found = None
    for it in all_items:
        if it['food_id'] == fid:
            found = it
            break
    if not found:
        print("Item not found.")
        pause(); return
    new_avail = 0 if found['availability'] == 1 else 1
    update_menu_item(fid, availability=new_avail)
    print(f"Availability toggled to {'Available' if new_avail==1 else 'Unavailable'}.")
    pause()

# ----------------- Main navigation -----------------
def main():
    init_db()
    # Seed sample menu if menu empty (optional)
    if len(get_all_menu(only_available=False)) == 0:
        seed_sample_menu()
    while True:
        clear_screen()
        print("=== Canteen Management System ===")
        print("1. Customer Registration")
        print("2. Login (Customer/Admin)")
        print("3. Exit")
        choice = input("Choose: ").strip()
        if choice == '1':
            register_flow()
        elif choice == '2':
            user = login_flow()
            if user:
                if user['login_id'] == 'admin':
                    admin_dashboard(user)
                else:
                    customer_dashboard(user)
        elif choice == '3':
            print("Goodbye!")
            break
        else:
            print("Invalid choice.")
            pause()

if __name__ == "__main__":
    main()
