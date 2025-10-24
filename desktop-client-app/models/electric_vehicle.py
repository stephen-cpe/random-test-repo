# models/electric_vehicle.py
# Defines Electric Vehicle types. (Modified)
# Now acts as a simple data container; state is managed externally.

from .vehicle import Car, Motorcycle

class ElectricVehicle:
    """
    A Mixin class to add electric capabilities.
    State (charge_percent, charging_status) is now loaded
    from the database upon creation.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs) 
        # These are now just in-memory representations of DB state.
        self.charge_percent = 0
        self.charging_status = "idle" # States: idle, charging, fault

    def get_charge_status(self):
        """Returns the current charge level and status."""
        return {
            "level": self.charge_percent,
            "status": self.charging_status
        }
    
    # Note: set_charge_level, start_charge, and stop_charge are removed.
    # This logic is now handled by the charging_station_app
    # writing directly to the database via the persistence adapter.
    # The main app will see these changes on refresh.

class ElectricCar(ElectricVehicle, Car):
    """An Electric Car. Inherits from ElectricVehicle and Car."""
    def __init__(self, regnum, make, model, color):
        super().__init__(regnum, make, model, color)
    def getType(self):
        return "Electric Car"

class ElectricBike(ElectricVehicle, Motorcycle):
    """An Electric Bike. Inherits from ElectricVehicle and Motorcycle."""
    def __init__(self, regnum, make, model, color):
        super().__init__(regnum, make, model, color)
    def getType(self):
        # Fixes the confusing "Motorcycle" return value
        return "Electric Motorcycle"