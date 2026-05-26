import frappe
import json
import os
import re
import sqlglot
from sqlglot import exp

def get_meta_path():
    return os.path.join(frappe.get_app_path("bee_ai"), "metafiles", "meta.json")

def clean_sql(sql):
    """
    Clean AI-generated SQL:
    - Remove markdown code fences (```sql ... ``` or ``` ... ```)
    - Strip leading/trailing whitespace
    - Remove trailing semicolon (frappe.db.sql does not need it)
    """
    if not sql:
        return sql
    # Remove markdown code block fences
    sql = re.sub(r"^```[a-zA-Z]*\s*", "", sql.strip())
    sql = re.sub(r"\s*```$", "", sql.strip())
    sql = sql.strip().rstrip(";").strip()
    return sql

def validate_sql_schema(sql):
    try:
        if not sql:
            return {"ok": False, "error": "Empty SQL query received."}

        # Clean AI-generated SQL before parsing
        sql = clean_sql(sql)

        if not sql:
            return {"ok": False, "error": "Empty SQL query after cleaning."}

        if not os.path.exists(get_meta_path()):
            return {"ok": False, "error": "Schema file missing. Please run sync first."}
            
        with open(get_meta_path(), 'r') as f:
            mapping = json.load(f)

        try:
            ast = sqlglot.parse_one(sql, read="mysql")
        except Exception as parse_err:
            # sqlglot ParseError.args[0] is a list of error dicts in some versions
            # Use repr only if str() gives something useless like "slice(0, 1, None)"
            err_msg = str(parse_err)
            if not err_msg or "slice(" in err_msg or err_msg.startswith("["):
                # Fallback: extract human-readable part from repr or args
                try:
                    if hasattr(parse_err, 'errors') and parse_err.errors:
                        err_msg = parse_err.errors[0].get('description', repr(parse_err))
                    else:
                        err_msg = repr(parse_err)
                except Exception:
                    err_msg = repr(parse_err)
            return {"ok": False, "error": f"SQL Syntax Error: {err_msg}"}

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
                if tbl in mapping:
                    table_data = mapping[tbl]
                    # table_data could be a dict {"fields": [...]} or directly a list
                    if isinstance(table_data, dict):
                        table_fields = table_data.get("fields", [])
                    elif isinstance(table_data, list):
                        table_fields = table_data
                    else:
                        table_fields = []

                    # Each field entry could be a dict {"fieldname": "..."} or a plain string
                    for f in table_fields:
                        if isinstance(f, dict):
                            if f.get('fieldname', '').lower() == col_name:
                                found = True
                                break
                        elif isinstance(f, str):
                            if f.lower() == col_name:
                                found = True
                                break
                    if found:
                        break
                
                if col_name in standard_fields:
                    found = True
                    break
                
                if frappe.db.has_column(tbl.replace("tab", "").strip(), col_name):
                    found = True
                    break
            
            if not found:
                return {"ok": False, "error": f"Column '{col_name}' not found in {tables_in_query}"}

        return {"ok": True, "sql": sql}

    except Exception as e:
        return {"ok": False, "error": f"Schema Validation Error: {str(e)}"}