# factories/vehicle_factory.py
# Implements the Abstract Factory pattern for creating vehicles.

from abc import ABC, abstractmethod
from models.vehicle import Vehicle, Car, Motorcycle
from models.electric_vehicle import ElectricCar, ElectricBike
import random  # Added for random charge percent

class VehicleFactory(ABC):
    """The Abstract Factory interface."""
    
    @abstractmethod
    def create_vehicle(self, vehicle_type: str, regnum, make, model, color) -> Vehicle:
        pass

class RegularVehicleFactory(VehicleFactory):
    """Concrete Factory for regular vehicles."""
    
    def create_vehicle(self, vehicle_type: str, regnum, make, model, color) -> Vehicle:
        regnum = regnum.upper()  # Normalize to upper
        if vehicle_type == "car":
            return Car(regnum, make, model, color)
        elif vehicle_type == "motorcycle":
            return Motorcycle(regnum, make, model, color)
        else:
            raise ValueError(f"Unknown vehicle type: {vehicle_type}")

class ElectricVehicleFactory(VehicleFactory):
    """Concrete Factory for electric vehicles."""
    
    def create_vehicle(self, vehicle_type: str, regnum, make, model, color) -> Vehicle:
        regnum = regnum.upper()  # Normalize to upper
        if vehicle_type == "car":
            vehicle = ElectricCar(regnum, make, model, color)
        elif vehicle_type == "motorcycle":
            vehicle = ElectricBike(regnum, make, model, color)
        else:
            raise ValueError(f"Unknown vehicle type: {vehicle_type}")
        # Set random initial charge percent (1-99%)
        vehicle.charge_percent = random.randint(1, 99)
        return vehicle