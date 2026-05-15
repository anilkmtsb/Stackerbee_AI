import frappe
import json
import os
import sqlglot
from sqlglot import exp, optimizer

def get_meta_path():
    return os.path.join(frappe.get_app_path("bee_ai"), "metafiles", "meta.json")

def validate_sql_schema(sql):
    try:
        if not sql:
            return {"ok": False, "error": "Empty SQL query received."}

        if not os.path.exists(get_meta_path()):
            return {"ok": False, "error": "Schema file missing. Please run sync first."}
            
        with open(get_meta_path(), 'r') as f:
            mapping = json.load(f)

        # 1. Parse the SQL query
        try:
            ast = sqlglot.parse_one(sql, read="mysql")
        except Exception as parse_err:
            return {"ok": False, "error": f"SQL Syntax Error: {str(parse_err)}"}

        # 2. SECURITY CHECK: Only allow SELECT queries
        if not isinstance(ast, exp.Select):
            return {"ok": False, "error": "Security Alert: Only SELECT queries are allowed."}

        # 3. TABLE VALIDATION
        tables_in_query = []
        for table in ast.find_all(exp.Table):
            raw_name = table.name

            formatted_name = raw_name if raw_name.startswith("tab") else f"tab{raw_name}"
            
            if formatted_name not in mapping:

                if not frappe.db.exists("DocType", raw_name.replace("tab", "").strip()):
                    return {"ok": False, "error": f"Table '{raw_name}' does not exist in the system."}
            
            tables_in_query.append(formatted_name)

        # 4. COLUMN & ALIAS VALIDATION 
        aliases = [a.alias for a in ast.find_all(exp.Alias)]
        
        # Standard Frappe fields that exist in almost all tables
        standard_fields = [
            "name", "owner", "creation", "modified", "modified_by", 
            "docstatus", "idx", "parent", "parentfield", "parenttype"
        ]

        for column in ast.find_all(exp.Column):
            col_name = column.name
            if col_name == "*": continue 
            
            if col_name in aliases:
                continue 

            found = False
            for tbl in tables_in_query:

                # Check in meta.json fields
                if tbl in mapping and col_name in mapping[tbl].get("fields", []):
                    found = True
                    break

                # Check in standard fields
                if col_name.lower() in standard_fields:
                    found = True
                    break
                
                # If the AI used a field that was not present in meta.json (due to token-saving optimization), 
                # then we will verify it directly from MariaDB.
                
                if frappe.db.has_column(tbl.replace("tab", ""), col_name):
                    found = True
                    break
            
            if not found:
                return {"ok": False, "error": f"Column '{col_name}' not found in the selected tables."}

        try:
            optimized_sql = ast.sql(dialect="mysql", pretty=True)
            return {"ok": True, "sql": optimized_sql}
        except:
            return {"ok": True, "sql": sql}

    except Exception as e:
        return {"ok": False, "error": f"Schema Validation Exception: {str(e)}"}