# models/parking.py
# Defines the core parking domain: ParkingLot, ParkingSlot. (Modified)
# This is the in-memory representation, rehydrated from the DB.

from .electric_vehicle import ElectricVehicle
from .vehicle import Vehicle
from typing import Optional, List, Union

class ParkingSlot:
    """Represents a single parking slot."""
    def __init__(self, slot_id: int, level: int):
        self.slot_id = slot_id  # 1-based identifier
        self.level = level
        self.vehicle: Optional[Vehicle] = None

    def is_occupied(self) -> bool:
        return self.vehicle is not None

    def park_vehicle(self, vehicle: Vehicle) -> bool:
        if not self.is_occupied():
            self.vehicle = vehicle
            return True
        return False

    def remove_vehicle(self) -> Optional[Vehicle]:
        if self.is_occupied():
            v = self.vehicle
            self.vehicle = None
            return v
        return None

class EVSlot(ParkingSlot):
    """A ParkingSlot with a charger."""
    def __init__(self, slot_id: int, level: int):
        super().__init__(slot_id, level)
        # The 'charger' hardware logic is now simulated
        # by the external charging_station_app.

    def get_slot_state(self) -> str:
        """
        Reports if occupied but not charging, based on in-memory state.
        """
        if not self.is_occupied():
            return "Empty"
        
        if isinstance(self.vehicle, ElectricVehicle):
            status = self.vehicle.charging_status
            if status == 'charging':
                return "Occupied - Charging"
            else:
                return f"Occupied - {status.capitalize()}"
        
        # This case should not happen if logic is correct
        return "Occupied - N/A"


class ParkingLot:
    """
    The Aggregate Root for the Parking domain.
    This class now represents the in-memory state,
    loaded from the persistence layer.
    """
    def __init__(self, level: int, capacity: int, ev_capacity: int):
        self.level = level
        self.slots: List[ParkingSlot] = [
            ParkingSlot(slot_id=i + 1, level=level) for i in range(capacity)
        ]
        self.ev_slots: List[EVSlot] = [
            EVSlot(slot_id=i + 1, level=level) for i in range(ev_capacity)
        ]

    def _find_empty_slot(self, slot_list: List[ParkingSlot]) -> Optional[ParkingSlot]:
        for slot in slot_list:
            if not slot.is_occupied():
                return slot
        return None

    def park_vehicle(self, vehicle: Vehicle) -> Optional[ParkingSlot]:
        """
        Parks a vehicle in the correct in-memory slot type.
        Returns the slot object if successful, else None.
        """
        slot_to_park = None
        if isinstance(vehicle, ElectricVehicle):
            slot_to_park = self._find_empty_slot(self.ev_slots)
            if slot_to_park and not isinstance(slot_to_park, EVSlot):
                raise ValueError("EV vehicle assigned to non-EV slot")  # Explicit check
        else:
            slot_to_park = self._find_empty_slot(self.slots)
            if slot_to_park and isinstance(slot_to_park, EVSlot):
                raise ValueError("Non-EV vehicle assigned to EV slot")  # Prevent misuse

        if slot_to_park and slot_to_park.park_vehicle(vehicle):
            return slot_to_park  # Return the slot object
        
        return None  # Indicates parking lot is full

    def leave_vehicle(self, slot_id: int, is_ev: bool) -> Optional[Vehicle]:
        """Removes a vehicle from an in-memory slot."""
        slot_list = self.ev_slots if is_ev else self.slots
        
        for slot in slot_list:
            if slot.slot_id == slot_id:
                return slot.remove_vehicle()
        return None

    def edit_vehicle_details(self, slot_id: int, is_ev: bool, new_regnum: str, new_make: str, new_model: str, new_color: str) -> bool:
        """A functional edit method for the in-memory model."""
        slot_list = self.ev_slots if is_ev else self.slots
        for slot in slot_list:
            if slot.slot_id == slot_id and slot.is_occupied():
                slot.vehicle.regnum = new_regnum
                slot.vehicle.make = new_make
                slot.vehicle.model = new_model
                slot.vehicle.color = new_color
                return True
        return False

    def find_slots(self, strategy, query: str) -> List[ParkingSlot]:
        """
        Uses the Strategy pattern to find slots in-memory.
        """
        results = strategy.search(self.slots, query)
        results.extend(strategy.search(self.ev_slots, query))
        return sorted(results, key=lambda s: s.slot_id)

    def get_all_occupied_slots(self) -> List[ParkingSlot]:
        """Helper for status reports."""
        occupied = [s for s in self.slots if s.is_occupied()]
        occupied.extend([s for s in self.ev_slots if s.is_occupied()])
        return occupied

    def get_all_ev_slots(self) -> List[EVSlot]:
        """Helper for charge status reports."""
        return [s for s in self.ev_slots if s.is_occupied()]