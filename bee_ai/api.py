# """
# bee AI Backend API (v2.1 - OPTIMIZED)
# ======================================

# IMPROVEMENTS:
#   ✅ Smart filter extraction from questions
#   ✅ Multi-value filtering (AND/OR logic)
#   ✅ Automatic grouping and summarization
#   ✅ Currency formatting (₹)
#   ✅ Reusable filter functions

# API Methods:
#   - bee_get_context(question) → Returns ERP data context WITH FILTERING
#   - bee_get_ai_settings() → Returns API key from settings
#   - save_reaction(msg_id, reaction) → Save thumbs up/down
#   - clear_conversation(session_id) → Clear all messages in session
#   - delete_conversation(session_id) → Delete entire session
#   - call_ai_model(...) → Call OpenRouter API from backend

# Doctypes Used:
#   - Bee Chat Session (conversation container)
#   - Bee Chat Message (individual messages)
#   - Bee AI Settings (single doc for API keys)

# This mirrors the Flutter app implementation.
# """

# import frappe
# import json
# import datetime
# import requests


# # ─────────────────────────────────────────────────────────────────────────────
# # NEW: Smart Filter Extraction & Filtering Functions
# # ─────────────────────────────────────────────────────────────────────────────

# def _extract_filter_keywords(question):
#     """
#     Extract specific filter values from the question intelligently.
    
#     Examples:
#       "Retail Customer Group data" → {"customer_group": ["retail"]}
#       "Show me Distributor and Franchise customers" → {"customer_group": ["distributor", "franchise"]}
    
#     Returns:
#         dict: Filters to apply {field: value_or_list}
#     """
#     q = question.lower()
#     filters = {}
    
#     # ── Customer Group Filters ─────────────────────────────
#     customer_groups = ["retail", "distributor", "franchise", "commercial", "non profit", "individual"]
#     mentioned_groups = [g for g in customer_groups if g in q]
#     if mentioned_groups:
#         filters["customer_group"] = mentioned_groups
    
#     # ── Department Filters ─────────────────────────────────
#     departments = ["sales", "hr", "operations", "finance", "it", "marketing", "support", "admin"]
#     mentioned_depts = [d for d in departments if d in q]
#     if mentioned_depts:
#         filters["department"] = mentioned_depts
    
#     # ── Status Filters ────────────────────────────────────
#     status_keywords = {
#         "active": "Active",
#         "inactive": "Inactive",
#         "pending": "Pending",
#         "submitted": "Submitted",
#         "draft": "Draft",
#         "cancelled": "Cancelled",
#         "completed": "Completed",
#         "unpaid": "Unpaid",
#         "paid": "Paid",
#         "overdue": "Overdue",
#         "open": "Open",
#         "closed": "Closed",
#     }
#     for keyword, status_value in status_keywords.items():
#         if keyword in q:
#             filters["status"] = status_value
#             break
    
#     # ── Territory Filters ─────────────────────────────────
#     territories = ["india", "delhi", "mumbai", "bangalore", "hyderabad", "pune", "gurgaon", 
#                    "north", "south", "east", "west", "tamil nadu", "maharashtra", "uttar pradesh"]
#     mentioned_territories = [t for t in territories if t in q]
#     if mentioned_territories:
#         filters["territory"] = mentioned_territories
    
#     # ── Payment Status Filters ────────────────────────────
#     if any(word in q for word in ["unpaid", "outstanding", "due", "pending payment"]):
#         filters["payment_status"] = "Unpaid"
#     if any(word in q for word in ["paid", "completed payment"]):
#         filters["payment_status"] = "Paid"
    
#     return filters


# def _filter_results(data_list, filters, key_field="name"):
#     """
#     Generic filter function for lists of dictionaries.
#     Handles single values and lists in filter specs.
    
#     Args:
#         data_list: List of dicts to filter
#         filters: Dict of {field: value_or_list}
#         key_field: Field name to use as key
    
#     Returns:
#         Filtered list of dicts
#     """
#     if not filters:
#         return data_list
    
#     filtered = data_list
#     for filter_key, filter_value in filters.items():
#         if isinstance(filter_value, list):
#             # Multi-value filter (OR logic) — include if field matches ANY value
#             filtered = [
#                 item for item in filtered
#                 if str(item.get(filter_key, "")).lower() in [str(v).lower() for v in filter_value]
#             ]
#         else:
#             # Single value filter
#             filtered = [
#                 item for item in filtered
#                 if str(item.get(filter_key, "")).lower() == str(filter_value).lower()
#             ]
    
#     return filtered


# def _group_by_field(data_list, group_field):
#     """
#     Group list of dicts by a field.
    
#     Returns:
#         dict: {group_value: [items]}
#     """
#     grouped = {}
#     for item in data_list:
#         key = item.get(group_field) or "None"
#         if key not in grouped:
#             grouped[key] = []
#         grouped[key].append(item)
#     return grouped


# def _check_payment_status(item):
#     """Helper: Check if item is paid or unpaid based on outstanding_amount."""
#     outstanding = item.get("outstanding_amount") or 0
#     return "Paid" if outstanding == 0 else "Unpaid"


# # ─────────────────────────────────────────────────────────────────────────────
# # Main API: Fetch ERP context with SMART FILTERING
# # ─────────────────────────────────────────────────────────────────────────────

# @frappe.whitelist()
# def bee_get_context(question):
#     """
#     Fetches relevant ERP data based on user's question.
#     NOW WITH SMART FILTERING! 🚀
    
#     Examples:
#       "Retail Customer Group data" → Only Retail customers
#       "Active employees in Sales" → Only Active, in Sales dept
#       "Unpaid invoices" → Only unpaid invoices
#       "Distributor and Franchise customers" → Both groups
    
#     Returns:
#         String: Formatted ERP context
#     """
#     if not question or not question.strip():
#         return "No question provided."
#     return _build_context(question.strip())


# @frappe.whitelist()
# def bee_get_ai_settings():
#     """Returns AI settings (API key) for the widget."""
#     return {
#         "chatbot_api_key": _get_api_key()
#     }


# # ─────────────────────────────────────────────────────────────────────────────
# # Context builder: intelligently fetch ERP data based on question
# # ─────────────────────────────────────────────────────────────────────────────

# def _build_context(question):
#     """
#     Analyzes question, extracts filters, and fetches relevant ERP data.
#     """
#     q = question.lower()
#     context_parts = []
    
#     # Extract filter keywords from question
#     filters = _extract_filter_keywords(question)
    
#     try:
#         # ── Loans & LOS (NBFC) ────────────────────────────────────────────
#         if any(w in q for w in ["loan", "emi", "repayment", "los", "disbursement", "interest"]):
#             loans = frappe.db.get_list(
#                 "Loan",
#                 fields=["name", "applicant_name", "loan_amount", "total_repayment_amount", 
#                         "total_amount_paid", "status", "product_category", "monthly_repayment_amount"],
#                 order_by="modified desc",
#                 limit=15,
#             )
            
#             # Apply status filter if present
#             if "status" in filters:
#                 loans = _filter_results(loans, {"status": filters["status"]})
            
#             lines = [f"LOANS (LOS) — Total: {len(loans)}"]
#             for l in loans:
#                 lines.append(
#                     f"  - {l['name']} | Applicant: {l.get('applicant_name','')} | "
#                     f"Amount: ₹{l.get('loan_amount',0)} | Paid: ₹{l.get('total_amount_paid',0)} | "
#                     f"Status: {l.get('status','')} | EMI: ₹{l.get('monthly_repayment_amount',0)}"
#                 )
            
#             # Recent disbursements
#             try:
#                 disbursements = frappe.db.get_list(
#                     "Loan Disbursement", 
#                     fields=["name", "loan", "disbursement_date", "disbursed_amount"],
#                     order_by="disbursement_date desc", limit=10
#                 )
#                 if disbursements:
#                     lines.append("\n  RECENT DISBURSEMENTS:")
#                     for d in disbursements:
#                         lines.append(f"    - {d['name']} | Loan: {d['loan']} | Amt: ₹{d['disbursed_amount']} | Date: {d['disbursement_date']}")
#             except Exception: 
#                 pass
            
#             # Recent repayments
#             try:
#                 repayments = frappe.db.get_list(
#                     "Loan Repayment",
#                     fields=["name", "loan", "posting_date", "amount_paid"],
#                     order_by="posting_date desc", limit=10
#                 )
#                 if repayments:
#                     lines.append("\n  RECENT REPAYMENTS:")
#                     for r in repayments:
#                         lines.append(f"    - {r['name']} | Loan: {r['loan']} | Amt: ₹{r['amount_paid']} | Date: {r['posting_date']}")
#             except Exception: 
#                 pass

#             context_parts.append("\n".join(lines))

#         # ── Sales Invoices (WITH FILTERING) ───────────────────────────────
#         if any(w in q for w in ["sales invoice","invoice", "bill", "unpaid", "outstanding", "overdue", "receivable", "sales", "revenue"]):
#             invoices = frappe.db.get_list(
#                 "Sales Invoice",
#                fields=["name", "customer", "grand_total", "outstanding_amount",
#                         "due_date", "status", "posting_date","unpaid invoice","pending payment","dues"],
#                 order_by="posting_date desc",
#                 limit=250,  # Fetch more, then filter
#             )
            
#             # Apply payment status filter
#             if "payment_status" in filters:
#                 if filters["payment_status"] == "Unpaid":
#                     invoices = [i for i in invoices if (i.get("outstanding_amount") or 0) > 0]
#                 elif filters["payment_status"] == "Paid":
#                     invoices = [i for i in invoices if (i.get("outstanding_amount") or 0) == 0]
            
#             # Apply status filter
#             if "status" in filters:
#                 invoices = _filter_results(invoices, {"status": filters["status"]})
            
#             total_count = len(invoices)
#             unpaid = [i for i in invoices if (i.get("outstanding_amount") or 0) > 0]
#             paid = [i for i in invoices if (i.get("outstanding_amount") or 0) == 0]

#             lines = [f"SALES INVOICES — Total fetched: {total_count}"]
#             lines.append(f"  Paid: {len(paid)}, Unpaid/Outstanding: {len(unpaid)}")
#             lines.append("")
#             lines.append("  List:")
#             for inv in invoices[:300]:
#                 status = inv.get("status", "")
#                 amt = inv.get("grand_total", 0)
#                 out = inv.get("outstanding_amount", 0)
#                 lines.append(
#                     f"  - {inv['name']} | Customer: {inv.get('customer','')} | "
#                     f"Total: ₹{amt} | Outstanding: ₹{out} | Status: {status} | "
#                     f"Due: {inv.get('due_date','')}"
#                     f" "
#                 )
#             context_parts.append("\n".join(lines))

#         # ── Purchase Invoices (WITH FILTERING) ────────────────────────────
#         if any(w in q for w in ["purchase", "vendor", "supplier", "buy", "procurement", "payable"]):
#             purchases = frappe.db.get_list(
#                 "Purchase Invoice",
#                 filters={"docstatus": 1},
#                 fields=["name", "supplier", "grand_total", "outstanding_amount",
#                         "due_date", "status"],
#                 order_by="posting_date desc",
#                 limit=150,
#             )
            
#             # Apply payment status filter
#             if "payment_status" in filters:
#                 if filters["payment_status"] == "Unpaid":
#                     purchases = [p for p in purchases if (p.get("outstanding_amount") or 0) > 0]
#                 elif filters["payment_status"] == "Paid":
#                     purchases = [p for p in purchases if (p.get("outstanding_amount") or 0) == 0]
            
#             if "status" in filters:
#                 purchases = _filter_results(purchases, {"status": filters["status"]})
            
#             lines = [f"PURCHASE INVOICES — Total fetched: {len(purchases)}"]
#             for p in purchases[:20]:
#                 lines.append(
#                     f"  - {p['name']} | Supplier: {p.get('supplier','')} | "
#                     f"Total: ₹{p.get('grand_total',0)} | Outstanding: ₹{p.get('outstanding_amount',0)} | "
#                     f"Status: {p.get('status','')}"
#                 )
#             context_parts.append("\n".join(lines))

#         # ── INVOICE ITEMS (Specific Detail) ──────────────────────────
#         import re
#         invoice_id = re.search(r'(SINV-[0-9]{2}-[0-9]+|PINV-[0-9]{2}-[0-9]+)', q.upper())
#         if invoice_id:
#             inv_name = invoice_id.group(1)
#             is_sales = inv_name.startswith("SINV")
#             doctype = "Sales Invoice Item" if is_sales else "Purchase Invoice Item"
            
#             items = frappe.db.get_list(
#                 doctype,
#                 filters={"parent": inv_name},
#                 fields=["item_code", "item_name", "qty", "rate", "amount"]
#             )
#             if items:
#                 lines = [f"ITEMS FOR {'SALES' if is_sales else 'PURCHASE'} INVOICE {inv_name}:"]
#                 for itm in items:
#                     lines.append(
#                         f"  - Code: {itm['item_code']} | Name: {itm['item_name']} | "
#                         f"Qty: {itm['qty']} | Rate: ₹{itm['rate']} | Total: ₹{itm['amount']}"
#                     )
#                 context_parts.append("\n".join(lines))

#         # ── CUSTOMERS (WITH ADVANCED FILTERING) ────────────────────────────
#         if any(w in q for w in ["customer", "client", "buyer", "top customer", "clients", "customer group"]):
#             customers = frappe.db.get_list(
#                 "Customer",
#                 fields=["name", "customer_name", "customer_group", "territory"],
#                 limit=200,  # Fetch more to filter
#             )
            
#             # Apply customer group filter
#             if "customer_group" in filters:
#                 customers = _filter_results(customers, {"customer_group": filters["customer_group"]})
            
#             # Apply territory filter
#             if "territory" in filters:
#                 customers = _filter_results(customers, {"territory": filters["territory"]})
            
#             # Group by customer_group for summary
#             grouped = _group_by_field(customers, "customer_group")
            
#             lines = [f"CUSTOMERS — Total: {len(customers)}"]
            
#             # Show group summary
#             if grouped:
#                 lines.append("  By Group:")
#                 for group, items in sorted(grouped.items()):
#                     lines.append(f"    {group}: {len(items)}")
            
#             lines.append("")
#             lines.append("  List:")
#             for c in customers[:40]:  # Show up to 40
#                 lines.append(
#                     f"  - {c.get('customer_name', c['name'])} | "
#                     f"Group: {c.get('customer_group','')} | Territory: {c.get('territory','')}"
#                 )
            
#             if len(customers) > 40:
#                 lines.append(f"  ... and {len(customers) - 40} more")
            
#             context_parts.append("\n".join(lines))

#         # ── Sales Orders (WITH FILTERING) ─────────────────────────────────
#         if any(w in q for w in ["order", "sales order", "so", "pending order"]):
#             orders = frappe.db.get_list(
#                 "Sales Order",
#                 fields=["name", "customer", "grand_total", "status", "delivery_date"],
#                 order_by="transaction_date desc",
#                 limit=30,
#             )
            
#             if "status" in filters:
#                 orders = _filter_results(orders, {"status": filters["status"]})
            
#             lines = [f"SALES ORDERS — Total fetched: {len(orders)}"]
#             by_status = {}
#             for o in orders:
#                 s = o.get("status", "Other")
#                 by_status.setdefault(s, 0)
#                 by_status[s] += 1
#                 lines.append(
#                     f"  - {o['name']} | Customer: {o.get('customer','')} | "
#                     f"Total: ₹{o.get('grand_total',0)} | Status: {s} | Delivery: {o.get('delivery_date','')}"
#                 )
#             lines.insert(1, "  Status breakdown: " + ", ".join(f"{k}:{v}" for k, v in by_status.items()))
#             context_parts.append("\n".join(lines))

#          # ── Sales Orders (WITH FILTERING) ─────────────────────────────────
#         if any(w in q for w in ["bom", "bill of materials", "recipe","raw material", "material requirement", "material shortage"]):
#             boms = frappe.db.get_list(
#                 "BOM",
#                 fields=["name", "items", "item","item_code", "quantity", "is_active","raw_materail_cost","total_cost"],
#                 order_by="transaction_date desc",
#                 limit=30,
#             )
            
#             if "status" in filters:
#                 orders = _filter_results(boms, {"status": filters["status"]})
            
#             lines = [f"BOM — Total fetched: {len(orders)}"]
#             by_status = {}
#             for o in boms:
#                 s = o.get("status", "Other")
#                 by_status.setdefault(s, 0)
#                 by_status[s] += 1
#                 lines.append(
#                     f"  - {o['name']} | item: {o.get('bom','')} | "
#                     f"Total: ₹{o.get('total_cost',0)} | Status: {s} | Raw Material Cost: {o.get('raw_material_cost',0)}"
#                 )
#             lines.insert(1, "  Status breakdown: " + ", ".join(f"{k}:{v}" for k, v in by_status.items()))
#             context_parts.append("\n".join(lines))

#         # ── EMPLOYEES (WITH DEPARTMENT FILTERING) ──────────────────────────
#         if any(w in q for w in ["employee", "staff", "hr", "worker", "department", "count", "total"]):
#             employees = frappe.db.get_list(
#                 "Employee",
#                 fields=["name", "employee_name", "department", "designation", "status"],
#                 filters={"status": "Active"},
#                 limit=150,
#             )
            
#             # Apply department filter
#             if "department" in filters:
#                 employees = _filter_results(employees, {"department": filters["department"]})
            
#             total = len(employees)
#             dept_counts = {}
#             for e in employees:
#                 dept = e.get("department") or "Unassigned"
#                 dept_counts[dept] = dept_counts.get(dept, 0) + 1

#             lines = [f"EMPLOYEES — Total Active: {total}"]
#             lines.append("  By Department: " + ", ".join(f"{d}: {c}" for d, c in sorted(dept_counts.items())))
#             lines.append("")
#             lines.append("  Employee List:")
#             for e in employees[:30]:
#                 lines.append(
#                     f"  - {e.get('employee_name','?')} ({e['name']}) | "
#                     f"Dept: {e.get('department','')} | Role: {e.get('designation','')}"
#                 )
            
#             if len(employees) > 30:
#                 lines.append(f"  ... and {len(employees) - 30} more")
            
#             context_parts.append("\n".join(lines))

#         # ── Tasks & Projects ──────────────────────────────────────────────
#         if any(w in q for w in ["task", "project", "milestone", "pending"]):
#             tasks = frappe.db.get_list(
#                 "Task",
#                 fields=["name", "subject", "status", "project", "exp_end_date", "priority"],
#                 filters={"status": ["!=", "Completed"]},
#                 order_by="priority desc, exp_end_date asc",
#                 limit=20,
#             )
#             projects = frappe.db.get_list(
#                 "Project",
#                 fields=["name", "project_name", "status", "percent_complete"],
#                 limit=10,
#             )
            
#             lines = [f"PROJECTS & TASKS:"]
#             if projects:
#                 lines.append("  Projects:")
#                 for p in projects:
#                     lines.append(f"    - {p['project_name']} | Status: {p['status']} | Progress: {p.get('percent_complete', 0)}%")
            
#             lines.append(f"  Pending Tasks (Top {len(tasks)}):")
#             for t in tasks:
#                 lines.append(f"    - {t['subject']} ({t['name']}) | Status: {t['status']} | Priority: {t['priority']} | Due: {t.get('exp_end_date','')}")
#             context_parts.append("\n".join(lines))

#         # ── Leads & Quotations ────────────────────────────────────────────
#         if any(w in q for w in ["lead", "quotation", "quote", "enquiry", "deal"]):
#             leads = frappe.db.get_list(
#                 "Lead",
#                 fields=["name", "lead_name", "status", "source"],
#                 filters={"status": ["not in", ["Converted", "Lost"]]},
#                 limit=15,
#             )
#             quotes = frappe.db.get_list(
#                 "Quotation",
#                 fields=["name", "customer_name", "grand_total", "status", "valid_till"],
#                 order_by="modified desc",
#                 limit=15,
#             )
            
#             lines = ["SALES PIPELINE (Leads & Quotes):"]
#             lines.append(f"  Active Leads: {len(leads)}")
#             for l in leads:
#                 lines.append(f"    - {l['lead_name']} | Status: {l['status']}")
            
#             lines.append(f"  Recent Quotations: {len(quotes)}")
#             for qut in quotes:
#                 lines.append(f"    - {qut['name']} for {qut.get('customer_name','')} | Total: ₹{qut['grand_total']} | Status: {qut['status']}")
#             context_parts.append("\n".join(lines))

#         # ── Attendance & Leaves ───────────────────────────────────────────
#         if any(w in q for w in ["attendance", "present", "absent", "leave"]):
#             today = str(datetime.date.today())
#             attendance = frappe.db.get_list(
#                 "Attendance",
#                 fields=["employee", "employee_name", "status"],
#                 filters={"attendance_date": today},
#                 limit=50,
#             )
#             leaves = frappe.db.get_list(
#                 "Leave Application",
#                 fields=["employee", "employee_name", "leave_type", "total_leave_days"],
#                 filters={"docstatus": 1, "from_date": ["<=", today], "to_date": [">=", today]},
#                 limit=20,
#             )
            
#             lines = [f"HR STATUS FOR TODAY ({today}):"]
#             lines.append(f"  Attendance marked: {len(attendance)}")
#             present = len([a for a in attendance if a['status'] == 'Present'])
#             absent = len([a for a in attendance if a['status'] == 'Absent'])
#             lines.append(f"    Present: {present}, Absent: {absent}")
            
#             lines.append(f"  Employees on Leave: {len(leaves)}")
#             for lv in leaves:
#                 lines.append(f"    - {lv['employee_name']} | Type: {lv['leave_type']} ({lv['total_leave_days']} days)")
#             context_parts.append("\n".join(lines))

#         # ── Stock / Items ─────────────────────────────────────────────────
#         if any(w in q for w in ["item", "stock", "inventory", "product", "sku","stock balance","available qty","low stock"]):
#             items = frappe.db.get_list(
#                 "Item",
#                 fields=["name", "item_name", "item_group", "stock_uom","stock balance","pending payment","unpaid invoice","dues","available qty","low stock",],
#                 limit=30,
#             )
#             lines = [f"ITEMS — Total fetched: {len(items)}"]
#             for i in items:
#                 lines.append(f"  - {i.get('item_name', i['name'])} | Group: {i.get('item_group','')} | UOM: {i.get('stock_uom','')}")
#             context_parts.append("\n".join(lines))

#         # ── Delivery Notes ────────────────────────────────────────────────
#         if any(w in q for w in ["delivery", "dispatch", "shipment"]):
#             dn = frappe.db.get_list(
#                 "Delivery Note",
#                 fields=["name", "customer", "status", "grand_total"],
#                 order_by="posting_date desc",
#                 limit=15,
#             )
#             lines = ["DELIVERY & SHIPMENTS:"]
#             for d in dn:
#                 lines.append(f"  - {d['name']} | Customer: {d.get('customer','')} | Status: {d['status']}")
#             context_parts.append("\n".join(lines))


#         if "top" in q and "customer" in q:
#             data = frappe.db.sql("""
#                 SELECT 
#                     customer,
#                     SUM(
#                         CASE 
#                             WHEN is_return = 1 THEN -ABS(outstanding_amount)
#                             ELSE outstanding_amount
#                         END
#                     ) as total_sales
#                 FROM `tabSales Invoice`
#                 WHERE docstatus = 1
#                 GROUP BY customer
#                 ORDER BY total_sales DESC
#                 LIMIT 5
#             """, as_dict=True)
        
#             lines = ["TOP 5 CUSTOMERS BY SALES:"]
#             total = 0
        
#             for i, d in enumerate(data, 1):
#                 amt = round(d["total_sales"] or 0, 2)
#                 total += amt
#                 lines.append(f"{i}. {d['customer']} | ₹{amt:,}")
        
#             lines.append(f"\nTotal Sales (Top 5): ₹{total:,}")
        
#             context_parts.append("\n".join(lines))
#         # ── Fallback: General Summary ─────────────────────────────────────
#         if not context_parts:
#             lines = ["ERP SUMMARY:"]
#             for doctype in ["Customer", "Sales Invoice", "Purchase Invoice",
#                             "Sales Order", "Employee", "Item", "Project", "Task","BOM", "Lead", "Quotation"]:
#                 try:
#                     count = frappe.db.count(doctype)
#                     lines.append(f"  - {doctype}: {count} records")
#                 except Exception:
#                     lines.append(f"  - {doctype}: N/A")
#             context_parts.append("\n".join(lines))

#     except Exception as e:
#         context_parts.append(f"[Note: Could not fetch data: {str(e)}]")

#     return "\n\n".join(context_parts) if context_parts else "No relevant data found."


# # ─────────────────────────────────────────────────────────────────────────────
# # Reaction & Message Management
# # ─────────────────────────────────────────────────────────────────────────────

# @frappe.whitelist()
# def save_reaction(msg_id, reaction):
#     """Save thumbsup / thumbsdown reaction on a Bee Chat Message."""
#     try:
#         msg = frappe.get_doc("Bee Chat Message", msg_id)
#         # Verify user owns the session
#         sess = frappe.get_doc("Bee Chat Session", msg.session)
#         if sess.owner != frappe.session.user:
#             frappe.throw("Not authorized", frappe.PermissionError)
        
#         msg.user_reaction = reaction
#         msg.save(ignore_permissions=True)
#         frappe.db.commit()
#         return {"success": True}
#     except Exception as e:
#         frappe.log_error(f"Error saving reaction: {str(e)}", "bee AI")
#         return {"success": False, "error": str(e)}


# @frappe.whitelist()
# def clear_conversation(session_id):
#     """Delete all messages in a session but keep the session."""
#     try:
#         sess = frappe.get_doc("Bee Chat Session", session_id)
#         if sess.owner != frappe.session.user:
#             frappe.throw("Not authorized", frappe.PermissionError)
        
#         frappe.db.delete("Bee Chat Message", {"session": session_id})
#         frappe.db.commit()
#         return {"success": True}
#     except Exception as e:
#         frappe.log_error(f"Error clearing conversation: {str(e)}", "bee AI")
#         return {"success": False, "error": str(e)}


# @frappe.whitelist()
# def delete_conversation(session_id):
#     """Delete entire session and all messages."""
#     try:
#         sess = frappe.get_doc("Bee Chat Session", session_id)
#         if sess.owner != frappe.session.user:
#             frappe.throw("Not authorized", frappe.PermissionError)
        
#         frappe.db.delete("Bee Chat Message", {"session": session_id})
#         frappe.delete_doc("Bee Chat Session", session_id, ignore_permissions=True)
#         frappe.db.commit()
#         return {"success": True}
#     except Exception as e:
#         frappe.log_error(f"Error deleting conversation: {str(e)}", "bee AI")
#         return {"success": False, "error": str(e)}


# # ─────────────────────────────────────────────────────────────────────────────
# # Helper: Get API Key
# # ─────────────────────────────────────────────────────────────────────────────

# def _get_ai_settings():
#     """Retrieves AI configuration from Bee AI Settings."""
#     try:
#         doc = frappe.get_single("Bee AI Settings")
#         return {
#             "api_key": doc.chatbot_api_key,
#             "model": doc.chatbot_model,
#             "endpoint": doc.chatbot_endpoint or "https://openrouter.ai/api/v1/chat/completions"
#         }
#     except Exception:
#         return None


# # ─────────────────────────────────────────────────────────────────────────────
# # AI Response Generator (Backend - No CORS Issues)
# # ─────────────────────────────────────────────────────────────────────────────

# @frappe.whitelist()
# def call_ai_model(user_message, system_prompt, chat_history=None):
#     """
#     Calls OpenRouter API from backend (avoids CORS issues).
    
#     Args:
#         user_message: The user's question
#         system_prompt: System prompt with ERP context
#         chat_history: Previous messages (JSON string or list)
    
#     Returns:
#         dict with 'success', 'message', or 'error'
#     """
#     try:
#         settings = _get_ai_settings()
#         if not settings or not settings.get("api_key"):
#             return {
#                 "success": False,
#                 "error": "🔑 Please configure Bee AI Settings (API Key, Model, Endpoint)"
#             }
        
#         api_key = settings["api_key"]
#         model = settings["model"]
#         endpoint = settings["endpoint"]

#         # Parse chat history if it's a string
#         if isinstance(chat_history, str):
#             try:
#                 chat_history = json.loads(chat_history)
#             except:
#                 chat_history = []
        
#         if chat_history is None:
#             chat_history = []
        
#         # Build messages array
#         messages = [
#             {"role": "system", "content": system_prompt},
#             *chat_history,
#             {"role": "user", "content": user_message}
#         ]
        
#         # Call the configured AI model
#         try:
#             response = requests.post(
#                 endpoint,
#                 headers={
#                     "Authorization": f"Bearer {api_key}",
#                     "Content-Type": "application/json",
#                     "HTTP-Referer": frappe.request.host_url,
#                     "X-Title": "bee AI - ERPNext Assistant",
#                 },
#                 json={
#                     "model": model,
#                     "messages": messages,
#                     "temperature": 0.2,
#                     "max_tokens": 1024,
#                 },
#                 timeout=30
#             )
            
#             if response.status_code == 200:
#                 data = response.json()
#                 if data.get("choices") and data["choices"][0].get("message"):
#                     ai_response = data["choices"][0]["message"]["content"]
#                     frappe.logger().info(f"bee AI: {model} responded successfully")
#                     return {
#                         "success": True,
#                         "message": ai_response
#                     }
#                 else:
#                     return {"success": False, "error": "AI response format error"}
#             else:
#                 error_msg = f"AI Error ({response.status_code}): {response.text[:200]}"
#                 frappe.logger().warning(f"bee AI: {error_msg}")
#                 return {"success": False, "error": error_msg}

#         except requests.Timeout:
#             return {"success": False, "error": "⏳ AI request timed out. Please try again."}
#         except Exception as e:
#             return {"success": False, "error": f"❌ AI Request failed: {str(e)}"}
            
#     except Exception as e:
#         frappe.logger().error(f"bee AI: call_ai_model error: {str(e)}")
#         return {
#             "success": False,
#             "error": f"❌ Error: {str(e)}"
#         }

import frappe
import json
import os
import requests
import re
from frappe.utils import cint
from bee_ai.schema_utils import validate_sql_schema, clean_sql


# ─────────────────────────────────────────────────────────────────────────────
# 1. AI CALL HELPER (OpenRouter Standard)
# ─────────────────────────────────────────────────────────────────────────────

@frappe.whitelist()
def call_ai(prompt, is_json=False):

    settings = frappe.get_single("Bee AI Settings")

    api_key = settings.chatbot_api_key.strip()

    model = (
        settings.chatbot_model.strip()
        or "openai/gpt-4o-mini"
    )

    # Dynamic endpoint from Desk settings
    url = (
        settings.chatbot_endpoint
        or "https://openrouter.ai/api/v1/chat/completions"
    ).strip()

    max_tokens = cint(settings.max_tokens or 1000)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost",
        "X-Title": "Bee AI Assistant"
    }

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.1,
        "max_tokens": max_tokens
    }

    try:

        res = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60
        )

    except Exception as e:

        msg = f"Connection failed: {str(e)}"
        frappe.log_error(msg, "Bee AI API")
        raise Exception(msg)

    if res.status_code != 200:

        short_error = f"AI API Error {res.status_code}"

        try:

            err_json = res.json()

            main_msg = (
                err_json.get("error", {})
                .get("message", "")
            )

            if "Prompt tokens limit exceeded" in main_msg:

                match = re.search(
                    r'(\d+)\s*>\s*(\d+)',
                    main_msg
                )

                if match:

                    used = match.group(1)
                    limit = match.group(2)

                    main_msg = (
                        f"Prompt too large ({used}/{limit} tokens). "
                        f"Reduce schema or upgrade OpenRouter plan."
                    )

            short_error = f"{short_error}: {main_msg}"

        except Exception:

            short_error = (
                f"{short_error}: {res.text[:120]}"
            )

        frappe.log_error(
            message=short_error[:1000],
            title="Bee AI API Error"
        )

        raise Exception(short_error[:300])

    data = res.json()

    if 'choices' not in data:

        msg = f"Invalid AI response (no 'choices'): {str(data)[:500]}"
        frappe.log_error(msg, "Bee AI API")
        raise Exception(msg)

    text = data['choices'][0]['message']['content']

    if is_json:

        match = re.search(
            r'(\{.*\}|\[.*\])',
            text,
            re.DOTALL
        )

        return match.group(0) if match else text

    return text


# ─────────────────────────────────────────────────────────────────────────────
# 2. TRULY DYNAMIC SYNC LOGIC (Meta & Master Data)
# ─────────────────────────────────────────────────────────────────────────────

# @frappe.whitelist()
# def sync_everything():
#     base_path = frappe.get_app_path("bee_ai")
#     path_meta = os.path.join(base_path, "metafiles", "meta.json")
#     path_master = os.path.join(base_path, "metafiles", "master_data.json")
#     os.makedirs(os.path.dirname(path_meta), exist_ok=True)

#     # We are now also allowing istable: 1 (Child Tables).
#     all_dt = frappe.get_all("DocType", filters={"issingle": 0, "module": ["not in", ["Core", "Custom"]]}, pluck="name")

#     meta_map = {}
#     master_data = {}

#     for dt in all_dt:
#         try:
#             m = frappe.get_meta(dt)
#             t_field = m.title_field or "name"
            
#             # Metadata Mapping
#             meta_map[f"tab{dt}"] = {
#                 "is_submittable": m.is_submittable,
#                 "is_child_table": m.istable,
#                 "title_field": m.title_field or "name",
#                 "default_date_field": m.get("search_fields") or "posting_date", # Date field
#                 "fields": [f.fieldname for f in m.fields if f.fieldtype in ["Currency", "Int", "Link", "Date", "Float", "Select", "Data"]]
#             }

#             if not m.is_submittable and not m.istable:
#                 records = frappe.get_all(dt, pluck=t_field, limit=100)
#                 if records: master_data[dt] = records
#         except: continue
    
#     with open(path_meta, 'w') as f: json.dump(meta_map, f, indent=2)
#     with open(path_master, 'w') as f: json.dump(master_data, f, indent=2)

@frappe.whitelist()
def sync_everything():
    base_path = frappe.get_app_path("bee_ai")
    path_meta = os.path.join(base_path, "metafiles", "meta.json")
    path_master = os.path.join(base_path, "metafiles", "master_data.json")
    os.makedirs(os.path.dirname(path_meta), exist_ok=True)

    meta_map = {}
    master_data = {}

    # We are ignoring Core and Custom modules to save tokens.
    all_dt = frappe.get_all("DocType", filters={"issingle": 0, "module": ["not in", ["Core", "Custom"]]}, pluck="name")

    for dt in all_dt:
        try:
            m = frappe.get_meta(dt)
            t_name = f"tab{dt}"
            
            # Only those fields that exist in the database (not virtual).
            valid_fields = [
                f.fieldname for f in m.fields 
                if not f.get("is_virtual")
                and f.fieldtype in ["Currency", "Int", "Link", "Date", "Float", "Select", "Data"]
            ]

            meta_map[t_name] = {
                "is_submittable": m.is_submittable,
                "is_child_table": m.istable,
                "title_field": m.title_field or "name",
                "fields": valid_fields
            }

            if not m.is_submittable and not m.istable:
                records = frappe.get_all(dt, pluck=(m.title_field or "name"), limit=100)
                if records: master_data[dt] = records
        # except: continue
        except Exception as e:
            frappe.log_error(
                message=frappe.get_traceback(),
                title=f"Bee AI Sync Failed - {dt}"
            )

            frappe.logger().error(
                f"Bee AI Sync Error in {dt}: {str(e)}"
            )

            continue
    
    with open(path_meta, 'w') as f: json.dump(meta_map, f, indent=2)
    with open(path_master, 'w') as f: json.dump(master_data, f, indent=2)
    return "System Optimized and Synced Successfully!"


# ─────────────────────────────────────────────────────────────────────────────
# 3. CHAT ENGINE
# ─────────────────────────────────────────────────────────────────────────────

def get_filtered_master_data(question, master_data):

    q = question.lower()

    matches = []

    for category, names in master_data.items():

        for name in names:

            if str(name).lower() in q:

                matches.append(f"{category}: {name}")

    return (
        json.dumps({"matched_entities": matches})
        if matches
        else "No specific names mentioned."
    )


@frappe.whitelist()
def bee_chat_engineer(question):
    current_user = frappe.session.user  # ID of Logged-in user (email)

    try:

        base = frappe.get_app_path("bee_ai")

        meta_path = os.path.join(
            base,
            "metafiles",
            "meta.json"
        )

        master_path = os.path.join(
            base,
            "metafiles",
            "master_data.json"
        )

        if not os.path.exists(meta_path):

            return {
                "answer": "Run Sync first!"
            }

        with open(meta_path, 'r') as f:
            full_schema = json.load(f)

        with open(master_path, 'r') as f:
            master_data = json.load(f)

        # 0. Intent Classification (DATA vs CHAT)

        intent_p = (
            f"Classify the user message as exactly one word: DATA or CHAT.\n"
            f"DATA = asking for information from an ERP database "
            f"(counts, lists, totals, reports, business records, employees, "
            f"customers, invoices, items, sales, purchases, etc.).\n"
            f"CHAT = greeting, thanks, small talk, or any non-database question.\n"
            f"Respond with ONLY the word DATA or CHAT.\n\n"
            f"Message: '{question}'"
        )

        intent = (call_ai(intent_p) or "").strip().upper()

        if "CHAT" in intent and "DATA" not in intent:

            non_erp_p = get_prompt(
                "non_erp_prompt.txt"
            ).format(question=question)

            chat_reply = call_ai(non_erp_p)

            return {
                "answer": chat_reply or "Hi! How can I help you with your ERP data?"
            }

        # =====================
        # 1. Table Selection
        # =====================

        table_p = (
            f"Return ONLY a JSON list of table names needed for: "
            f"'{question}'. Tables: {list(full_schema.keys())}"
        )

        tables_res = call_ai(
            table_p,
            is_json=True
        )

        if not tables_res:

            return {
                "answer": "AI Engine busy. Try again."
            }

        selected_tables = json.loads(tables_res)

        if not isinstance(selected_tables, list):
            selected_tables = [selected_tables]

        # ======================
        # 2. Context Building
        # ======================

        filtered_context = {
            t: full_schema[t]
            for t in selected_tables
            if t in full_schema
        }

        relevant_names = get_filtered_master_data(
            question,
            master_data
        )

        # ======================
        # 3. SQL Generation
        # ======================

        sql_p = get_prompt(
            "sql_prompt.txt"
        ).format(
            question=question,
            context=json.dumps(filtered_context),
            master_data=relevant_names,
            current_session_user=current_user
        )

        sql_raw = call_ai(
            sql_p,
            is_json=True
        )

        if not sql_raw:

            return {
                "answer": "AI could not generate query logic."
            }

        sql_json = json.loads(sql_raw)

        query = clean_sql(sql_json.get("sql"))

        # 4. Validation & Execution

        val = validate_sql_schema(query)

        if not val["ok"]:

            return {
                "answer": f"SQL Error: {val['error']}",
                "sql": query
            }
        
        # =====================
        # SECURITY LOGIC
        # =====================

        # If the user is not Administrator, we will forcefully apply an 'owner' filter to the query
        if frappe.session.user != "Administrator":
            permission_filter = f"owner = '{frappe.session.user}'"
        
            # If the query already contains a WHERE clause
            if "WHERE" in query.upper():
                query = query.replace("WHERE", f"WHERE ({permission_filter}) AND ", 1)

            else:

                # If there is no WHERE clause, insert it before ORDER BY or LIMIT
                if "ORDER BY" in query.upper():
                    query = query.replace("ORDER BY", f"WHERE {permission_filter} ORDER BY", 1)

                elif "LIMIT" in query.upper():
                    query = query.replace("LIMIT", f"WHERE {permission_filter} LIMIT")

                else:
                    # If none of them exist, append the filter at the end (before semicolon)
                    query = query.rstrip(';').strip() + f" WHERE {permission_filter};"
        

        data = frappe.db.sql(query,as_dict=True)

        # 5. Summary Generation

        sum_p = get_prompt(
            "user_friendly_prompt.txt"
        ).format(
            question=question,
            sql=query,
            data=json.dumps(
                data[:5],
                default=str
            )
        )

        final_answer = call_ai(sum_p)

        if (
            not final_answer
            or str(final_answer).lower() == "none"
        ):

            final_answer = (
                f"Found {len(data)} results. "
                f"Example: {list(data[0].values())[0]}"
                if data
                else "No data found."
            )

        return {
            "answer": final_answer,
            "data": data,
            "sql": query
        }

    except Exception as e:

        return {
            "answer": f"Backend Error: {str(e)}"
        }


def get_prompt(filename):

    path = os.path.join(
        frappe.get_app_path("bee_ai"),
        "prompts",
        filename
    )

    with open(path, 'r') as f:
        return f.read()


@frappe.whitelist()
def get_session_messages(session, limit=60):
    # Pehle check karo column exist karta hai
    has_data_col = frappe.db.has_column("Bee Chat Message", "data_json")
    
    fields = ["name", "role", "content", "creation", "user_reaction"]
    if has_data_col:
        fields.append("data_json")
    
    rows = frappe.get_all(
        "Bee Chat Message",
        filters={"session": session},
        fields=fields,
        order_by="creation asc",
        limit_page_length=int(limit),
    )
    return rows

@frappe.whitelist()
def save_chat_message(session, role, content, data_json=None):
    try:
        doc = frappe.new_doc("Bee Chat Message")
        doc.session = session
        doc.role = "user" if role == "user" else "assistant"
        doc.content = content

        if data_json:
            if isinstance(data_json, (list, dict)):
                data_json = json.dumps(data_json, default=str)
            elif isinstance(data_json, str):
                try:
                    json.loads(data_json)
                except Exception:
                    data_json = None

            if data_json and frappe.db.has_column("Bee Chat Message", "data_json"):
                doc.data_json = data_json

        doc.flags.ignore_permissions = True
        doc.insert()
        frappe.db.commit()

        return {"name": doc.name}

    except Exception as e:
        # ❌ frappe.log_error(frappe.get_traceback(), ...) — yeh khud fail hota hai
        # ✅ Simple string pass karo, truncated
        frappe.log_error(str(e)[:140], "save_chat_message Error")
        return {"error": str(e)}   # throw mat karo, return karo