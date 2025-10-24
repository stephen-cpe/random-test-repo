// server/db.js
const { Pool } = require('pg');

// Configure your PostgreSQL connection details
// -----------------------------------------------------------------
// !! IMPORTANT !!
// Update these values to match your PostgreSQL server setup.
// These errors happen if these values are incorrect.
// -----------------------------------------------------------------
const pool = new Pool({
  user: 'parking_lot_manager',   // The user you created in Postgres
  host: 'localhost',           // Keep as 'localhost'
  database: 'easypark_central_db', // The database you created
  password: 'verystrongpassword', // The password you set for the user
  port: 5432,                  // Default Postgres port
});

module.exports = {
  query: (text, params) => pool.query(text, params),
};
