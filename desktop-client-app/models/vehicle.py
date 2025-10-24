# models/vehicle.py
# Defines the base vehicle types.

class Vehicle:
    """Base class for all vehicles."""
    def __init__(self, regnum, make, model, color):
        self.regnum = regnum
        self.make = make
        self.model = model
        self.color = color

    def getMake(self):
        return self.make

    def getModel(self):
        return self.model

    def getColor(self):
        return self.color

    def getRegNum(self):
        return self.regnum

    def getType(self):
        return "Vehicle"

class Car(Vehicle):
    """A standard car."""
    def __init__(self, regnum, make, model, color):
        super().__init__(regnum, make, model, color)

    def getType(self):
        return "Car"

class Motorcycle(Vehicle):
    """A standard motorcycle."""
    def __init__(self, regnum, make, model, color):
        super().__init__(regnum, make, model, color)

    def getType(self):
        return "Motorcycle"