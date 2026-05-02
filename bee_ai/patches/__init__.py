import frappe

def execute():
    if not frappe.db.exists("Custom Field", "User-bee_ai_theme"):
        frappe.get_doc({
            "doctype": "Custom Field",
            "dt": "User",
            "fieldname": "bee_ai_theme",
            "fieldtype": "Select",
            "label": "Bee AI Theme",
            "options": "dark\nlight"
        }).insert()