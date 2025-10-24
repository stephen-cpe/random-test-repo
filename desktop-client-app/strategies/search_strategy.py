# strategies/search_strategy.py
# Implements the Strategy pattern for vehicle searches.

from abc import ABC, abstractmethod
from typing import List
from models.parking import ParkingSlot

class SearchStrategy(ABC):
    """The Abstract Strategy interface for searching."""
    
    @abstractmethod
    def search(self, slots: List[ParkingSlot], query: str) -> List[ParkingSlot]:
        pass

class SearchByRegNum(SearchStrategy):
    """Concrete Strategy to search by registration number."""
    
    def search(self, slots: List[ParkingSlot], query: str) -> List[ParkingSlot]:
        query = query.upper()  # Normalize query
        results = []
        for slot in slots:
            if slot.is_occupied() and slot.vehicle.getRegNum().upper() == query:
                results.append(slot)
        return results

class SearchByColor(SearchStrategy):
    """Concrete Strategy to search by color."""
    
    def search(self, slots: List[ParkingSlot], query: str) -> List[ParkingSlot]:
        results = []
        for slot in slots:
            if slot.is_occupied() and slot.vehicle.getColor() == query:
                results.append(slot)
        return results

class SearchByMake(SearchStrategy):
    """Concrete Strategy to search by make."""
    
    def search(self, slots: List[ParkingSlot], query: str) -> List[ParkingSlot]:
        results = []
        for slot in slots:
            if slot.is_occupied() and slot.vehicle.getMake() == query:
                results.append(slot)
        return results

class SearchByModel(SearchStrategy):
    """Concrete Strategy to search by model."""
    
    def search(self, slots: List[ParkingSlot], query: str) -> List[ParkingSlot]:
        results = []
        for slot in slots:
            if slot.is_occupied() and slot.vehicle.getModel() == query:
                results.append(slot)
        return results