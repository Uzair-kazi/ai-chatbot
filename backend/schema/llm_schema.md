# Tank Management Database Schema (PostgreSQL)

**CRITICAL INSTRUCTIONS:**
- This is a PostgreSQL database - use PostgreSQL syntax only
- **NEVER query information_schema, pg_catalog, or any system tables**
- **NEVER attempt to discover schema information - it's already provided below**
- **All foreign key relationships are documented below - do not try to discover them**
- Use ONLY the tables listed in this schema
- All necessary schema information is provided - do not attempt to discover more

**IMPORTANT**: This is a PostgreSQL database. Use PostgreSQL syntax:
- Date functions: `EXTRACT(MONTH FROM "createdAt")`, `CURRENT_DATE`, `NOW()`
- NOT MySQL functions like `MONTH()`, `CURDATE()`
- **CRITICAL**: Column names with mixed case MUST use double quotes: `"vehicleInId"`, `"createdAt"`, `"isoTankStatus"`
- Without quotes, PostgreSQL converts to lowercase and queries will fail
- Example: `t.vehicleInId` is WRONG → use `t."vehicleInId"` instead

## Tank Tables

- **TankDimensions**: id, "createdAt", "updatedAt", ... (0 rows)
- **TankThikness**: id, "createdAt", "updatedAt", ... (35 rows)
### iso_tank

**Row count**: 4,701

**Columns**:
- `id`: text
- `tankNumber`: text
- `isoTankStatus`: text (nullable)
- `vehicleInId`: text (nullable) → `vehicle_in.id`
- `vehicleOutId`: text (nullable) → `vehicle_out.id`
- `createdAt`: timestamp with time zone
- `updatedAt`: timestamp with time zone
- `surveyFormId`: text (nullable) → `surveyForm.id`
- `isTankFromService`: boolean (nullable)
- `initialLastCertificate`: text (nullable)
- `isEdited`: boolean

- **iso_tank_entry_snapshot**: id, "createdAt", ... (4 rows) | FK: isoTankId → iso_tank
- **rejected_tankers**: id, "createdAt" (3 rows)
### service_tank

**Row count**: 4,114

**Columns**:
- `id`: text
- `tank_number`: text (nullable)
- `vehicle_in_id`: text (nullable)
- `vehicle_out_id`: text (nullable)
- `service_tank_status`: text
- `createdAt`: timestamp with time zone
- `updatedAt`: timestamp with time zone
- `isTankFromService`: boolean (nullable)

- **suraksha_tanker**: id, "createdAt", "updatedAt" (2,871 rows)
- **tank_images**: id, "createdAt", "updatedAt" (222 rows) | FK: surveyFormId → surveyForm

## Vehicle & Entry Tables

- **general_vehicle**: id, "createdAt", "updatedAt", ... (6 rows)
- **suraksha_vehicle**: id, "createdAt", "updatedAt", ... (2,871 rows)
### vehicle_in

**Row count**: 7,891

**Columns**:
- `id`: text
- `vehicle_number`: text
- `transporter_number`: text (nullable)
- `transporter_name`: text (nullable)
- `owner_name`: text (nullable)
- `operator_name`: text
- `company_consignee_name`: text (nullable)
- `rgp_number`: text (nullable)
- `nrgp_number`: text (nullable)
- `driver_name`: text
- `driver_mobile_number`: text
- `license_number`: text
- `report_date_time`: timestamp without time zone
- `in_date_time`: timestamp without time zone (nullable)
- `image`: ARRAY (nullable)
- `department`: USER-DEFINED
- `tank_type`: text
- `other_tank_type`: text (nullable)
- `vehicle_status`: USER-DEFINED
- `location`: text (nullable)
- `purpose`: text (nullable)
- `last_cargo`: text (nullable)
- `createdAt`: timestamp with time zone
- `updatedAt`: timestamp with time zone
- `croyance_client_name`: text (nullable)

### vehicle_out

**Row count**: 8,504

**Columns**:
- `id`: text
- `out_date_time`: timestamp without time zone
- `out_vehicle_number`: text
- `out_transporter_number`: text (nullable)
- `out_transporter_name`: text (nullable)
- `out_driver_name`: text
- `out_driver_mobile_number`: text
- `out_license_number`: text
- `shipper_name`: text (nullable)
- `out_vehicle_status`: text
- `createdAt`: timestamp with time zone
- `updatedAt`: timestamp with time zone


## Certificate Tables

- **certificate_entries**: id, "createdAt", "updatedAt" (7 rows)
- **certificate_fields**: id, name, "createdAt", ... (120,825 rows)
- **iso_certificates**: id, "createdAt", "updatedAt", ... (1 rows) | FK: isoCleaningId → iso_cleaning
- **service_certificate_entries**: id, "createdAt", "updatedAt" (0 rows)
- **service_certificates**: id, "createdAt", "updatedAt", ... (0 rows)
### suraksha_certificate

**Row count**: 2,840

**Columns**:
- `id`: text
- `certificate_number`: text
- `client_name`: text
- `based_on_which_client`: text (nullable)
- `suraksha_certificate`: text (nullable)
- `checklist_excel`: text (nullable)
- `is_hydro_test_with_pressure`: boolean (nullable)
- `registration_number`: text
- `image`: text
- `notes`: text (nullable)
- `email`: text (nullable)
- `tank_thiknessId`: text (nullable)
- `suraksha_checklistId`: text (nullable) → `suraksha_checklist.id`
- `createdAt`: timestamp with time zone
- `updateAt`: timestamp with time zone
- `created_by`: text (nullable)
- `updated_by`: text (nullable)
- `tank_dimensionsId`: text (nullable)

- **suraksha_checklist**: id, "createdAt", "updatedAt", ... (2,860 rows)
- **suraksha_client_emails**: id, "createdAt", "updatedAt", ... (4 rows)
- **suraksha_tanker**: id, "createdAt", "updatedAt" (2,871 rows)
- **suraksha_vehicle**: id, "createdAt", "updatedAt", ... (2,871 rows)

## Inspection & Cleaning Tables

- **cleaning_information**: id, "createdAt", "updatedAt", ... (42 rows) | FK: isoCleaningId → iso_cleaning
- **inspection_cycles**: id, status, "createdAt", "updatedAt", ... (0 rows) | FK: surakshaChecklistId → suraksha_checklist, surakshaVehicleId → suraksha_vehicle
- **iso_cleaning**: id, "createdAt", "updatedAt", ... (72 rows)
- **iso_cleaning_history**: id, "createdAt", "updatedAt", ... (196 rows) | FK: isoTankId → iso_tank, isoCleaningId → iso_cleaning
- **iso_inspection**: id, "createdAt", "updatedAt", ... (38 rows) | FK: isoCleaningId → iso_cleaning
- **service_cleaning_informations**: id, "createdAt", "updatedAt" (0 rows)
- **service_cleaning_process**: id, name, "createdAt", "updatedAt" (4 rows)
- **service_cleanings**: id, "createdAt", "updatedAt" (0 rows) | FK: serviceTankId → service_tank
- **service_inspections**: id, "createdAt", "updatedAt" (0 rows)

## Other Tables

- **areas**: id, name, "createdAt", "updatedAt" (45 rows)
- **baffles**: id, "createdAt", "updatedAt" (9 rows) | FK: compartmentId → compartment
- **bay_assignment**: id, status, "createdAt", "updatedAt", ... (49 rows) | FK: isoCleaningId → iso_cleaning
- **bays**: id, "createdAt", "updatedAt" (8 rows)
- **checklist_categories**: id, name, "createdAt", "updatedAt" (6 rows)
- **checklist_entries**: id, "createdAt", "updatedAt", ... (624 rows) | FK: isoInspectionId → iso_inspection
- **checklist_groups**: id, name, "createdAt", "updatedAt" (1 rows)
- **checklist_groups_remarks**: id, "createdAt", "updatedAt", ... (18,652 rows)
- **checklist_items**: id, name, "createdAt", "updatedAt" (32 rows)
- **clients**: id, name, "createdAt", "updatedAt", ... (12 rows)
- **compartment**: id, "createdAt", "updatedAt" (111 rows) | FK: compartmentId → compartment
- **document_checklist**: id, "createdAt", "updatedAt", ... (39,304 rows)
- **due_test**: id, "createdAt", "updatedAt", ... (1 rows) | FK: isoCleaningId → iso_cleaning
- **estimate_items**: id, "createdAt", ... (4 rows)
- **estimate_rates**: id, "createdAt", "updatedAt" (12 rows)
- **estimate_tasks**: id, "createdAt", "updatedAt", ... (0 rows)
- **estimates**: id, "createdAt", "updatedAt", ... (4 rows)
- **external_checklist**: id, "createdAt", "updatedAt", ... (228,543 rows)
- **items**: id, "createdAt", "updatedAt", ... (3,279 rows)
- **leak_test**: id, "createdAt", "updatedAt", ... (30 rows) | FK: isoCleaningId → iso_cleaning
- **material_in**: id, "createdAt", "updatedAt", ... (77 rows)
- **material_in_item**: id, "createdAt", "updatedAt" (107 rows)
- **material_out**: id, "createdAt", "updatedAt", ... (21 rows)
- **material_out_item**: id, "createdAt", "updatedAt" (22 rows)
- **modules**: id, "createdAt", "updatedAt" (41 rows)
- **operators**: id, name, "createdAt", "updatedAt" (120 rows)
- **owners**: id, name, "createdAt", "updatedAt" (38 rows)
- **point_survey**: id, "createdAt", "updatedAt", ... (2,021 rows)
- **protection_covers**: id, "createdAt", "updatedAt", ... (14 rows) | FK: compartmentId → compartment
- **prv**: id, "createdAt", "updatedAt", ... (474 rows)
- **roles**: id, "createdAt", "updatedAt" (12 rows)
- **roles_modules**: id, "createdAt", "updatedAt" (84 rows)
- **service_clients**: id, name, "createdAt", "updatedAt" (23 rows)
- **service_estimates**: id, "createdAt", "updatedAt", ... (0 rows)
- **shippers**: id, name, "createdAt", "updatedAt" (12 rows)
- **sub_areas**: id, name, "createdAt", "updatedAt" (199 rows)
- **surveyForm**: id, "createdAt", "updatedAt", ... (467 rows)
- **survey_checklist**: id, name, status, "createdAt", "updatedAt", ... (12,574 rows)
- **swing_bolt**: id, "createdAt", "updatedAt", ... (111 rows) | FK: compartmentId → compartment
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

## Common Join Patterns

Use these patterns to query related data across tables. All examples use proper PostgreSQL JOIN syntax.

```sql
-- ISO tanks with their entry vehicle information
SELECT 
    t."tankNumber",
    t."isoTankStatus",
    v.vehicle_number,
    v.in_date_time
FROM iso_tank t
JOIN vehicle_in v ON t."vehicleInId" = v.id
WHERE t."isoTankStatus" = 'ACTIVE';

-- Tanks with their certificates
SELECT 
    t."tankNumber",
    COUNT(c.id) as certificate_count
FROM iso_tank t
LEFT JOIN suraksha_certificate c ON c."tankId" = t.id
GROUP BY t.id, t."tankNumber";

-- Cleaning jobs with bay assignments
SELECT 
    c.id as cleaning_id,
    b."bayNumber",
    ba.status as assignment_status,
    ba."assignedAt"
FROM iso_cleaning c
JOIN bay_assignment ba ON ba."isoCleaningId" = c.id
JOIN bays b ON ba."bayId" = b.id
WHERE ba.status = 'ACTIVE';

-- Vehicles that brought in tanks (with tank details)
SELECT 
    v.vehicle_number,
    v.in_date_time,
    t."tankNumber",
    t."isoTankStatus"
FROM vehicle_in v
LEFT JOIN iso_tank t ON t."vehicleInId" = v.id
WHERE DATE(v.in_date_time) = CURRENT_DATE;

-- Certificates with their checklist completion
SELECT 
    c.id as certificate_id,
    c."createdAt",
    COUNT(cl.id) as checklist_items
FROM suraksha_certificate c
LEFT JOIN suraksha_checklist cl ON cl."certificateId" = c.id
GROUP BY c.id, c."createdAt"
ORDER BY c."createdAt" DESC;

```
