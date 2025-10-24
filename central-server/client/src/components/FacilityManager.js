// client/src/components/FacilityManager.js
import React, { useState, useEffect } from 'react';
import axios from 'axios';

const API_URL = 'http://localhost:4000/api';

function FacilityManager() {
  const [facilities, setFacilities] = useState([]);
  const [error, setError] = useState(null);

  // Form state
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [isEditing, setIsEditing] = useState(null); // stores facility_id

  // Floor state
  const [selectedFacility, setSelectedFacility] = useState(null); // { id, name }
  const [floors, setFloors] = useState([]);
  const [floorLevel, setFloorLevel] = useState('');
  const [regularCapacity, setRegularCapacity] = useState(10);
  const [evCapacity, setEvCapacity] = useState(5);

  const fetchFacilities = async () => {
    try {
      const res = await axios.get(`${API_URL}/facilities`);
      setFacilities(res.data);
    } catch (err) {
      setError('Failed to load facilities.');
    }
  };

  useEffect(() => {
    fetchFacilities();
  }, []);

  const clearForm = () => {
    setName('');
    setLocation('');
    setIsEditing(null);
    setError(null);
  };

  const handleFacilitySubmit = async (e) => {
    e.preventDefault();
    if (!name || !location) {
      setError('Name and Location are required.');
      return;
    }
    try {
      if (isEditing) {
        // Update
        await axios.put(`${API_URL}/facilities/${isEditing}`, { name, location });
      } else {
        // Create
        await axios.post(`${API_URL}/facilities`, { name, location });
      }
      clearForm();
      fetchFacilities();
    } catch (err) {
      setError(err.response?.data?.msg || 'Failed to save facility.');
    }
  };

  const handleEditClick = (fac) => {
    setIsEditing(fac.facility_id);
    setName(fac.name);
    setLocation(fac.location);
  };

  const handleDeleteClick = async (fac) => {
    if (window.confirm(`Delete ${fac.name}? This deletes all its floors and slots.`)) {
      try {
        await axios.delete(`${API_URL}/facilities/${fac.facility_id}`);
        fetchFacilities();
        if (selectedFacility?.id === fac.facility_id) {
          setSelectedFacility(null);
          setFloors([]);
        }
      } catch (err) {
        setError(err.response?.data?.msg || 'Failed to delete facility.');
      }
    }
  };

  const fetchFloors = async (fac) => {
    setSelectedFacility({ id: fac.facility_id, name: fac.name });
    try {
      const res = await axios.get(`${API_URL}/facilities/${fac.facility_id}/floors`);
      setFloors(res.data);
    } catch (err) {
      setError('Failed to load floors.');
    }
  };

  const handleFloorSubmit = async (e) => {
    e.preventDefault();
    if (!floorLevel || regularCapacity < 0 || evCapacity < 0) {
      setError('Floor Level and valid capacities are required.');
      return;
    }
    try {
      const newFloor = {
        floor_level: floorLevel,
        regular_capacity: parseInt(regularCapacity, 10),
        ev_capacity: parseInt(evCapacity, 10),
      };
      await axios.post(`${API_URL}/facilities/${selectedFacility.id}/floors`, newFloor);
      setFloorLevel('');
      setRegularCapacity(10);
      setEvCapacity(5);
      setError(null);
      fetchFloors({ facility_id: selectedFacility.id, name: selectedFacility.name }); // Refresh
    } catch (err) {
      setError(err.response?.data?.msg || 'Failed to create floor.');
    }
  };

  const deleteFloor = async (floor) => {
     if (window.confirm(`Delete Floor ${floor.floor_level}? This deletes all its slots.`)) {
        try {
            await axios.delete(`${API_URL}/floors/${floor.floor_id}`);
            fetchFloors({ facility_id: selectedFacility.id, name: selectedFacility.name }); // Refresh
        } catch (err) {
            setError(err.response?.data?.msg || 'Failed to delete floor.');
        }
     }
  };

  return (
    <div className="facility-manager">
      <div className="facility-form">
        <h3>{isEditing ? 'Edit Facility' : 'Create New Facility'}</h3>
        <form onSubmit={handleFacilitySubmit}>
          <div>
            <label>Parking Lot Name: </label>
            <input type="text" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div>
            <label>Parking Lot Location: </label>
            <input type="text" value={location} onChange={(e) => setLocation(e.target.value)} required />
          </div>
          <button type="submit">{isEditing ? 'Save Changes' : 'Create Facility'}</button>
          {isEditing && <button type="button" onClick={clearForm}>Cancel Edit</button>}
          {error && <p style={{ color: 'red' }}>{error}</p>}
        </form>
      </div>

      <div className="facility-list">
        <h3>Existing Facilities</h3>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Location</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {facilities.map((fac) => (
              <tr key={fac.facility_id}>
                <td>{fac.name}</td>
                <td>{fac.location}</td>
                <td>
                  <button onClick={() => fetchFloors(fac)}>Manage Floors</button>
                  <button onClick={() => handleEditClick(fac)}>Edit</button>
                  <button onClick={() => handleDeleteClick(fac)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedFacility && (
        <div className="facility-list" style={{ marginTop: '20px' }}>
          <h3>Manage Floors for: {selectedFacility.name}</h3>
          <div className="facility-form">
            <form onSubmit={handleFloorSubmit}>
              <h4>Add New Floor</h4>
              <div>
                <label>Floor Level (e.g., "G", "1", "P2"): </label>
                <input type="text" value={floorLevel} onChange={(e) => setFloorLevel(e.target.value)} required />
              </div>
              <div>
                <label>Regular Slots:</label>
                <input type="number" value={regularCapacity} onChange={(e) => setRegularCapacity(e.target.value)} min="0" />
              </div>
              <div>
                <label>EV Slots:</label>
                <input type="number" value={evCapacity} onChange={(e) => setEvCapacity(e.target.value)} min="0" />
              </div>
              <button type="submit">Add Floor</button>
            </form>
          </div>
          <table>
            <thead>
              <tr>
                <th>Floor Level</th>
                <th>Regular Capacity</th>
                <th>EV Capacity</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {floors.map((floor) => (
                <tr key={floor.floor_id}>
                  <td>{floor.floor_level}</td>
                  <td>{floor.regular_capacity}</td>
                  <td>{floor.ev_capacity}</td>
                  <td>
                    <button onClick={() => deleteFloor(floor)}>Delete</button>
                    {/* Editing floor level/capacity is complex and omitted for now */}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default FacilityManager;