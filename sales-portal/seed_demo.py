"""Loads DEMO data so every screen has something to show. Run once after schema_sales.sql:

    py seed_demo.py

Creates 1 Sales Manager + 2 Sales Executives (password: Sales@123) and sample records.
All names, phone numbers and amounts are made up. Delete the demo rows before real use.
"""
import random
from datetime import datetime, timedelta

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

from sales_portal.db import db_cursor

load_dotenv()
random.seed(7)
now = datetime.now().replace(second=0, microsecond=0)

NAMES = ["Anil Reddy", "Priya Sharma", "Suresh Kumar", "Lakshmi Devi", "Rahul Verma", "Sneha Rao", "Kiran Patel",
         "Meena Iyer", "Vikram Singh", "Divya Nair", "Arjun Goud", "Farah Khan", "Naveen Babu", "Pooja Mehta",
         "Ravi Teja", "Swathi Reddy", "Imran Ali", "Harini K", "Sandeep Joshi", "Anitha Raj", "Mohan Das",
         "Kavya Menon", "Prakash Yadav", "Rekha Pillai", "Ganesh Naidu", "Sana Fatima", "Dinesh Chandra",
         "Bhavana S", "Ashok Varma", "Tejaswini P", "Manoj Gupta", "Nandini Rao", "Satish Kumar", "Uma Maheswari",
         "Yash Agarwal", "Deepa Thomas", "Venkat Rao", "Shruti Jain", "Rakesh Bhat", "Ishita Kapoor"]
PROPS = [("Contemporary 3 BHK, Nanakramguda", 18500000), ("Premium Family Apartment, Kondapur", 12500000),
         ("Modern Villa with Garden, Kokapet", 32500000), ("Luxury 3 BHK, Nallagandla", 14200000),
         ("Family Villa, Tellapur", 24500000), ("Independent Home, Manikonda", 9800000),
         ("Premium Apartment near ORR, Kompally", 8900000), ("Independent Family House, LB Nagar", 7800000)]
SOURCES = ["Website", "Referral", "Walk-in", "Social Media", "Broker", "Phone Call", "Property Portal"]
STATUS = ["New"] * 8 + ["Contacted"] * 8 + ["Qualified"] * 6 + ["Site Visit"] * 5 + ["Negotiation"] * 4 + ["Lost"] * 4
CITIES = ["Hyderabad", "Hyderabad", "Secunderabad", "Vijayawada", "Warangal"]

with db_cursor(commit=True) as cur:
    cur.execute("SELECT COUNT(*) AS c FROM sales_leads")
    if cur.fetchone()["c"]:
        raise SystemExit("Demo data skipped: sales_leads already has rows.")

    pw = generate_password_hash("Sales@123")
    team = [("Meghana Rao", "manager@dreamhomes.test", "Sales Manager", "9000000101"),
            ("Arun Kumar", "agent1@dreamhomes.test", "Sales Agent", "9000000102"),
            ("Sravani Reddy", "agent2@dreamhomes.test", "Sales Agent", "9000000103")]
    ids = {}
    for name, email, role, mobile in team:
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        row = cur.fetchone()
        if row:
            ids[email] = row["id"]
            continue
        cur.execute("INSERT INTO users (full_name, email, mobile, city, role, password_hash) VALUES (%s,%s,%s,'Hyderabad',%s,%s)",
                    (name, email, "+91" + mobile, role, pw))
        ids[email] = cur.lastrowid
    agents = [ids["agent1@dreamhomes.test"], ids["agent2@dreamhomes.test"]]
    manager = ids["manager@dreamhomes.test"]

    lead_ids = []
    for i, name in enumerate(NAMES):
        prop, price = random.choice(PROPS)
        owner = None if i % 10 == 9 else agents[i % 2]
        created = now - timedelta(days=random.randint(0, 150), hours=random.randint(0, 20))
        cur.execute(
            """INSERT INTO sales_leads (full_name, email, phone, city, source, status, priority, budget,
                                        property_interest, notes, assigned_to, created_by, created_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (name, name.split()[0].lower() + f"{i}@example.com", f"+91900000{i + 1:04d}", random.choice(CITIES),
             random.choice(SOURCES), random.choice(STATUS), random.choice(["Hot", "Warm", "Warm", "Cold"]),
             price * random.choice([0.9, 1, 1.1]), prop, "Demo lead.", owner, manager, created))
        lead_ids.append((cur.lastrowid, owner, prop, price))

    # Follow-ups: overdue, today and future
    for lid, owner, prop, price in lead_ids[:30]:
        due = now + timedelta(hours=random.randint(-72, 96))
        done = due < now - timedelta(hours=24) and random.random() < .5
        cur.execute("INSERT INTO sales_followups (lead_id, due_at, type, notes, status, completed_at, assigned_to, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    (lid, due, random.choice(["Call", "WhatsApp", "Email", "Meeting"]), "Share price details and next steps.",
                     "Done" if done else "Pending", due if done else None, owner, manager))

    # Site visits
    for lid, owner, prop, price in lead_ids[:16]:
        when = now + timedelta(days=random.randint(-20, 10), hours=random.randint(-3, 5))
        status = random.choice(["Completed", "Completed", "Cancelled", "No Show"]) if when < now else "Scheduled"
        cur.execute("INSERT INTO sales_site_visits (lead_id, property_title, visit_at, status, feedback, assigned_to, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (lid, prop, when, status, "Liked the layout." if status == "Completed" else None, owner, manager))

    # Quotations
    quote_ids = {}
    for n, (lid, owner, prop, price) in enumerate(lead_ids[:12]):
        disc = price * random.choice([0, 0.02, 0.03])
        total = round((price - disc) * 1.05, 2)
        cur.execute("""INSERT INTO sales_quotations (lead_id, property_title, base_price, discount, gst_percent, total_amount,
                       valid_until, status, notes, assigned_to, created_by) VALUES (%s,%s,%s,%s,5,%s,%s,%s,%s,%s,%s)""",
                    (lid, prop, price, disc, total, (now + timedelta(days=15)).date(),
                     random.choice(["Draft", "Sent", "Sent", "Accepted", "Rejected"]), "Demo quotation.", owner, manager))
        qid = cur.lastrowid
        cur.execute("UPDATE sales_quotations SET quote_no = %s WHERE id = %s", (f"QT-{qid:04d}", qid))
        quote_ids[lid] = qid

    # Bookings (approved ones mark the lead as Won)
    for n, (lid, owner, prop, price) in enumerate(lead_ids[:7]):
        status = ["Approved", "Approved", "Approved", "Pending", "Pending", "Rejected", "Approved"][n]
        created = now - timedelta(days=random.randint(1, 120))
        cur.execute("""INSERT INTO sales_bookings (lead_id, quotation_id, property_title, unit_no, booking_amount, payment_mode,
                       status, remarks, assigned_to, created_by, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (lid, quote_ids.get(lid), prop, f"A-{300 + n}", round(price * 0.1, 2),
                     random.choice(["Bank Transfer", "Cheque", "UPI"]), status, "Demo booking.", owner, manager, created))
        bid = cur.lastrowid
        cur.execute("UPDATE sales_bookings SET booking_no = %s WHERE id = %s", (f"BK-{bid:04d}", bid))
        if status == "Approved":
            cur.execute("UPDATE sales_leads SET status = 'Won' WHERE id = %s", (lid,))

    # Enquiries (a few unassigned, for the manager to assign)
    for i, name in enumerate(NAMES[:10]):
        prop, _ = random.choice(PROPS)
        cur.execute("""INSERT INTO sales_enquiries (customer_name, email, phone, property_interest, message, source, status, assigned_to, created_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (name + " (enquiry)", f"enq{i}@example.com", f"+91800000{i + 1:04d}", prop,
                     "Please share brochure and site visit timings.", random.choice(SOURCES), random.choice(["New", "New", "In Progress"]),
                     None if i % 3 == 0 else agents[i % 2], manager))
print("Demo data loaded. Log in with manager@dreamhomes.test / agent1@dreamhomes.test, password Sales@123")
