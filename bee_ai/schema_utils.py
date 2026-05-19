import frappe
import json
import os
import sqlglot
from sqlglot import exp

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

        try:
            ast = sqlglot.parse_one(sql, read="mysql")
        except Exception as parse_err:
            return {"ok": False, "error": f"SQL Syntax Error: {str(parse_err)}"}

        if not isinstance(ast, exp.Select):
            return {"ok": False, "error": "Security Alert: Only SELECT queries are allowed."}

        tables_in_query = []
        for table in ast.find_all(exp.Table):
            raw_name = table.name
            formatted_name = raw_name if raw_name.startswith("tab") else f"tab{raw_name}"
            
            if formatted_name not in mapping:
                if not frappe.db.exists("DocType", raw_name.replace("tab", "").strip()):
                    return {"ok": False, "error": f"Table '{raw_name}' does not exist."}
            
            tables_in_query.append(formatted_name)

        aliases = [a.alias for a in ast.find_all(exp.Alias)]
        
        standard_fields = [
            "name", "owner", "creation", "modified", "modified_by", 
            "docstatus", "idx", "parent", "parentfield", "parenttype"
        ]

        for column in ast.find_all(exp.Column):
            col_name = column.name.lower()
            if col_name == "*" or col_name in aliases:
                continue 

            found = False
            for tbl in tables_in_query:
                # 💡 FIX: Accessing new metadata structure correctly
                if tbl in mapping:
                    # fields ab list of dicts hai: [{"fieldname": "..."}, ...]
                    table_fields = mapping[tbl].get("fields", [])
                    
                    # Case 1: Check if mapping has the fieldname
                    if any(f.get('fieldname') == col_name for f in table_fields):
                        found = True
                        break
                
                # Case 2: Standard Frappe fields
                if col_name in standard_fields:
                    found = True
                    break
                
                # Case 3: Ultimate Database Check
                if frappe.db.has_column(tbl.replace("tab", "").strip(), col_name):
                    found = True
                    break
            
            if not found:
                return {"ok": False, "error": f"Column '{col_name}' not found in {tables_in_query}"}

        return {"ok": True, "sql": sql}

    except Exception as e:
        return {"ok": False, "error": f"Schema Validation Error: {str(e)}"}