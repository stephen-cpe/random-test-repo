// client/src/components/Dashboard.js
import React, { useState, useEffect } from 'react';
import axios from 'axios';

function Dashboard() {
  const [facilities, setFacilities] = useState({}); // { facility_id: { name, location, floors: [] } }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [selectedFloorId, setSelectedFloorId] = useState(null);
  const [selectedFloorName, setSelectedFloorName] = useState('');
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [detailsError, setDetailsError] = useState(null);
  const [vehicleDetails, setVehicleDetails] = useState([]);

  const formatOccupancyData = (data) => {
    const grouped = {};
    data.forEach((floor) => {
      if (!grouped[floor.facility_id]) {
        grouped[floor.facility_id] = {
          name: floor.name,
          location: floor.location,
          floors: [],
        };
      }
      grouped[floor.facility_id].floors.push(floor);
    });
    return grouped;
  };

  const fetchOccupancy = async () => {
    try {
      setLoading(true);
      const res = await axios.get(`/api/dashboard/occupancy`);
      setFacilities(formatOccupancyData(res.data));
      setError(null);
    } catch (err) {
      setError('Failed to fetch dashboard data.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchFloorDetails = async (floorId, floorName) => {
    if (selectedFloorId === floorId) {
      setSelectedFloorId(null);
      setSelectedFloorName('');
      setVehicleDetails([]);
      return;
    }

    setSelectedFloorId(floorId);
    setSelectedFloorName(floorName);
    setVehicleDetails([]);
    setLoadingDetails(true);
    setDetailsError(null);
    try {
      const res = await axios.get(`/api/floors/${floorId}/sessions`);
      setVehicleDetails(res.data);
    } catch (err) {
      setDetailsError(`Failed to fetch details for ${floorName}.`);
      console.error(err);
    } finally {
      setLoadingDetails(false);
    }
  };

  useEffect(() => {
    fetchOccupancy();
    const interval = setInterval(fetchOccupancy, 30000);
    return () => clearInterval(interval);
  }, []);

  if (loading) return <p>Loading dashboard...</p>;
  if (error) return <p style={{ color: 'red' }}>{error}</p>;

  return (
    <div className="dashboard">
      <h2>Live Facility Dashboard</h2>
      <button onClick={fetchOccupancy} disabled={loading}>
        Refresh Now
      </button>
      {Object.keys(facilities).length === 0 ? (
        <p>No facilities found.</p>
      ) : (
        Object.values(facilities).map((facility) => (
          <div key={facility.name} className="facility-group" style={{ marginBottom: '20px' }}>
            <h3>
              {facility.name} - {facility.location}
            </h3>
            <table className="dashboard-table">
              <thead>
                <tr>
                  <th>Floor Level</th>
                  <th>Regular Slots (Occupied / Total)</th>
                  <th>EV Slots (Occupied / Total)</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {facility.floors.length === 0 ? (
                  <tr>
                    <td colSpan="4">No floors configured for this facility.</td>
                  </tr>
                ) : (
                  facility.floors.map((floor) => (
                    <tr key={floor.floor_id}>
                      <td>{floor.floor_level}</td>
                      <td>
                        {floor.occupied_regular_slots} / {floor.total_regular_slots}
                      </td>
                      <td>
                        {floor.occupied_ev_slots} / {floor.total_ev_slots}
                      </td>
                      <td>
                        <button
                          onClick={() =>
                            fetchFloorDetails(floor.floor_id, `${facility.name} - ${floor.floor_level}`)
                          }
                        >
                          {selectedFloorId === floor.floor_id ? 'Hide' : 'View'}
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        ))
      )}

      {/* Details View Section */}
      {selectedFloorId && (
        <div className="facility-details">
          <h3>
            Live Status: {selectedFloorName || '...'}
          </h3>
          {loadingDetails && <p>Loading vehicle details...</p>}
          {detailsError && <p style={{ color: 'red' }}>{detailsError}</p>}
          {!loadingDetails && !detailsError && vehicleDetails.length === 0 && (
            <p>This floor is currently empty.</p>
          )}
          {vehicleDetails.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Slot Type</th>
                  <th>Slot #</th>
                  <th>Reg Number</th>
                  <th>Make</th>
                  <th>Model</th>
                  <th>Entry Time</th>
                  <th>Charge %</th>
                  <th>Charge Status</th>
                </tr>
              </thead>
              <tbody>
                {vehicleDetails.map((v) => (
                  <tr key={v.session_id}>
                    <td>{v.slot_type}</td>
                    <td>{v.local_slot_id}</td>
                    <td>{v.vehicle_reg_number}</td>
                    <td>{v.make}</td>
                    <td>{v.model}</td>
                    <td>{new Date(v.entry_time).toLocaleString()}</td>
                    <td>{v.slot_type === 'ev' ? `${v.charge_percent}%` : 'N/A'}</td>
                    <td>{v.slot_type === 'ev' ? v.charging_status : 'N/A'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

export default Dashboard;