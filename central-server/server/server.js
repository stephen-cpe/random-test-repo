// server/server.js
const express = require('express');
const cors = require('cors');
const db = require('./db');

const app = express();
app.use(cors());
app.use(express.json());

const PORT = process.env.PORT || 4000;

// ---
// API FOR FACILITY MANAGEMENT (for React App)
// ---

// GET all facilities
app.get('/api/facilities', async (req, res) => {
  try {
    const sql = `SELECT * FROM facilities ORDER BY name;`;
    const { rows } = await db.query(sql);
    res.json(rows);
  } catch (err) {
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// POST a new facility
app.post('/api/facilities', async (req, res) => {
  const { name, location } = req.body;
  if (!name || !location) {
    return res.status(400).json({ msg: 'Name and Location are required' });
  }
  try {
    const sql = 'INSERT INTO facilities (name, location) VALUES ($1, $2) RETURNING *';
    const { rows } = await db.query(sql, [name, location]);
    res.status(201).json(rows[0]);
  } catch (err) {
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// PUT (Edit) a facility
app.put('/api/facilities/:id', async (req, res) => {
  const { id } = req.params;
  const { name, location } = req.body;
  if (!name || !location) {
    return res.status(400).json({ msg: 'Name and Location are required' });
  }
  try {
    const sql = 'UPDATE facilities SET name = $1, location = $2 WHERE facility_id = $3 RETURNING *';
    const { rows } = await db.query(sql, [name, location, id]);
    if (rows.length === 0) {
      return res.status(404).json({ msg: 'Facility not found' });
    }
    res.json(rows[0]);
  } catch (err) {
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// DELETE a facility
app.delete('/api/facilities/:id', async (req, res) => {
  const { id } = req.params;
  try {
    // ON DELETE CASCADE will handle deleting floors and slots
    const sql = 'DELETE FROM facilities WHERE facility_id = $1 RETURNING *';
    const { rows } = await db.query(sql, [id]);
    if (rows.length === 0) {
      return res.status(404).json({ msg: 'Facility not found' });
    }
    res.json({ msg: 'Facility deleted' });
  } catch (err) {
    console.error(err.message);
    // Check for foreign key constraint (active sessions)
    if (err.code === '23503') {
        return res.status(409).json({ msg: 'Cannot delete facility: Active parking sessions exist.' });
    }
    res.status(500).send('Server Error');
  }
});

// ---
// API FOR FLOOR MANAGEMENT (for React App)
// ---

// GET all floors for a specific facility
app.get('/api/facilities/:id/floors', async (req, res) => {
  const { id } = req.params;
  try {
    const sql = 'SELECT * FROM facility_floors WHERE facility_id = $1 ORDER BY floor_level';
    const { rows } = await db.query(sql, [id]);
    res.json(rows);
  } catch (err) {
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// POST a new floor to a facility
app.post('/api/facilities/:id/floors', async (req, res) => {
  const { id: facilityId } = req.params;
  const { floor_level, regular_capacity, ev_capacity } = req.body;
  if (!floor_level || regular_capacity < 0 || ev_capacity < 0) {
    return res.status(400).json({ msg: 'Invalid input' });
  }

  const client = await db.query('BEGIN');
  try {
    // 1. Create the floor
    const floorSql =
      'INSERT INTO facility_floors (facility_id, floor_level, regular_capacity, ev_capacity) VALUES ($1, $2, $3, $4) RETURNING *';
    const { rows } = await db.query(floorSql, [facilityId, floor_level, regular_capacity, ev_capacity]);
    const floor = rows[0];

    // 2. Create its parking slots
    const slotSql =
      'INSERT INTO parking_slots (floor_id, facility_id, local_slot_id, slot_type) VALUES ($1, $2, $3, $4)';
    
    for (let i = 1; i <= regular_capacity; i++) {
      await db.query(slotSql, [floor.floor_id, facilityId, i, 'regular']);
    }
    for (let i = 1; i <= ev_capacity; i++) {
      await db.query(slotSql, [floor.floor_id, facilityId, i, 'ev']);
    }

    await db.query('COMMIT');
    res.status(201).json(floor);
  } catch (err) {
    await db.query('ROLLBACK');
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// PUT (Edit) a floor
app.put('/api/floors/:floor_id', async (req, res) => {
    const { floor_id } = req.params;
    const { floor_level } = req.body; // Only allowing floor_level rename
    // Note: Editing capacity is complex (must check active slots) and is omitted
    if (!floor_level) {
        return res.status(400).json({ msg: 'Floor Level is required' });
    }
    try {
        const sql = 'UPDATE facility_floors SET floor_level = $1 WHERE floor_id = $2 RETURNING *';
        const { rows } = await db.query(sql, [floor_level, floor_id]);
        if (rows.length === 0) {
            return res.status(404).json({ msg: 'Floor not found' });
        }
        res.json(rows[0]);
    } catch (err) {
        console.error(err.message);
        res.status(500).send('Server Error');
    }
});

// DELETE a floor
app.delete('/api/floors/:floor_id', async (req, res) => {
    const { floor_id } = req.params;
    try {
        // ON DELETE CASCADE will handle deleting slots
        const sql = 'DELETE FROM facility_floors WHERE floor_id = $1 RETURNING *';
        const { rows } = await db.query(sql, [floor_id]);
        if (rows.length === 0) {
            return res.status(404).json({ msg: 'Floor not found' });
        }
        res.json({ msg: 'Floor deleted' });
    } catch (err) {
        console.error(err.message);
        if (err.code === '23503') {
            return res.status(409).json({ msg: 'Cannot delete floor: Active parking sessions exist.' });
        }
        res.status(500).send('Server Error');
    }
});


// ---
// API FOR MONITORING (for React App)
// ---

// GET real-time occupancy (now per floor)
app.get('/api/dashboard/occupancy', async (req, res) => {
  try {
    const sql = `
        SELECT 
            f.facility_id,
            f.name,
            f.location,
            fl.floor_id,
            fl.floor_level,
            fl.regular_capacity AS total_regular_slots,
            fl.ev_capacity AS total_ev_slots,
            (SELECT COUNT(*) FROM parking_sessions 
             WHERE floor_id = fl.floor_id AND session_status = 'active' AND slot_id IN 
             (SELECT slot_id FROM parking_slots WHERE slot_type = 'regular')) AS occupied_regular_slots,
            (SELECT COUNT(*) FROM parking_sessions 
             WHERE floor_id = fl.floor_id AND session_status = 'active' AND slot_id IN 
             (SELECT slot_id FROM parking_slots WHERE slot_type = 'ev')) AS occupied_ev_slots
        FROM facilities f
        JOIN facility_floors fl ON f.facility_id = fl.facility_id
        ORDER BY f.name, fl.floor_level;
    `;
    const { rows } = await db.query(sql);
    res.json(rows);
  } catch (err) {
    console.error(err.message);
    res.status(500).send('Server Error');
  }
});

// GET active parking sessions for a specific *floor*
app.get('/api/floors/:id/sessions', async (req, res) => {
    try {
        const { id: floor_id } = req.params;
        const sql = `
            SELECT 
                ps.session_id, ps.entry_time, ps.vehicle_reg_number,
                ps.charge_percent, ps.charging_status,
                s.local_slot_id, s.slot_type,
                v.make, v.model, v.color
            FROM parking_sessions ps
            JOIN parking_slots s ON ps.slot_id = s.slot_id
            JOIN vehicles v ON ps.vehicle_reg_number = v.registration_number
            WHERE ps.floor_id = $1 AND ps.session_status = 'active'
            ORDER BY s.slot_type, s.local_slot_id;
        `;
        const { rows } = await db.query(sql, [floor_id]);
        res.json(rows);
    } catch (err) {
        console.error(err.message);
        res.status(500).send('Server Error');
    }
});

// ---
// API FOR LOCAL CLIENT SYNC (for Python App)
// ---

// NEW: GET all manageable floors for the local client
app.get('/api/sync/floors', async (req, res) => {
    try {
        const sql = `
            SELECT 
                f.facility_id, 
                f.name AS facility_name, 
                f.location AS facility_location,
                fl.floor_id,
                fl.floor_level,
                fl.regular_capacity,
                fl.ev_capacity
            FROM facilities f
            JOIN facility_floors fl ON f.facility_id = fl.facility_id
            ORDER BY f.name, fl.floor_level;
        `;
        const { rows } = await db.query(sql);
        res.json(rows);
    } catch (err) {
        console.error(err.message);
        res.status(500).send('Server Error');
    }
});


// POST /api/sync/session - Called by Python app on vehicle ENTRY
app.post('/api/sync/session', async (req, res) => {
  const { 
    facilityId, 
    floorId,  // <-- NEW
    localSlotId, 
    slotType, 
    regNum, 
    make, 
    model, 
    color, 
    vehicleType, 
    entryTime 
  } = req.body;

  if (!floorId) {
      return res.status(400).send('Missing floorId');
  }

  const client = await db.query('BEGIN');
  try {
    // 1. Find the central slot_id (now using floorId)
    const slotSql = 'SELECT slot_id FROM parking_slots WHERE floor_id = $1 AND local_slot_id = $2 AND slot_type = $3';
    const slotRes = await db.query(slotSql, [floorId, localSlotId, slotType]);
    if (slotRes.rows.length === 0) {
        await db.query('ROLLBACK');
        return res.status(404).send('Slot not found in central DB.');
    }
    const centralSlotId = slotRes.rows[0].slot_id;

    // 2. Upsert the vehicle
    const vehicleSql = `
      INSERT INTO vehicles (registration_number, make, model, color, vehicle_type, last_seen)
      VALUES ($1, $2, $3, $4, $5, $6)
      ON CONFLICT (registration_number) DO UPDATE
      SET make = $2, model = $3, color = $4, vehicle_type = $5, last_seen = $6;
    `;
    await db.query(vehicleSql, [regNum, make, model, color, vehicleType, entryTime]);

    // 3. Create the new parking session
    const initialChargePercent = (slotType === 'ev') ? (req.body.chargePercent || 0) : 0;
    const initialChargeStatus = (slotType === 'ev') ? (req.body.chargingStatus || 'idle') : 'idle';
    
    const sessionSql = `
      INSERT INTO parking_sessions (
        facility_id, floor_id, slot_id, vehicle_reg_number, entry_time, session_status, 
        charge_percent, charging_status
      )
      VALUES ($1, $2, $3, $4, $5, 'active', $6, $7)
      RETURNING session_id;
    `;
    const sessionRes = await db.query(sessionSql, [
        facilityId, floorId, centralSlotId, regNum, entryTime, 
        initialChargePercent, initialChargeStatus
    ]);

    await db.query('COMMIT');
    res.status(201).json({ central_session_id: sessionRes.rows[0].session_id });
  
  } catch (err) {
    await db.query('ROLLBACK');
    console.error(err.message);
    res.status(500).send('Sync Error');
  }
});

// PUT /api/sync/session/:id - (Unchanged) Called by Python app on vehicle EXIT
app.put('/api/sync/session/:id', async (req, res) => {
    const { id } = req.params; // This ID is the central_session_id
    const { exitTime } = req.body;
    try {
        const sql = "UPDATE parking_sessions SET exit_time = $1, session_status = 'completed' WHERE session_id = $2 RETURNING *";
        const { rows } = await db.query(sql, [exitTime, id]);
        if(rows.length === 0) {
            return res.status(404).send('Session not found');
        }
        res.json(rows[0]);
    } catch (err) {
        console.error(err.message);
        res.status(500).send('Sync Error');
    }
});

// PUT /api/sync/charging/:reg_num - (Unchanged) Called by Python charging app
app.put('/api/sync/charging/:reg_num', async (req, res) => {
    const { reg_num } = req.params;
    const { status, percent } = req.body;
    if (status === undefined || percent === undefined) {
        return res.status(400).send('Missing status or percent');
    }
    try {
        const sql = `
            UPDATE parking_sessions
            SET charging_status = $1, charge_percent = $2
            WHERE vehicle_reg_number = $3 AND session_status = 'active'
            RETURNING session_id;
        `;
        const { rows } = await db.query(sql, [status, percent, reg_num]);
        if (rows.length === 0) {
            return res.status(404).send('No active session found for this vehicle.');
        }
        res.json({ success: true, session_id: rows[0].session_id });
    } catch (err) {
        console.error(err.message);
        res.status(500).send('Sync Error');
    }
});


app.listen(PORT, () => {
  console.log(`Central Server API running on http://localhost:${PORT}`);
});