# controllers/parking_controller.py
import re
import threading
import datetime
from typing import Optional, List, Dict, Any
try:
    import requests
except ImportError:
    print("Error: 'requests' library not found.")
    exit()

from models.vehicle import Vehicle
from models.parking import ParkingLot, ParkingSlot, EVSlot
from factories.vehicle_factory import RegularVehicleFactory, ElectricVehicleFactory
from strategies.search_strategy import (
    SearchStrategy, SearchByRegNum, SearchByColor, SearchByMake, SearchByModel
)
from adapters.display_adapter import DisplayAdapter
from adapters.persistence_adapter import PersistenceInterface

CENTRAL_SERVER_URL = "http://localhost:4000/api"

class ParkingController:
    def __init__(self, display: DisplayAdapter, persistence: PersistenceInterface):
        self.parking_lot: Optional[ParkingLot] = None
        self.display_adapter = display
        self.persistence_adapter = persistence
        
        self.reg_factory = RegularVehicleFactory()
        self.ev_factory = ElectricVehicleFactory()
        
        # --- NEW: State for Central Server (Floor-Aware) ---
        self.floors = {}  # Cache for: {"Facility - Floor": { data }}
        self.current_facility_id: Optional[int] = None
        self.current_floor_id: Optional[int] = None
        self.current_floor_level: Optional[str] = None
        self.offline_mode = False

    def _show_output(self, message: str):
        self.display_adapter.show_message(message)

    def _update_treeview_from_slots(self, slots: List[ParkingSlot]):
        vehicle_data = []
        for slot in sorted(slots, key=lambda s: (isinstance(s, EVSlot), s.slot_id)):
            v = slot.vehicle
            if not v: continue 
            
            if isinstance(slot, EVSlot):
                v_type = f"EV {v.getType()}"
                charge_pct = v.charge_percent
                charge_status = v.charging_status
                charge_info = f"{charge_pct}% ({charge_status})"
            else:
                v_type = v.getType()
                charge_info = "N/A"
            
            vehicle_data.append({
                "type": v_type,
                "slot_id": slot.slot_id,
                "level": slot.level, # This now comes from the floor-aware ParkingLot
                "reg_num": v.getRegNum(),
                "color": v.getColor(),
                "make": v.getMake(),
                "model": v.getModel(),
                "charge_info": charge_info
            })
        
        self.display_adapter.update_vehicle_list(vehicle_data)

    # --- NEW: Facility Loading and Selection ---

    def load_floors_from_central_server(self) -> (Optional[List[str]], Optional[str]):
        """
        Fetches the list of all manageable FLOORS from the central server.
        """
        if self.offline_mode:
             return None, "Application is in permanent offline mode."
        
        try:
            # --- FIX: Call new sync endpoint ---
            response = requests.get(f"{CENTRAL_SERVER_URL}/sync/floors", timeout=5)
            response.raise_for_status() 
            
            floor_data_list = response.json()
            self.floors.clear()
            floor_names = []
            
            for floor_data in floor_data_list:
                # Format as "<Facility Name> - Floor <Floor Level>"
                name = f"{floor_data['facility_name']} - Floor {floor_data['floor_level']}"
                self.floors[name] = {
                    "facility_id": int(floor_data['facility_id']),
                    "floor_id": int(floor_data['floor_id']),
                    "floor_level": str(floor_data['floor_level']),
                    "regular_capacity": int(floor_data['regular_capacity']),
                    "ev_capacity": int(floor_data['ev_capacity'])
                }
                floor_names.append(name)
                
            self.offline_mode = False
            return floor_names, None

        except requests.exceptions.ConnectionError:
            self.offline_mode = True 
            return None, "Connection to central server failed."
        except Exception as e:
            self.offline_mode = True
            return None, f"An error occurred: {e}"

    def select_floor_and_load_lot(self, floor_name: str):
        """
        Called when the user clicks 'Load Floor'.
        Loads the selected floor's data from the LOCAL database.
        """
        if not floor_name or floor_name not in self.floors:
            self._show_output("Error: Please select a valid floor from the list.")
            return
            
        floor_data = self.floors[floor_name]
        self.current_facility_id = floor_data["facility_id"]
        self.current_floor_id = floor_data["floor_id"]
        self.current_floor_level = floor_data["floor_level"]
        
        # Create/Update the local lot config to match the central server
        self.persistence_adapter.create_lot_config(
            self.current_floor_level,
            floor_data["regular_capacity"],
            floor_data["ev_capacity"]
        )

        # Load the parking lot for this specific floor and facility
        self.parking_lot = self.persistence_adapter.load_parking_lot(
            self.current_floor_level, 
            self.current_facility_id
        )
         
        if self.parking_lot:
            self._show_output(f"Successfully loaded: {floor_name}")
            self.show_status()
        else:
            self.parking_lot = None
            self.current_facility_id = None
            self.current_floor_id = None
            self.current_floor_level = None
            self._show_output(f"Error: Could not load local parking lot data for floor {self.current_floor_level}.")
            self._update_treeview_from_slots([]) # Clear display

    # --- MODIFIED: park_car ---

    def park_car(self, regnum, make, model, color, is_ev, is_motorcycle):
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_id:
            self._show_output("Error: Please load a floor first.")
            return
        # ... (rest of validation is unchanged) ...
        if not all([regnum.strip(), make.strip(), model.strip(), color.strip()]):
            self._show_output("Error: All vehicle fields must be filled.")
            return
        regnum = regnum.strip().upper()
        if not re.match(r'^[A-Z0-9-]{4,10}$', regnum):
            self._show_output("Error: Invalid registration number (4-10 uppercase letters/numbers/hyphens only).")
            return

        try:
            # Check for duplicate regnum *within this facility*
            # Note: This requires the adapter method to be facility-wide
            if self.persistence_adapter.find_ev_by_regnum(regnum, self.current_facility_id):
                 self._show_output(f"Error: EV with registration {regnum} already parked in this facility.")
                 return
            # This check is imperfect as it doesn't check for non-EVs.
            # A dedicated `find_vehicle_by_regnum` adapter method would be better.
            # For now, we rely on the DB constraint.

            factory = self.ev_factory if is_ev else self.reg_factory
            v_type = "motorcycle" if is_motorcycle else "car"
            vehicle = factory.create_vehicle(v_type, regnum, make, model, color)
            
            parked_slot = self.parking_lot.park_vehicle(vehicle)
            
            if parked_slot is None:
                self._show_output("Sorry, parking lot is full for that vehicle type.")
            else:
                if self.persistence_adapter.save_vehicle_parking(parked_slot, vehicle, self.current_facility_id):
                    v_type_str = "EV" if is_ev else "Regular"
                    self._show_output(f"Allocated {v_type_str} slot number: {parked_slot.slot_id} on Floor {self.current_floor_level}")
                    self.show_status()
                    
                    if not self.offline_mode:
                        threading.Thread(
                            target=self._sync_park_session,
                            args=(parked_slot, vehicle),
                            daemon=True
                        ).start()
                else:
                    self._show_output(f"Error: Vehicle parked in memory, but FAILED to save to local database.")
                    self.parking_lot.leave_vehicle(parked_slot.slot_id, is_ev)

        except Exception as e:
            self._show_output(f"Error parking vehicle: {e}")

    # --- MODIFIED: remove_car ---

    def remove_car(self, slot_id_str, is_ev):
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_level:
            self._show_output("Error: Please load a floor first.")
            return

        try:
            slot_id = int(slot_id_str)
            if slot_id < 1:
                self._show_output("Error: Slot ID must be a positive integer.")
                return
            
            # --- FIX: Pass level to persistence method ---
            db_session = self.persistence_adapter.get_session_by_slot(
                slot_id, 
                is_ev, 
                self.current_floor_level,
                self.current_facility_id
            )
            central_session_id = None
            if db_session:
                central_session_id = db_session.get('central_session_id')

            vehicle = self.parking_lot.leave_vehicle(slot_id, is_ev)
            
            if vehicle:
                # --- FIX: Pass level to persistence method ---
                if self.persistence_adapter.remove_vehicle_parking(
                    slot_id, is_ev, self.current_floor_level, self.current_facility_id
                ):
                    self._show_output(f"Slot {slot_id} ({vehicle.getRegNum()}) on Floor {self.current_floor_level} is now free.")
                    self.show_status()

                    if central_session_id and not self.offline_mode:
                        exit_time = datetime.datetime.now().isoformat()
                        threading.Thread(
                            target=self._sync_remove_session,
                            args=(central_session_id, exit_time),
                            daemon=True
                        ).start()
                    elif not self.offline_mode:
                        self._show_output(f"Warning: Could not sync removal for slot {slot_id}. No central_session_id found.")
                else:
                    self._show_output(f"Error: Vehicle removed from memory, but FAILED to remove from local database.")
            else:
                self._show_output(f"Error: Slot {slot_id} is already empty or does not exist.")
        except ValueError:
            self._show_output("Error: Slot ID must be an integer.")
        except Exception as e:
            self._show_output(f"Error removing vehicle: {e}")

    # --- NEW: Background Sync Methods ---

    def _sync_park_session(self, slot: ParkingSlot, vehicle: Vehicle):
        try:
            payload = {
                "facilityId": self.current_facility_id,
                "floorId": self.current_floor_id, # --- NEW ---
                "localSlotId": slot.slot_id,
                "slotType": "ev" if isinstance(slot, EVSlot) else "regular",
                "regNum": vehicle.getRegNum(),
                "make": vehicle.getMake(),
                "model": vehicle.getModel(),
                "color": vehicle.getColor(),
                "vehicleType": vehicle.getType(),
                "entryTime": datetime.datetime.now().isoformat()
            }
            
            response = requests.post(f"{CENTRAL_SERVER_URL}/sync/session", json=payload, timeout=10)
            response.raise_for_status()
            
            central_session_id = response.json().get('central_session_id')
            
            if central_session_id:
                # --- FIX: Pass facility_id ---
                self.persistence_adapter.update_central_id(
                    vehicle.getRegNum(), 
                    central_session_id, 
                    self.current_facility_id
                )
                print(f"Successfully synced new session {central_session_id} for {vehicle.getRegNum()}")
        
        except requests.exceptions.RequestException as e:
            print(f"Warning: Failed to sync new session for {vehicle.getRegNum()}: {e}")
        except Exception as e:
            print(f"Warning: An unexpected error occurred during sync: {e}")

    def _sync_remove_session(self, central_session_id: int, exit_time_iso: str):
        # ... (This method is unchanged) ...
        try:
            payload = {"exitTime": exit_time_iso}
            url = f"{CENTRAL_SERVER_URL}/sync/session/{central_session_id}"
            response = requests.put(url, json=payload, timeout=10)
            response.raise_for_status()
            print(f"Successfully synced exit for session {central_session_id}")
        except requests.exceptions.RequestException as e:
            print(f"Warning: Failed to sync exit for session {central_session_id}: {e}")
        except Exception as e:
            print(f"Warning: An unexpected error occurred during exit sync: {e}")


    # --- MODIFIED: show_status ---

    def show_status(self):
        """Reloads the lot from the DB and displays it."""
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_level:
            self._show_output("Error: Please load a floor first.")
            return

        # --- FIX: Load using the correct level ---
        self.parking_lot = self.persistence_adapter.load_parking_lot(
            self.current_floor_level, self.current_facility_id
        )
        if not self.parking_lot:
            self._show_output(f"Error: Could not reload local data.")
            return

        all_slots = self.parking_lot.get_all_occupied_slots()
        self._update_treeview_from_slots(all_slots)
        
        regular_count = sum(1 for s in all_slots if not isinstance(s, EVSlot))
        ev_count = sum(1 for s in all_slots if isinstance(s, EVSlot))
        
        self._show_output(f"--- Status Refreshed (Local DB) for Floor {self.current_floor_level} ---")
        self._show_output(f"Regular vehicles: {regular_count}/{len(self.parking_lot.slots)}")
        self._show_output(f"EV vehicles: {ev_count}/{len(self.parking_lot.ev_slots)}")
        self.display_adapter.set_status_frame_text(
            f"Status for Floor {self.current_floor_level} (Double-click to edit)"
        )

    # --- MODIFIED: edit_vehicle ---

    def edit_vehicle(self, slot_id, new_regnum, new_make, new_model, new_color, is_ev):
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_level:
            self._show_output("Error: Please load a floor first.")
            return False
            
        try:
            slot_id_int = int(slot_id)
            # ... (validation is unchanged) ...
            new_regnum = new_regnum.strip().upper()
            if not re.match(r'^[A-Z0-9-]{4,10}$', new_regnum):
                self._show_output("Error: Invalid registration number.")
                return False

            if self.parking_lot.edit_vehicle_details(slot_id_int, is_ev, new_regnum, new_make, new_model, new_color):
                # --- FIX: Pass level to persistence method ---
                if self.persistence_adapter.edit_vehicle_details(
                    slot_id_int, is_ev, new_regnum, 
                    new_make, new_model, new_color, 
                    self.current_floor_level,
                    self.current_facility_id
                ):
                    self._show_output(f"Successfully updated vehicle in slot {slot_id} (Local DB).")
                    self.show_status()
                    return True
                else:
                    self._show_output(f"Error: Updated in memory, but FAILED to save to local database.")
                    return False
            else:
                self._show_output(f"Failed to find vehicle in slot {slot_id} to edit.")
                return False
        except ValueError:
            self._show_output("Error: Invalid slot ID.")
            return False
        except Exception as e:
            self._show_output(f"Error editing vehicle: {e}")
            return False

    # --- MODIFIED: show_charge_status ---

    def show_charge_status(self):
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_level:
            self._show_output("Error: Please load a floor first.")
            return

        self._show_output(f"--- EV Charge Status (Floor {self.current_floor_level}) ---")
        self._show_output("Slot\tFloor\tReg No.\t\tCharge %\tStatus")
        
        # --- FIX: Load using the correct level ---
        self.parking_lot = self.persistence_adapter.load_parking_lot(
            self.current_floor_level, self.current_facility_id
        )
        ev_slots = self.parking_lot.get_all_ev_slots()
        
        if not ev_slots:
            self._show_output("No EVs are currently parked on this floor.")
            return

        for slot in ev_slots:
            # ... (rest of method is unchanged) ...
            v = slot.vehicle
            if not v: continue
            status = v.get_charge_status()
            state = slot.get_slot_state()
            self._show_output(
                f"{slot.slot_id}\t{slot.level}\t{v.getRegNum()}\t\t{status['level']}%\t\t{state}"
            )

    # --- MODIFIED: find_slots_by ---
    
    def find_slots_by(self, search_type: str, query: str):
        if not self.parking_lot or not self.current_facility_id or not self.current_floor_level:
            self._show_output("Error: Please load a floor first.")
            return
        # ... (rest of method is unchanged) ...
        if not query:
            self.show_status() 
            return
        strategy_map = {
            "RegNum": SearchByRegNum(),
            "Color": SearchByColor(),
            "Make": SearchByMake(),
            "Model": SearchByModel()
        }
        strategy = strategy_map.get(search_type)
        if not strategy:
            self._show_output(f"Error: Unknown search type {search_type}")
            return
        results = self.parking_lot.find_slots(strategy, query)
        if not results:
            self._show_output(f"No vehicles found with {search_type} = '{query.lower()}'.")
            self.show_status()
        else:
            self._show_output(f"Found {len(results)} vehicle(s) with {search_type} = '{query.lower()}'.")
            self.display_adapter.set_status_frame_text(f"Search Results for {search_type} '{query}'")
            self._update_treeview_from_slots(results)