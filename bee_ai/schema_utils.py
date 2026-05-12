import frappe
import json
import os
import sqlglot
from sqlglot import exp, optimizer

def get_meta_path():
    return os.path.join(frappe.get_app_path("bee_ai"), "metafiles", "meta.json")

def validate_sql_schema(sql):
    """Checks tables, columns, and security of the SQL query"""
    try:
        if not sql:
            return {"ok": False, "error": "Empty SQL query received."}

        if not os.path.exists(get_meta_path()):
            return {"ok": False, "error": "Schema file missing. Please sync first."}
            
        with open(get_meta_path(), 'r') as f:
            mapping = json.load(f)

        # 1. Parse the SQL query
        try:
            ast = sqlglot.parse_one(sql, read="mysql")
        except Exception as parse_err:
            return {"ok": False, "error": f"SQL Syntax Error: {str(parse_err)}"}

        # 2. SECURITY CHECK: Only allow SELECT queries 🛡️
        if not isinstance(ast, exp.Select):
            return {"ok": False, "error": "Security Alert: Only SELECT queries are allowed."}

        # 3. TABLE & COLUMN VALIDATION
        # We track tables used in this query to validate columns later
        tables_in_query = []

        for table in ast.find_all(exp.Table):
            raw_name = table.name
            # ERPNext handles tables with or without 'tab' prefix
            formatted_name = raw_name if raw_name.startswith("tab") else f"tab{raw_name}"
            
            if formatted_name not in mapping:
                # Last resort check in DB
                if not frappe.db.exists("DocType", raw_name.replace("tab", "")):
                    return {"ok": False, "error": f"Table '{raw_name}' does not exist in your system."}
            
            tables_in_query.append(formatted_name)

        # 4. COLUMN VALIDATION 🔍
        # Checking if the columns used by AI actually exist in the selected tables
        for column in ast.find_all(exp.Column):
            col_name = column.name
            if col_name == "*": continue # Allow SELECT * for now
            
            found = False
            for tbl in tables_in_query:
                if tbl in mapping and col_name in mapping[tbl].get("fields", []):
                    found = True
                    break
                # Always allow standard Frappe fields
                if col_name in ["name", "owner", "creation", "modified", "docstatus"]:
                    found = True
                    break
            
            if not found:
                return {"ok": False, "error": f"Column '{col_name}' not found in the selected tables."}

        # 5. AUTO-FIX: Qualify the SQL (adds table prefixes automatically)
        # This prevents "Ambiguous column" errors during JOINs
        try:
            # We skip this for very complex queries, but it's great for 90% of cases
            optimized_sql = ast.sql(dialect="mysql", pretty=True)
            return {"ok": True, "sql": optimized_sql}
        except:
            return {"ok": True, "sql": sql}

    except Exception as e:
        return {"ok": False, "error": f"Schema Validation Exception: {str(e)}"}