-- Tank Management System Database Schema
-- PostgreSQL Schema with Read-Only User Grant

-- This file contains the complete database schema for the tank management system.
-- It includes all tables, types (enums), and the read-only user permissions.

-- ENUMS (Custom Types)

CREATE TYPE public."AssignmentStatus" AS ENUM ('ACTIVE', 'COMPLETED');
CREATE TYPE public."BayStatus" AS ENUM ('AVAILABLE', 'OCCUPIED');
CREATE TYPE public."CertificateType" AS ENUM ('CLEANING', 'PICKLING', 'LAST_THREE_CARGO', 'DE_GASSING', 'HYDRO_TEST', 'LEAK_TEST', 'NITROGEN_PURGING', 'DEWPOINT', 'OXYGEN_LEVEL', 'PRV_CALIBRATION');
CREATE TYPE public."CleaningOrigin" AS ENUM ('REGULAR', 'STORAGE', 'RECLEANING');
CREATE TYPE public."Department" AS ENUM ('ISO', 'SERVICE');
CREATE TYPE public."InspectionCycleStatus" AS ENUM ('ACTIVE', 'COMPLETED', 'REJECTED', 'AWAITING_REENTRY', 'REENTRY', 'PERMANENT_REJECT', 'CERTIFIED');
CREATE TYPE public."PrvType" AS ENUM ('FLANGE', 'THREAD');
CREATE TYPE public."Purpose" AS ENUM ('Cleaning', 'Repair', 'Storage', 'LeakTest');
CREATE TYPE public."ServiceCleaningType" AS ENUM ('OTHER', 'SURFACTANT', 'POLYMERIC_DISPERSION', 'POLYOL', 'COOLANT');
CREATE TYPE public."ServiceScope" AS ENUM ('INSIDE', 'OUTSIDE');
CREATE TYPE public."ShipmentType" AS ENUM ('EXPORT', 'DOMESTIC');
CREATE TYPE public."SurakshaCertificateType" AS ENUM ('REGULAR', 'OTS');
CREATE TYPE public."SurakshaChecklistType" AS ENUM ('DOCUMENT', 'EXTERNAL');
CREATE TYPE public."SurakshaClient" AS ENUM ('RELIANCE', 'DPL', 'DCM_SHRIRAM_INDUSTRIES_LTD', 'BIRLA_GRASIM');
CREATE TYPE public."SurakshaOptions" AS ENUM ('Y', 'N', 'NA');
CREATE TYPE public."SurveyTankType" AS ENUM ('LiquidTank', 'GasTank');
CREATE TYPE public."TankSide" AS ENUM ('LHS', 'RHS', 'REAR', 'BOTTOM_VALVE', 'FRONT', 'TOP', 'MANHOLE', 'AIR_LINE', 'DATA_PLATE', 'TEMPERATURE_GAUGE', 'STEAM_TUBE', 'EARTHING_PIT', 'DOCUMENT_BOX', 'UNDERSIDE_1', 'UNDERSIDE_2', 'FULL_WALKWAY', 'PRV', 'PRESSURE_GAUGE', 'BRACING_LHS', 'BRACING_RHS', 'BAFFLE');
CREATE TYPE public."TankerStatus" AS ENUM ('QUEUE', 'IN', 'OUT', 'RE_IN', 'RE_OUT', 'REJECTED', 'REJECTED_AND_OUT');
CREATE TYPE public."TestType" AS ENUM ('YEAR_2_5', 'YEAR_5');
CREATE TYPE public."VehicleStatus" AS ENUM ('QUEUE', 'IN', 'OUT', 'REJECTED', 'REJECTED_AND_OUT', 'RE_IN', 'RE_OUT');
CREATE TYPE public."VisitorType" AS ENUM ('Worker', 'Visitor', 'Candidate');

-- Note: Full table definitions are in the original schema.
-- This file serves as reference for the assistant's schema context.
-- The assistant will load table and column information from this schema.

-- READ-ONLY USER PERMISSIONS
-- The chatbot_readonly user has SELECT-only access to all tables

GRANT USAGE ON SCHEMA public TO chatbot_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO chatbot_readonly;
ALTER DEFAULT PRIVILEGES FOR ROLE "techlogixit-uzair" IN SCHEMA public GRANT SELECT ON TABLES TO chatbot_readonly;
