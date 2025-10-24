-- database.sql

-- ---
-- Context: Facility
-- Manages the physical parking facilities
-- ---
CREATE TABLE facilities (
    facility_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    location VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ---
-- NEW TABLE
-- Context: Facility (Interview with Michael)
-- Manages individual floors within a facility.
-- This is the "Parking Lot" from the original prototype.
-- ---
CREATE TABLE facility_floors (
    floor_id SERIAL PRIMARY KEY,
    facility_id INT NOT NULL REFERENCES facilities(facility_id) ON DELETE CASCADE,
    floor_level VARCHAR(50) NOT NULL, -- e.g., "1", "2", "G", "P1"
    regular_capacity INT NOT NULL DEFAULT 0,
    ev_capacity INT NOT NULL DEFAULT 0,
    
    -- Ensures a floor level is unique within its facility
    UNIQUE(facility_id, floor_level)
);

-- ---
-- Context: Parking
-- Manages the inventory of slots for each facility floor
-- ---
CREATE TABLE parking_slots (
    slot_id SERIAL PRIMARY KEY,
    -- NEW: Links to a floor, not a facility
    floor_id INT NOT NULL REFERENCES facility_floors(floor_id) ON DELETE CASCADE,
    -- Kept for easier sync logic, but derived from floor_id
    facility_id INT NOT NULL REFERENCES facilities(facility_id), 
    
    local_slot_id INT NOT NULL, -- The "Slot 1", "Slot 2" ID used by the local app
    slot_type VARCHAR(20) NOT NULL CHECK (slot_type IN ('regular', 'ev')), -- 'regular' or 'ev'
    
    -- Ensures a slot is unique within its floor
    UNIQUE(floor_id, local_slot_id, slot_type)
);

-- ---
-- Context: Customer
-- Central record of all vehicles seen by the system
-- ---
CREATE TABLE vehicles (
    registration_number VARCHAR(20) PRIMARY KEY,
    make VARCHAR(50),
    model VARCHAR(50),
    color VARCHAR(30),
    vehicle_type VARCHAR(20), -- 'Car', 'Motorcycle', 'Electric Car', etc.
    first_seen TIMESTAMPTZ DEFAULT NOW(),
    last_seen TIMESTAMPTZ DEFAULT NOW()
);

-- ---
-- Context: Parking
-- Manages the core business logic of parking sessions
-- ---
CREATE TABLE parking_sessions (
    session_id SERIAL PRIMARY KEY,
    facility_id INT NOT NULL REFERENCES facilities(facility_id),
    -- NEW: Also store floor_id for easier grouping
    floor_id INT NOT NULL REFERENCES facility_floors(floor_id),
    slot_id INT NOT NULL REFERENCES parking_slots(slot_id),
    vehicle_reg_number VARCHAR(20) NOT NULL REFERENCES vehicles(registration_number),
    
    entry_time TIMESTAMPTZ NOT NULL, -- Synced from local client
    exit_time TIMESTAMPTZ, -- NULL if currently parked, updated on exit sync
    
    session_status VARCHAR(20) NOT NULL DEFAULT 'active',

    charge_percent INT DEFAULT 0,
    charging_status VARCHAR(20) DEFAULT 'idle' -- idle, charging, fault
);

-- ---
-- Context: Charging
-- This table is now simplified, as live status is on the parking_session.
-- This would be used for *historical* charging records.
-- ---
CREATE TABLE charging_sessions (
    charge_session_id SERIAL PRIMARY KEY,
    parking_session_id INT NOT NULL REFERENCES parking_sessions(session_id),
    
    start_time TIMESTAMPTZ NOT NULL, 
    end_time TIMESTAMPTZ, 
    
    energy_delivered_kwh DECIMAL(10, 3) DEFAULT 0,
    
    -- 'charging', 'idle', 'fault', 'completed'
    session_status VARCHAR(20) NOT NULL DEFAULT 'charging' 
);

-- ---
-- Context: Billing
-- Manages tariffs and invoices
-- ---
CREATE TABLE tariffs (
    tariff_id SERIAL PRIMARY KEY,
    facility_id INT NOT NULL REFERENCES facilities(facility_id),
    rate_type VARCHAR(20) NOT NULL CHECK (rate_type IN ('parking_hourly', 'charging_kwh')),
    rate_amount_usd DECIMAL(10, 2) NOT NULL
);

CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    parking_session_id INT NOT NULL REFERENCES parking_sessions(session_id),
    charge_session_id INT REFERENCES charging_sessions(charge_session_id), -- Can be NULL
    
    total_amount_usd DECIMAL(10, 2) NOT NULL,
    issued_at TIMESTAMPTZ DEFAULT NOW(),
    paid_at TIMESTAMPTZ
);

-- Add some indexes for faster lookups
CREATE INDEX idx_sessions_on_facility ON parking_sessions(facility_id);
CREATE INDEX idx_sessions_on_floor ON parking_sessions(floor_id);
CREATE INDEX idx_sessions_on_vehicle ON parking_sessions(vehicle_reg_number);
CREATE INDEX idx_sessions_on_status ON parking_sessions(session_status);