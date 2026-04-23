# Tank Management Database Schema (PostgreSQL)

**CRITICAL INSTRUCTIONS:**
- This is a PostgreSQL database - use PostgreSQL syntax only
- **NEVER query information_schema, pg_catalog, or any system tables**
- **NEVER attempt to discover schema information - it's already provided below**
- Use ONLY the tables listed in this schema
- All necessary schema information is provided - do not attempt to discover more

**IMPORTANT**: This is a PostgreSQL database. Use PostgreSQL syntax:
- Date functions: `EXTRACT(MONTH FROM "createdAt")`, `CURRENT_DATE`, `NOW()`
- NOT MySQL functions like `MONTH()`, `CURDATE()`
- Column names are case-sensitive, use double quotes for mixed case: `"createdAt"`

## Tank Tables

- **TankDimensions**: id, "createdAt", "updatedAt", ... (0 rows)
- **TankThikness**: id, "createdAt", "updatedAt", ... (35 rows)
- **iso_tank**: id, "createdAt", "updatedAt", ... (4,701 rows)
- **iso_tank_entry_snapshot**: id, "createdAt", ... (4 rows)
- **rejected_tankers**: id, "createdAt" (3 rows)
- **service_tank**: id, "createdAt", "updatedAt", ... (4,114 rows)
- **suraksha_tanker**: id, "createdAt", "updatedAt" (2,871 rows)
- **tank_images**: id, "createdAt", "updatedAt" (222 rows)

## Vehicle & Entry Tables

- **general_vehicle**: id, "createdAt", "updatedAt", ... (6 rows)
- **suraksha_vehicle**: id, "createdAt", "updatedAt", ... (2,871 rows)
- **vehicle_in**: id, "createdAt", "updatedAt", ... (7,891 rows)
- **vehicle_out**: id, "createdAt", "updatedAt", ... (8,504 rows)

## Certificate Tables

- **certificate_entries**: id, "createdAt", "updatedAt" (7 rows)
- **certificate_fields**: id, name, "createdAt", ... (120,825 rows)
- **iso_certificates**: id, "createdAt", "updatedAt", ... (1 rows)
- **service_certificate_entries**: id, "createdAt", "updatedAt" (0 rows)
- **service_certificates**: id, "createdAt", "updatedAt", ... (0 rows)
- **suraksha_certificate**: id, "createdAt", ... (2,840 rows)
- **suraksha_checklist**: id, "createdAt", "updatedAt", ... (2,860 rows)
- **suraksha_client_emails**: id, "createdAt", "updatedAt", ... (4 rows)
- **suraksha_tanker**: id, "createdAt", "updatedAt" (2,871 rows)
- **suraksha_vehicle**: id, "createdAt", "updatedAt", ... (2,871 rows)

## Inspection & Cleaning Tables

- **cleaning_information**: id, "createdAt", "updatedAt", ... (42 rows)
- **inspection_cycles**: id, status, "createdAt", "updatedAt", ... (0 rows)
- **iso_cleaning**: id, "createdAt", "updatedAt", ... (72 rows)
- **iso_cleaning_history**: id, "createdAt", "updatedAt", ... (196 rows)
- **iso_inspection**: id, "createdAt", "updatedAt", ... (38 rows)
- **service_cleaning_informations**: id, "createdAt", "updatedAt" (0 rows)
- **service_cleaning_process**: id, name, "createdAt", "updatedAt" (4 rows)
- **service_cleanings**: id, "createdAt", "updatedAt" (0 rows)
- **service_inspections**: id, "createdAt", "updatedAt" (0 rows)

## Other Tables

- **areas**: id, name, "createdAt", "updatedAt" (45 rows)
- **baffles**: id, "createdAt", "updatedAt" (9 rows)
- **bay_assignment**: id, status, "createdAt", "updatedAt", ... (49 rows)
- **bays**: id, "createdAt", "updatedAt" (8 rows)
- **checklist_categories**: id, name, "createdAt", "updatedAt" (6 rows)
- **checklist_entries**: id, "createdAt", "updatedAt", ... (624 rows)
- **checklist_groups**: id, name, "createdAt", "updatedAt" (1 rows)
- **checklist_groups_remarks**: id, "createdAt", "updatedAt", ... (18,652 rows)
- **checklist_items**: id, name, "createdAt", "updatedAt" (32 rows)
- **clients**: id, name, "createdAt", "updatedAt", ... (12 rows)
- **compartment**: id, "createdAt", "updatedAt" (111 rows)
- **document_checklist**: id, "createdAt", "updatedAt", ... (39,304 rows)
- **due_test**: id, "createdAt", "updatedAt", ... (1 rows)
- **estimate_items**: id, "createdAt", ... (4 rows)
- **estimate_rates**: id, "createdAt", "updatedAt" (12 rows)
- **estimate_tasks**: id, "createdAt", "updatedAt", ... (0 rows)
- **estimates**: id, "createdAt", "updatedAt", ... (4 rows)
- **external_checklist**: id, "createdAt", "updatedAt", ... (228,543 rows)
- **items**: id, "createdAt", "updatedAt", ... (3,279 rows)
- **leak_test**: id, "createdAt", "updatedAt", ... (30 rows)
- **material_in**: id, "createdAt", "updatedAt", ... (77 rows)
- **material_in_item**: id, "createdAt", "updatedAt" (107 rows)
- **material_out**: id, "createdAt", "updatedAt", ... (21 rows)
- **material_out_item**: id, "createdAt", "updatedAt" (22 rows)
- **modules**: id, "createdAt", "updatedAt" (41 rows)
- **operators**: id, name, "createdAt", "updatedAt" (120 rows)
- **owners**: id, name, "createdAt", "updatedAt" (38 rows)
- **point_survey**: id, "createdAt", "updatedAt", ... (2,021 rows)
- **protection_covers**: id, "createdAt", "updatedAt", ... (14 rows)
- **prv**: id, "createdAt", "updatedAt", ... (474 rows)
- **roles**: id, "createdAt", "updatedAt" (12 rows)
- **roles_modules**: id, "createdAt", "updatedAt" (84 rows)
- **service_clients**: id, name, "createdAt", "updatedAt" (23 rows)
- **service_estimates**: id, "createdAt", "updatedAt", ... (0 rows)
- **shippers**: id, name, "createdAt", "updatedAt" (12 rows)
- **sub_areas**: id, name, "createdAt", "updatedAt" (199 rows)
- **surveyForm**: id, "createdAt", "updatedAt", ... (467 rows)
- **survey_checklist**: id, name, status, "createdAt", "updatedAt", ... (12,574 rows)
- **swing_bolt**: id, "createdAt", "updatedAt", ... (111 rows)
- **transporters**: id, name, "createdAt", "updatedAt" (0 rows)
- **user**: id, name, "createdAt", "updatedAt", ... (15 rows)
- **visitor**: id, name, "createdAt", "updatedAt", ... (78 rows)

## PostgreSQL Date Query Examples

```sql
-- This month
WHERE EXTRACT(MONTH FROM "createdAt") = EXTRACT(MONTH FROM CURRENT_DATE)
  AND EXTRACT(YEAR FROM "createdAt") = EXTRACT(YEAR FROM CURRENT_DATE)

-- Today
WHERE DATE("createdAt") = CURRENT_DATE

-- Last 30 days
WHERE "createdAt" >= CURRENT_DATE - INTERVAL '30 days'

-- This year
WHERE EXTRACT(YEAR FROM "createdAt") = EXTRACT(YEAR FROM CURRENT_DATE)
```

## Common Query Patterns

```sql
-- Count ISO tanks
SELECT COUNT(*) FROM iso_tank;

-- Certificates created this month
SELECT COUNT(*) FROM suraksha_certificate 
WHERE EXTRACT(MONTH FROM "createdAt") = EXTRACT(MONTH FROM CURRENT_DATE);

```
