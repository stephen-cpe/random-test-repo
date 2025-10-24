# adapters/persistence_adapter.py
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from sqlalchemy import create_engine, update, func
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.exc import SQLAlchemyError
from models.vehicle import Vehicle
from models.electric_vehicle import ElectricVehicle
from models.parking import ParkingLot, ParkingSlot
from factories.vehicle_factory import RegularVehicleFactory, ElectricVehicleFactory
try:
    from models.db_models import ParkedVehicle, ParkingLotConfig
except ImportError:
    print("ERROR: Could not import DB Models.")
    exit()


class PersistenceInterface(ABC):
    
    @abstractmethod
    def create_lot_config(self, level: str, regular_capacity: int, ev_capacity: int) -> bool:
        pass
        
    @abstractmethod
    def load_parking_lot(self, level: str, facility_id: int) -> Optional[ParkingLot]:
        pass

    @abstractmethod
    def save_vehicle_parking(self, slot: ParkingSlot, vehicle: Vehicle, facility_id: int) -> bool:
        pass

    # --- FIX: Added level ---
    @abstractmethod
    def remove_vehicle_parking(self, slot_id: int, is_ev: bool, level: str, facility_id: int) -> bool:
        pass
        
    # --- FIX: Added level ---
    @abstractmethod
    def edit_vehicle_details(self, slot_id: int, is_ev: bool, new_regnum: str, new_make: str, new_model: str, new_color: str, level: str, facility_id: int) -> bool:
        pass

    @abstractmethod
    def find_ev_by_regnum(self, regnum: str, facility_id: int) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    def update_ev_charge_status(self, regnum: str, status: str, percent: int, facility_id: int) -> bool:
        pass

    # --- FIX: Added level ---
    @abstractmethod
    def get_session_by_slot(self, slot_id: int, is_ev: bool, level: str, facility_id: int) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    def update_central_id(self, reg_num: str, central_session_id: int, facility_id: int) -> bool:
        pass


class SqlitePersistenceAdapter(PersistenceInterface):
    
    def __init__(self, db_file: str):
        self.db_file = db_file
        self.reg_factory = RegularVehicleFactory()
        self.ev_factory = ElectricVehicleFactory()
        self.engine = create_engine(f'sqlite:///{db_file}')
        self.Session = scoped_session(sessionmaker(bind=self.engine))

    def _get_session(self):
        return self.Session()

    def create_lot_config(self, level: str, regular_capacity: int, ev_capacity: int) -> bool:
        session = self._get_session()
        try:
            config = session.query(ParkingLotConfig).filter_by(level=level).first()
            if config:
                config.regular_capacity = regular_capacity
                config.ev_capacity = ev_capacity
            else:
                config = ParkingLotConfig(
                    level=level,
                    regular_capacity=regular_capacity,
                    ev_capacity=ev_capacity
                )
                session.add(config)
            session.commit()
            return True
        except SQLAlchemyError:
            session.rollback()
            return False
        finally:
            session.close()

    def load_parking_lot(self, level: str, facility_id: int) -> Optional[ParkingLot]:
        session = self._get_session()
        try:
            config = session.query(ParkingLotConfig).filter_by(level=level).first()
            if not config:
                return None
            
            lot = ParkingLot(level, config.regular_capacity, config.ev_capacity)
            
            db_vehicles = session.query(ParkedVehicle).filter_by(
                level=level, 
                facility_id=facility_id
            ).all()
            
            for db_v in db_vehicles:
                # ... (rest of vehicle loading logic is unchanged) ...
                db_vehicle_type = db_v.vehicle_type.lower()
                if 'car' in db_vehicle_type:
                    v_type = 'car'
                elif 'motorcycle' in db_vehicle_type or 'bike' in db_vehicle_type:
                    v_type = 'motorcycle'
                else:
                    continue 
                factory = self.ev_factory if db_v.is_ev else self.reg_factory
                vehicle = factory.create_vehicle(v_type, db_v.reg_num, db_v.make, db_v.model, db_v.color)
                if db_v.is_ev:
                    vehicle.charge_percent = db_v.charge_percent
                    vehicle.charging_status = db_v.charging_status
                slot_list = lot.ev_slots if db_v.is_ev else lot.slots
                for slot in slot_list:
                    if slot.slot_id == db_v.slot_id:
                        slot.park_vehicle(vehicle)
                        break
            return lot
        except SQLAlchemyError:
            return None
        finally:
            session.close()

    def save_vehicle_parking(self, slot: ParkingSlot, vehicle: Vehicle, facility_id: int) -> bool:
        session = self._get_session()
        is_ev = isinstance(vehicle, ElectricVehicle)
        
        new_db_vehicle = ParkedVehicle(
            facility_id=facility_id,
            reg_num=vehicle.getRegNum(),
            slot_id=slot.slot_id,
            is_ev=is_ev,
            level=slot.level,
            make=vehicle.getMake(),
            model=vehicle.getModel(),
            color=vehicle.getColor(),
            vehicle_type=vehicle.getType(),
            charge_percent=getattr(vehicle, 'charge_percent', 0),
            charging_status=getattr(vehicle, 'charging_status', 'idle'),
            central_session_id=None
        )
        try:
            session.add(new_db_vehicle)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            return False
        finally:
            session.close()

    # --- FIX: Added level filter ---
    def remove_vehicle_parking(self, slot_id: int, is_ev: bool, level: str, facility_id: int) -> bool:
        session = self._get_session()
        try:
            vehicle_to_remove = session.query(ParkedVehicle).filter_by(
                slot_id=slot_id,
                is_ev=is_ev,
                level=level,
                facility_id=facility_id
            ).first()
            
            if vehicle_to_remove:
                session.delete(vehicle_to_remove)
                session.commit()
                return True
            else:
                return False
        except SQLAlchemyError:
            session.rollback()
            return False
        finally:
            session.close()
        
    # --- FIX: Added level filter ---
    def edit_vehicle_details(self, slot_id: int, is_ev: bool, new_regnum: str, new_make: str, new_model: str, new_color: str, level: str, facility_id: int) -> bool:
        session = self._get_session()
        try:
            vehicle_to_edit = session.query(ParkedVehicle).filter_by(
                slot_id=slot_id,
                is_ev=is_ev,
                level=level,
                facility_id=facility_id
            ).first()
            
            if vehicle_to_edit:
                vehicle_to_edit.reg_num = new_regnum
                vehicle_to_edit.make = new_make
                vehicle_to_edit.model = new_model
                vehicle_to_edit.color = new_color
                session.commit()
                return True
            else:
                return False
        except SQLAlchemyError:
            session.rollback()
            return False
        finally:
            session.close()

    # --- This method is for the charging app, which is facility-wide ---
    # --- No level is needed, it finds the EV by regnum anywhere in the facility ---
    def find_ev_by_regnum(self, regnum: str, facility_id: int) -> Optional[Dict[str, Any]]:
        session = self._get_session()
        try:
            ev = session.query(ParkedVehicle).filter(
                func.upper(ParkedVehicle.reg_num) == func.upper(regnum),
                ParkedVehicle.is_ev == True,
                ParkedVehicle.facility_id == facility_id
            ).first()
            
            if not ev:
                return None
            
            return {
                "reg_num": ev.reg_num,
                "slot_id": ev.slot_id,
                "is_ev": ev.is_ev,
                "level": ev.level,
                "make": ev.make,
                "model": ev.model,
                "color": ev.color,
                "vehicle_type": ev.vehicle_type,
                "charge_percent": ev.charge_percent,
                "charging_status": ev.charging_status,
                "central_session_id": ev.central_session_id
            }
        except SQLAlchemyError:
            return None
        finally:
            session.close()

    # --- Also for charging app, facility-wide ---
    def update_ev_charge_status(self, regnum: str, status: str, percent: int, facility_id: int) -> bool:
        session = self._get_session()
        try:
            ev_to_update = session.query(ParkedVehicle).filter(
                func.upper(ParkedVehicle.reg_num) == func.upper(regnum),
                ParkedVehicle.is_ev == True,
                ParkedVehicle.facility_id == facility_id
            ).first()
            
            if ev_to_update:
                ev_to_update.charging_status = status
                ev_to_update.charge_percent = percent
                session.commit()
                return True
            else:
                return False
        except SQLAlchemyError:
            session.rollback()
            return False
        finally:
            session.close()

    # --- FIX: Added level filter ---
    def get_session_by_slot(self, slot_id: int, is_ev: bool, level: str, facility_id: int) -> Optional[Dict[str, Any]]:
        session = self._get_session()
        try:
            vehicle = session.query(ParkedVehicle).filter_by(
                slot_id=slot_id,
                is_ev=is_ev,
                level=level,
                facility_id=facility_id
            ).first()
            
            if vehicle:
                return {
                    "reg_num": vehicle.reg_num,
                    "slot_id": vehicle.slot_id,
                    "central_session_id": vehicle.central_session_id
                }
            else:
                return None
        except SQLAlchemyError:
            return None
        finally:
            session.close()

    # --- This is fine, reg_num is unique per facility ---
    def update_central_id(self, reg_num: str, central_session_id: int, facility_id: int) -> bool:
        session = self._get_session()
        try:
            vehicle_to_update = session.query(ParkedVehicle).filter_by(
                reg_num=reg_num,
                facility_id=facility_id
            ).first()
            
            if vehicle_to_update:
                vehicle_to_update.central_session_id = central_session_id
                session.commit()
                return True
            else:
                return False
        except SQLAlchemyError:
            session.rollback()
            return False
        finally:
            session.close()