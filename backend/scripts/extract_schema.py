#!/usr/bin/env python3
"""Extract complete database schema and generate schema files."""

import sys
import os
import json
from datetime import datetime

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import get_db

def extract_complete_schema():
    """Extract complete database schema with all tables, columns, and types."""
    print("Extracting complete database schema...")
    
    db = get_db()
    
    # Get all tables
    tables_query = """
    SELECT 
        table_name,
        table_type
    FROM information_schema.tables 
    WHERE table_schema = 'public' 
    ORDER BY table_name;
    """
    
    tables = db.execute_query(tables_query)
    print(f"Found {len(tables)} tables")
    
    schema_data = {
        "database_type": "PostgreSQL",
        "extracted_at": datetime.now().isoformat(),
        "tables": {}
    }
    
    for table in tables:
        table_name = table['table_name']
        print(f"  Processing table: {table_name}")
        
        # Get columns for this table
        columns_query = f"""
        SELECT 
            column_name,
            data_type,
            is_nullable,
            column_default,
            character_maximum_length,
            numeric_precision,
            numeric_scale,
            ordinal_position
        FROM information_schema.columns 
        WHERE table_name = '{table_name}' 
        AND table_schema = 'public'
        ORDER BY ordinal_position;
        """
        
        columns = db.execute_query(columns_query)
        
        # Get primary keys
        pk_query = f"""
        SELECT column_name
        FROM information_schema.key_column_usage k
        JOIN information_schema.table_constraints t
        ON k.constraint_name = t.constraint_name
        WHERE t.table_name = '{table_name}'
        AND t.constraint_type = 'PRIMARY KEY'
        AND t.table_schema = 'public';
        """
        
        primary_keys = db.execute_query(pk_query)
        pk_columns = [pk['column_name'] for pk in primary_keys]
        
        # Get foreign keys - try formal constraints first
        fk_query = f"""
        SELECT 
            kcu.column_name,
            ccu.table_name AS foreign_table_name,
            ccu.column_name AS foreign_column_name
        FROM information_schema.table_constraints AS tc 
        JOIN information_schema.key_column_usage AS kcu
        ON tc.constraint_name = kcu.constraint_name
        AND tc.table_schema = kcu.table_schema
        JOIN information_schema.constraint_column_usage AS ccu
        ON ccu.constraint_name = tc.constraint_name
        AND ccu.table_schema = tc.table_schema
        WHERE tc.constraint_type = 'FOREIGN KEY' 
        AND tc.table_name = '{table_name}'
        AND tc.table_schema = 'public';
        """
        
        foreign_keys = db.execute_query(fk_query)
        
        # If no formal FK constraints, infer from naming conventions
        # Common patterns: tableNameId, table_name_id, tableid
        if not foreign_keys:
            inferred_fks = []
            for col_name in [c['column_name'] for c in columns]:
                # Pattern 1: ends with 'Id' (camelCase)
                if col_name.endswith('Id') and col_name != 'id':
                    # Extract potential table name
                    potential_table = col_name[:-2]  # Remove 'Id'
                    # Convert camelCase to snake_case
                    import re
                    snake_case = re.sub('([a-z0-9])([A-Z])', r'\1_\2', potential_table).lower()
                    
                    # Check if this table exists
                    if snake_case in [t['table_name'] for t in tables]:
                        inferred_fks.append({
                            'column_name': col_name,
                            'foreign_table_name': snake_case,
                            'foreign_column_name': 'id'
                        })
                    # Also try the camelCase version
                    elif potential_table in [t['table_name'] for t in tables]:
                        inferred_fks.append({
                            'column_name': col_name,
                            'foreign_table_name': potential_table,
                            'foreign_column_name': 'id'
                        })
            
            foreign_keys = inferred_fks
        
        # Get row count (sample)
        try:
            count_query = f"SELECT COUNT(*) as count FROM \"{table_name}\""
            count_result = db.execute_query(count_query)
            row_count = count_result[0]['count'] if count_result else 0
        except:
            row_count = 0
        
        schema_data["tables"][table_name] = {
            "type": table['table_type'],
            "row_count": row_count,
            "columns": {},
            "primary_keys": pk_columns,
            "foreign_keys": {}
        }
        
        # Process columns
        for col in columns:
            col_name = col['column_name']
            schema_data["tables"][table_name]["columns"][col_name] = {
                "data_type": col['data_type'],
                "is_nullable": col['is_nullable'] == 'YES',
                "default": col['column_default'],
                "max_length": col['character_maximum_length'],
                "precision": col['numeric_precision'],
                "scale": col['numeric_scale'],
                "position": col['ordinal_position']
            }
        
        # Process foreign keys
        for fk in foreign_keys:
            schema_data["tables"][table_name]["foreign_keys"][fk['column_name']] = {
                "references_table": fk['foreign_table_name'],
                "references_column": fk['foreign_column_name']
            }
    
    return schema_data

def generate_schema_files(schema_data):
    """Generate various schema files for the application."""
    
    # 1. Complete JSON schema
    with open('schema/complete_schema.json', 'w') as f:
        json.dump(schema_data, f, indent=2, default=str)
    print("✓ Generated schema/complete_schema.json")
    
    # 2. Table list for query validator
    table_names = list(schema_data["tables"].keys())
    with open('schema/allowed_tables.py', 'w') as f:
        f.write('"""Auto-generated list of allowed tables."""\n\n')
        f.write('# Generated on: ' + schema_data["extracted_at"] + '\n')
        f.write('# Total tables: ' + str(len(table_names)) + '\n\n')
        f.write('ALLOWED_TABLES = {\n')
        for table in sorted(table_names):
            f.write(f'    "{table}",\n')
        f.write('}\n')
    print("✓ Generated schema/allowed_tables.py")
    
    # 3. LLM-friendly schema description
    with open('schema/llm_schema.md', 'w') as f:
        # Write header with anti-introspection instructions
        f.write('# Tank Management Database Schema (PostgreSQL)\n\n')
        f.write('**CRITICAL INSTRUCTIONS:**\n')
        f.write('- This is a PostgreSQL database - use PostgreSQL syntax only\n')
        f.write('- **NEVER query information_schema, pg_catalog, or any system tables**\n')
        f.write('- **NEVER attempt to discover schema information - it\'s already provided below**\n')
        f.write('- **All foreign key relationships are documented below - do not try to discover them**\n')
        f.write('- Use ONLY the tables listed in this schema\n')
        f.write('- All necessary schema information is provided - do not attempt to discover more\n\n')
        
        f.write('**IMPORTANT**: This is a PostgreSQL database. Use PostgreSQL syntax:\n')
        f.write('- Date functions: `EXTRACT(MONTH FROM "createdAt")`, `CURRENT_DATE`, `NOW()`\n')
        f.write('- NOT MySQL functions like `MONTH()`, `CURDATE()`\n')
        f.write('- **CRITICAL**: Column names with mixed case MUST use double quotes: `"vehicleInId"`, `"createdAt"`, `"isoTankStatus"`\n')
        f.write('- Without quotes, PostgreSQL converts to lowercase and queries will fail\n')
        f.write('- Example: `t.vehicleInId` is WRONG → use `t."vehicleInId"` instead\n\n')
        
        # Core tables that should have complete column lists
        core_tables = {'iso_tank', 'service_tank', 'suraksha_certificate', 'vehicle_in', 'vehicle_out'}
        
        # Group tables by category
        tank_tables = [t for t in table_names if 'tank' in t.lower()]
        vehicle_tables = [t for t in table_names if 'vehicle' in t.lower()]
        cert_tables = [t for t in table_names if 'certificate' in t.lower() or 'suraksha' in t.lower()]
        inspection_tables = [t for t in table_names if 'inspection' in t.lower() or 'cleaning' in t.lower()]
        
        def write_table_group(f, title, tables, schema_data, core_tables):
            if tables:
                f.write(f'## {title}\n\n')
                for table in sorted(tables):
                    table_info = schema_data["tables"][table]
                    row_count = table_info["row_count"]
                    
                    # Check if this is a core table that needs complete column list
                    is_core = table in core_tables
                    
                    if is_core:
                        # Write complete column list for core tables
                        f.write(f'### {table}\n\n')
                        f.write(f'**Row count**: {row_count:,}\n\n')
                        f.write('**Columns**:\n')
                        for col_name, col_info in sorted(table_info["columns"].items(), key=lambda x: x[1]['position']):
                            col_type = col_info['data_type']
                            nullable = ' (nullable)' if col_info['is_nullable'] else ''
                            pk = ' **[PK]**' if col_name in table_info["primary_keys"] else ''
                            
                            # Check if this is a foreign key
                            fk_info = ''
                            if col_name in table_info["foreign_keys"]:
                                fk = table_info["foreign_keys"][col_name]
                                fk_info = f' → `{fk["references_table"]}.{fk["references_column"]}`'
                            
                            f.write(f'- `{col_name}`: {col_type}{nullable}{pk}{fk_info}\n')
                        f.write('\n')
                    else:
                        # Write abbreviated column list for non-core tables
                        key_columns = []
                        fk_notes = []
                        
                        for col_name, col_info in table_info["columns"].items():
                            if col_name in table_info["primary_keys"]:
                                key_columns.append(f"{col_name} (PK)")
                            elif col_name.lower() in ['createdat', 'created_at', 'updatedat', 'updated_at']:
                                key_columns.append(f'"{col_name}"')
                            elif col_name.lower() in ['id', 'name', 'number', 'status']:
                                key_columns.append(col_name)
                        
                        # Add FK information
                        if table_info["foreign_keys"]:
                            for fk_col, fk_info in table_info["foreign_keys"].items():
                                fk_notes.append(f'{fk_col} → {fk_info["references_table"]}')
                        
                        key_cols_str = ', '.join(key_columns[:6])  # Limit to first 6 columns
                        if len(table_info["columns"]) > 6:
                            key_cols_str += ', ...'
                        
                        fk_str = ''
                        if fk_notes:
                            fk_str = f' | FK: {", ".join(fk_notes[:3])}'
                            if len(fk_notes) > 3:
                                fk_str += ', ...'
                        
                        f.write(f'- **{table}**: {key_cols_str} ({row_count:,} rows){fk_str}\n')
                f.write('\n')
        
        write_table_group(f, 'Tank Tables', tank_tables, schema_data, core_tables)
        write_table_group(f, 'Vehicle & Entry Tables', vehicle_tables, schema_data, core_tables)
        write_table_group(f, 'Certificate Tables', cert_tables, schema_data, core_tables)
        write_table_group(f, 'Inspection & Cleaning Tables', inspection_tables, schema_data, core_tables)
        
        # Other tables
        other_tables = [t for t in table_names if t not in tank_tables + vehicle_tables + cert_tables + inspection_tables]
        write_table_group(f, 'Other Tables', other_tables, schema_data, core_tables)
        
        # PostgreSQL examples
        f.write('## PostgreSQL Date Query Examples\n\n')
        f.write('```sql\n')
        f.write('-- This month\n')
        f.write('WHERE EXTRACT(MONTH FROM "createdAt") = EXTRACT(MONTH FROM CURRENT_DATE)\n')
        f.write('  AND EXTRACT(YEAR FROM "createdAt") = EXTRACT(YEAR FROM CURRENT_DATE)\n\n')
        f.write('-- Today\n')
        f.write('WHERE DATE("createdAt") = CURRENT_DATE\n\n')
        f.write('-- Last 30 days\n')
        f.write('WHERE "createdAt" >= CURRENT_DATE - INTERVAL \'30 days\'\n\n')
        f.write('-- This year\n')
        f.write('WHERE EXTRACT(YEAR FROM "createdAt") = EXTRACT(YEAR FROM CURRENT_DATE)\n')
        f.write('```\n\n')
        
        # Common queries
        f.write('## Common Query Patterns\n\n')
        f.write('```sql\n')
        if 'iso_tank' in table_names:
            f.write('-- Count ISO tanks\n')
            f.write('SELECT COUNT(*) FROM iso_tank;\n\n')
        if 'suraksha_certificate' in table_names:
            f.write('-- Certificates created this month\n')
            f.write('SELECT COUNT(*) FROM suraksha_certificate \n')
            f.write('WHERE EXTRACT(MONTH FROM "createdAt") = EXTRACT(MONTH FROM CURRENT_DATE);\n\n')
        f.write('```\n\n')
        
        # Common JOIN patterns
        f.write('## Common Join Patterns\n\n')
        f.write('Use these patterns to query related data across tables. All examples use proper PostgreSQL JOIN syntax.\n\n')
        f.write('```sql\n')
        
        # Tanks with vehicle information
        if 'iso_tank' in table_names and 'vehicle_in' in table_names:
            f.write('-- ISO tanks with their entry vehicle information\n')
            f.write('SELECT \n')
            f.write('    t."tankNumber",\n')
            f.write('    t."isoTankStatus",\n')
            f.write('    v.vehicle_number,\n')
            f.write('    v.in_date_time\n')
            f.write('FROM iso_tank t\n')
            f.write('JOIN vehicle_in v ON t."vehicleInId" = v.id\n')
            f.write('WHERE t."isoTankStatus" = \'ACTIVE\';\n\n')
        
        # Tanks with certificates
        if 'iso_tank' in table_names and 'suraksha_certificate' in table_names:
            f.write('-- Tanks with their certificates\n')
            f.write('SELECT \n')
            f.write('    t."tankNumber",\n')
            f.write('    COUNT(c.id) as certificate_count\n')
            f.write('FROM iso_tank t\n')
            f.write('LEFT JOIN suraksha_certificate c ON c."tankId" = t.id\n')
            f.write('GROUP BY t.id, t."tankNumber";\n\n')
        
        # Cleaning with bay assignments
        if 'iso_cleaning' in table_names and 'bay_assignment' in table_names and 'bays' in table_names:
            f.write('-- Cleaning jobs with bay assignments\n')
            f.write('SELECT \n')
            f.write('    c.id as cleaning_id,\n')
            f.write('    b."bayNumber",\n')
            f.write('    ba.status as assignment_status,\n')
            f.write('    ba."assignedAt"\n')
            f.write('FROM iso_cleaning c\n')
            f.write('JOIN bay_assignment ba ON ba."isoCleaningId" = c.id\n')
            f.write('JOIN bays b ON ba."bayId" = b.id\n')
            f.write('WHERE ba.status = \'ACTIVE\';\n\n')
        
        # Vehicles with tanks (both in and out)
        if 'vehicle_in' in table_names and 'iso_tank' in table_names:
            f.write('-- Vehicles that brought in tanks (with tank details)\n')
            f.write('SELECT \n')
            f.write('    v.vehicle_number,\n')
            f.write('    v.in_date_time,\n')
            f.write('    t."tankNumber",\n')
            f.write('    t."isoTankStatus"\n')
            f.write('FROM vehicle_in v\n')
            f.write('LEFT JOIN iso_tank t ON t."vehicleInId" = v.id\n')
            f.write('WHERE DATE(v.in_date_time) = CURRENT_DATE;\n\n')
        
        # Certificates with checklist data
        if 'suraksha_certificate' in table_names and 'suraksha_checklist' in table_names:
            f.write('-- Certificates with their checklist completion\n')
            f.write('SELECT \n')
            f.write('    c.id as certificate_id,\n')
            f.write('    c."createdAt",\n')
            f.write('    COUNT(cl.id) as checklist_items\n')
            f.write('FROM suraksha_certificate c\n')
            f.write('LEFT JOIN suraksha_checklist cl ON cl."certificateId" = c.id\n')
            f.write('GROUP BY c.id, c."createdAt"\n')
            f.write('ORDER BY c."createdAt" DESC;\n\n')
        
        f.write('```\n')
    
    print("✓ Generated schema/llm_schema.md")
    
    # 4. Summary report
    with open('schema/schema_summary.txt', 'w') as f:
        f.write(f'Database Schema Summary\n')
        f.write(f'Generated: {schema_data["extracted_at"]}\n')
        f.write(f'Database: PostgreSQL\n')
        f.write(f'Total Tables: {len(table_names)}\n\n')
        
        total_rows = sum(table_info["row_count"] for table_info in schema_data["tables"].values())
        f.write(f'Total Rows: {total_rows:,}\n\n')
        
        f.write('Largest Tables:\n')
        sorted_tables = sorted(schema_data["tables"].items(), key=lambda x: x[1]["row_count"], reverse=True)
        for table_name, table_info in sorted_tables[:10]:
            f.write(f'  {table_name}: {table_info["row_count"]:,} rows\n')
    
    print("✓ Generated schema/schema_summary.txt")

def main():
    """Main function."""
    try:
        # Create schema directory
        os.makedirs('schema', exist_ok=True)
        
        # Extract schema
        schema_data = extract_complete_schema()
        
        # Generate files
        generate_schema_files(schema_data)
        
        print(f"\n✅ Schema extraction complete!")
        print(f"📊 Found {len(schema_data['tables'])} tables")
        print(f"📁 Files generated in schema/ directory")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)