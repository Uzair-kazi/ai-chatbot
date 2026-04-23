-- Tank Management System - Table Creation Script
-- Run this to create all necessary tables with sample data

-- Drop tables if they exist (for clean setup)
DROP TABLE IF EXISTS maintenance_logs CASCADE;
DROP TABLE IF EXISTS alerts CASCADE;
DROP TABLE IF EXISTS tank_readings CASCADE;
DROP TABLE IF EXISTS tanks CASCADE;
DROP TABLE IF EXISTS locations CASCADE;
DROP TABLE IF EXISTS tank_types CASCADE;

-- Create tank_types table
CREATE TABLE tank_types (
    id VARCHAR(50) PRIMARY KEY,
    type_name VARCHAR(255) NOT NULL,
    description TEXT
);

-- Create locations table
CREATE TABLE locations (
    id VARCHAR(50) PRIMARY KEY,
    location_name VARCHAR(255) NOT NULL,
    address TEXT
);

-- Create tanks table
CREATE TABLE tanks (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    capacity INTEGER NOT NULL,
    type_id VARCHAR(50) REFERENCES tank_types(id),
    location_id VARCHAR(50) REFERENCES locations(id),
    status VARCHAR(50)
);

-- Create tank_readings table
CREATE TABLE tank_readings (
    id VARCHAR(50) PRIMARY KEY,
    tank_id VARCHAR(50) REFERENCES tanks(id),
    reading_value DECIMAL(10, 2),
    reading_date TIMESTAMP NOT NULL,
    sensor_type VARCHAR(100)
);

-- Create alerts table
CREATE TABLE alerts (
    id VARCHAR(50) PRIMARY KEY,
    tank_id VARCHAR(50) REFERENCES tanks(id),
    alert_type VARCHAR(100) NOT NULL,
    alert_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create maintenance_logs table
CREATE TABLE maintenance_logs (
    id VARCHAR(50) PRIMARY KEY,
    tank_id VARCHAR(50) REFERENCES tanks(id),
    maintenance_type VARCHAR(100) NOT NULL,
    performed_at TIMESTAMP NOT NULL,
    notes TEXT
);

-- Insert sample data

-- Tank types
INSERT INTO tank_types (id, type_name, description) VALUES
    ('TT001', 'Storage Tank', 'Large capacity storage tank for liquids'),
    ('TT002', 'Pressure Tank', 'High-pressure tank for gases'),
    ('TT003', 'Chemical Tank', 'Specialized tank for chemical storage');

-- Locations
INSERT INTO locations (id, location_name, address) VALUES
    ('LOC001', 'Warehouse A', '123 Industrial Blvd, Building A'),
    ('LOC002', 'Warehouse B', '456 Storage Ave, Building B'),
    ('LOC003', 'Facility C', '789 Tank Farm Rd, Facility C');

-- Tanks
INSERT INTO tanks (id, name, capacity, type_id, location_id, status) VALUES
    ('T001', 'Tank Alpha', 5000, 'TT001', 'LOC001', 'ACTIVE'),
    ('T002', 'Tank Beta', 3000, 'TT001', 'LOC001', 'ACTIVE'),
    ('T003', 'Tank Gamma', 7000, 'TT002', 'LOC002', 'MAINTENANCE'),
    ('T004', 'Tank Delta', 4500, 'TT003', 'LOC002', 'ACTIVE'),
    ('T005', 'Tank Epsilon', 6000, 'TT001', 'LOC003', 'INACTIVE');

-- Tank readings
INSERT INTO tank_readings (id, tank_id, reading_value, reading_date, sensor_type) VALUES
    ('TR001', 'T001', 4200.50, '2024-01-15 10:00:00', 'LEVEL'),
    ('TR002', 'T001', 4150.25, '2024-01-15 14:00:00', 'LEVEL'),
    ('TR003', 'T002', 2800.00, '2024-01-15 10:00:00', 'LEVEL'),
    ('TR004', 'T003', 6500.75, '2024-01-15 10:00:00', 'PRESSURE'),
    ('TR005', 'T004', 3900.00, '2024-01-15 10:00:00', 'TEMPERATURE');

-- Alerts
INSERT INTO alerts (id, tank_id, alert_type, alert_message, created_at) VALUES
    ('A001', 'T001', 'HIGH_LEVEL', 'Tank level approaching maximum capacity', '2024-01-15 11:30:00'),
    ('A002', 'T003', 'MAINTENANCE_DUE', 'Scheduled maintenance required', '2024-01-14 09:00:00');

-- Maintenance logs
INSERT INTO maintenance_logs (id, tank_id, maintenance_type, performed_at, notes) VALUES
    ('ML001', 'T001', 'INSPECTION', '2024-01-10 08:00:00', 'Routine inspection completed. All systems normal.'),
    ('ML002', 'T003', 'REPAIR', '2024-01-12 14:00:00', 'Pressure valve replaced. Testing in progress.'),
    ('ML003', 'T002', 'CLEANING', '2024-01-08 10:00:00', 'Tank cleaned and sanitized.');

-- Grant SELECT permissions to readonly user
GRANT SELECT ON ALL TABLES IN SCHEMA public TO chatbot_readonly;

-- Display summary
SELECT 'Tables created successfully!' as status;
SELECT 'Tank Types: ' || COUNT(*) as summary FROM tank_types
UNION ALL
SELECT 'Locations: ' || COUNT(*) FROM locations
UNION ALL
SELECT 'Tanks: ' || COUNT(*) FROM tanks
UNION ALL
SELECT 'Tank Readings: ' || COUNT(*) FROM tank_readings
UNION ALL
SELECT 'Alerts: ' || COUNT(*) FROM alerts
UNION ALL
SELECT 'Maintenance Logs: ' || COUNT(*) FROM maintenance_logs;
