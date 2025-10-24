# models/db_models.py
from sqlalchemy import create_engine, Column, Integer, String, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()

class ParkingLotConfig(Base):
    __tablename__ = 'parking_lot'
    
    lot_id = Column(Integer, primary_key=True)
    level = Column(String, nullable=False, unique=True) # Changed to String for "G", "P1"
    regular_capacity = Column(Integer, nullable=False)
    ev_capacity = Column(Integer, nullable=False)

class ParkedVehicle(Base):
    __tablename__ = 'parked_vehicles'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    facility_id = Column(Integer, nullable=False, index=True)
    reg_num = Column(String, nullable=False, index=True)
    slot_id = Column(Integer, nullable=False)
    is_ev = Column(Boolean, nullable=False)
    level = Column(String, nullable=False) # Changed to String
    make = Column(String, nullable=False)
    model = Column(String, nullable=False)
    color = Column(String, nullable=False)
    vehicle_type = Column(String, nullable=False)
    charge_percent = Column(Integer, default=0)
    charging_status = Column(String, default='idle')
    central_session_id = Column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint('facility_id', 'reg_num', name='uq_facility_reg_num'),
        
        # --- FIX: Unique constraint now includes 'level' ---
        UniqueConstraint('facility_id', 'level', 'slot_id', 'is_ev', name='uq_facility_level_slot_is_ev'),
    )

    @staticmethod
    def initialize_database(db_file):
        engine = create_engine(f'sqlite:///{db_file}')
        Base.metadata.create_all(engine)
        return engine