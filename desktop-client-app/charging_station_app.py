# charging_station_app.py
import tkinter as tk
from tkinter import ttk, messagebox
import database
from adapters.persistence_adapter import SqlitePersistenceAdapter
from typing import Optional, Dict, Any
import threading
try:
    import requests
except ImportError:
    print("Error: 'requests' library not found.")
    exit()

CENTRAL_SERVER_URL = "http://localhost:4000/api"

class ChargingStationApp(tk.Tk):
    def __init__(self, persistence: SqlitePersistenceAdapter):
        super().__init__()
        self.title("EV Charging Station Simulator")
        self.geometry("600x700")
        self.resizable(0, 0)
        self.persistence_adapter = persistence
        self.current_vehicle: Optional[Dict[str, Any]] = None
        self.charge_timer = None

        # --- MODIFIED: State for Central Server ---
        self.facilities = {}  # Cache for: {"Facility Name - Location": facility_id}
        self.current_facility_id: Optional[int] = None
        self.offline_mode = False
        self.facility_value = tk.StringVar()

        # ... (UI Variables are unchanged) ...
        self.search_reg_value = tk.StringVar()
        self.status_message = tk.StringVar(value="Please select a facility.")
        self.reg_num_label = tk.StringVar()
        self.make_model_label = tk.StringVar()
        self.slot_label = tk.StringVar()
        self.charge_pct_label = tk.StringVar()
        self.charge_status_label = tk.StringVar()
        self.charge_percent_slider = tk.DoubleVar()

        self.create_widgets()
        self.update_ui_for_vehicle()
        self.load_facilities_from_central_server()

    # ... (create_widgets method is unchanged) ...
    def create_widgets(self):
        main_frame = tk.Frame(self, padx=10, pady=10)
        main_frame.pack(fill="both", expand=True)
        facility_frame = tk.LabelFrame(main_frame, text="1. Facility Selection", padx=10, pady=10)
        facility_frame.pack(fill="x", side="top", padx=10, pady=5)
        tk.Label(facility_frame, text='Select Facility:', font='Arial 10 bold').grid(row=0, column=0, padx=5, pady=5)
        self.facility_combobox = ttk.Combobox(
            facility_frame, 
            textvariable=self.facility_value, 
            width=40, 
            state="readonly"
        )
        self.facility_combobox.grid(row=0, column=1, padx=5, pady=5)
        tk.Button(facility_frame, text="Load Facility", bg='khaki',
                  command=self.on_facility_select).grid(row=0, column=2, padx=10, pady=5)
        self.search_frame = tk.LabelFrame(main_frame, text="2. Find Vehicle", padx=10, pady=10)
        self.search_frame.pack(fill="x", pady=5)
        tk.Label(self.search_frame, text="Enter EV Reg #:", font="Arial 10").pack(side="left", padx=5)
        self.search_entry = tk.Entry(self.search_frame, textvariable=self.search_reg_value, width=15, font="Arial 10")
        self.search_entry.pack(side="left", padx=5)
        self.search_button = tk.Button(self.search_frame, text="Find Vehicle", command=self.find_vehicle)
        self.search_button.pack(side="left", padx=10)
        status_label = tk.Label(main_frame, textvariable=self.status_message, font="Arial 10 italic", fg="blue")
        status_label.pack(pady=(0, 10))
        self.info_frame = tk.LabelFrame(main_frame, text="3. Vehicle Details", padx=10, pady=10)
        self.info_frame.pack(fill="x", pady=5)
        tk.Label(self.info_frame, text="Reg #:", font="Arial 10 bold").grid(row=0, column=0, sticky="w")
        tk.Label(self.info_frame, textvariable=self.reg_num_label).grid(row=0, column=1, sticky="w")
        tk.Label(self.info_frame, text="Slot:", font="Arial 10 bold").grid(row=0, column=2, sticky="w", padx=(20, 0))
        tk.Label(self.info_frame, textvariable=self.slot_label).grid(row=0, column=3, sticky="w")
        tk.Label(self.info_frame, text="Vehicle:", font="Arial 10 bold").grid(row=1, column=0, sticky="w")
        tk.Label(self.info_frame, textvariable=self.make_model_label).grid(row=1, column=1, sticky="w")
        tk.Label(self.info_frame, text="Status:", font="Arial 10 bold").grid(row=2, column=0, sticky="w", pady=(10,0))
        self.charge_status_label_widget = tk.Label(
            self.info_frame, textvariable=self.charge_status_label, fg="green", font="Arial 10 bold"
        )
        self.charge_status_label_widget.grid(row=2, column=1, sticky="w", pady=(10,0))
        tk.Label(self.info_frame, text="Charge:", font="Arial 10 bold").grid(row=3, column=0, sticky="w")
        self.charge_pct_label_widget = tk.Label(
            self.info_frame, textvariable=self.charge_pct_label, fg="green", font="Arial 10 bold"
        )
        self.charge_pct_label_widget.grid(row=3, column=1, sticky="w")
        self.control_frame = tk.LabelFrame(main_frame, text="4. Charging Controls (Simulated)", padx=10, pady=10)
        self.control_frame.pack(fill="x", pady=10)
        self.start_button = tk.Button(
            self.control_frame, text="Authenticate & Start Charging",
            bg="green", fg="white", font="Arial 10 bold",
            command=lambda: self.set_charge_status("charging")
        )
        self.start_button.pack(pady=5, fill="x")
        self.stop_button = tk.Button(
            self.control_frame, text="Stop Charging (Set to 'Idle')",
            bg="orange", fg="black",
            command=lambda: self.set_charge_status("idle")
        )
        self.stop_button.pack(pady=5, fill="x")
        self.fault_button = tk.Button(
            self.control_frame, text="Simulate Charger Fault",
            bg="red", fg="white",
            command=lambda: self.set_charge_status("fault")
        )
        self.fault_button.pack(pady=5, fill="x")
        self.set_frame = tk.LabelFrame(main_frame, text="5. Manual Set (Simulated)", padx=10, pady=10)
        self.set_frame.pack(fill="x", pady=5)
        tk.Label(self.set_frame, text="Set Charge %:").pack(side="left")
        slider = tk.Scale(
            self.set_frame, from_=0, to=100, orient="horizontal",
            length=250, variable=self.charge_percent_slider
        )
        slider.pack(side="left", padx=10)
        self.set_pct_button = tk.Button(self.set_frame, text="Set %", command=self.set_charge_percent)
        self.set_pct_button.pack(side="left")

    # --- MODIFIED: Facility Loading Logic ---
    def load_facilities_from_central_server(self):
        """
        Loads facilities (buildings) for the dropdown.
        This app doesn't need floor-by-floor data, just the main facility.
        """
        self.status_message.set("Connecting to central server...")
        try:
            # --- FIX: Call the correct endpoint ---
            response = requests.get(f"{CENTRAL_SERVER_URL}/facilities", timeout=5)
            response.raise_for_status()
            
            facilities_data = response.json()
            self.facilities.clear()
            facility_names = []
            
            for fac in facilities_data:
                name = f"{fac['name']} - {fac['location']}"
                self.facilities[name] = fac['facility_id'] # Store the ID
                facility_names.append(name)
            
            self.offline_mode = False
            self.status_message.set("Successfully fetched facilities. Please load one.")
            self.facility_combobox['values'] = facility_names
            if facility_names:
                self.facility_combobox.current(0)
            
        except requests.exceptions.RequestException as e:
            self.offline_mode = True
            self.status_message.set(f"Connection Error: {e}. Offline mode.")
            messagebox.showwarning("Offline Mode", f"Could not connect to server: {e}\nApp is in offline mode. Sync is disabled.")

    def on_facility_select(self):
        facility_name = self.facility_value.get()
        if not facility_name or facility_name not in self.facilities:
            messagebox.showerror("Error", "Please select a valid facility.")
            return
        
        self.current_facility_id = self.facilities[facility_name]
        self.status_message.set(f"Loaded Facility: {facility_name}. Find a vehicle.")
        
        for child in self.search_frame.winfo_children():
            child.config(state="normal")
        
        self.current_vehicle = None
        self.update_ui_for_vehicle()

    def find_vehicle(self):
        if not self.current_facility_id:
            messagebox.showwarning("No Facility", "Please load a facility first.")
            return
        regnum = self.search_reg_value.get().strip()
        if not regnum:
            messagebox.showwarning("Input Error", "Please enter a registration number.")
            return
        
        # This persistence call is facility-wide, which is correct
        vehicle_data = self.persistence_adapter.find_ev_by_regnum(regnum, self.current_facility_id)
        
        if vehicle_data:
            self.current_vehicle = vehicle_data
            self.status_message.set(f"Found vehicle. Ready to simulate charging.")
            self.update_ui_for_vehicle()
        else:
            self.current_vehicle = None
            self.status_message.set(f"No *parked EV* found with registration '{regnum}' in this facility.")
            self.update_ui_for_vehicle()

    # ... (update_ui_for_vehicle method is unchanged) ...
    def update_ui_for_vehicle(self):
        if not self.current_facility_id:
            for child in self.search_frame.winfo_children():
                child.config(state="disabled")
        else:
             for child in self.search_frame.winfo_children():
                child.config(state="normal")
        if self.current_vehicle:
            self.reg_num_label.set(self.current_vehicle['reg_num'])
            self.make_model_label.set(f"{self.current_vehicle['make']} {self.current_vehicle['model']}")
            # --- FIX: Display the floor level ---
            self.slot_label.set(f"{self.current_vehicle['slot_id']} (Floor {self.current_vehicle['level']})")
            self.charge_pct_label.set(f"{self.current_vehicle['charge_percent']}%")
            self.charge_status_label.set(self.current_vehicle['charging_status'].upper())
            self.charge_percent_slider.set(self.current_vehicle['charge_percent'])
            status = self.current_vehicle['charging_status']
            color = "green"
            if status == "idle":
                color = "orange"
            elif status == "fault":
                color = "red"
            self.charge_status_label_widget.config(fg=color)
            self.charge_pct_label_widget.config(fg=color)
            for child in self.control_frame.winfo_children() + self.set_frame.winfo_children():
                child.config(state="normal")
        else:
            self.reg_num_label.set("---")
            self.make_model_label.set("---")
            self.slot_label.set("---")
            self.charge_pct_label.set("---")
            self.charge_status_label.set("---")
            self.charge_percent_slider.set(0)
            for child in self.control_frame.winfo_children() + self.set_frame.winfo_children():
                child.config(state="disabled")
            if self.charge_timer:
                self.after_cancel(self.charge_timer)
                self.charge_timer = None

    # ... (auto_charge_update method is unchanged) ...
    # This logic is correct, it uses the facility-wide adapter method
    def auto_charge_update(self):
        if not self.current_vehicle or self.current_vehicle['charging_status'] != "charging":
            self.charge_timer = None
            return
        regnum = self.current_vehicle['reg_num']
        vehicle_data = self.persistence_adapter.find_ev_by_regnum(regnum, self.current_facility_id)
        if not vehicle_data:
            self.status_message.set(f"Error: Vehicle {regnum} no longer parked.")
            self.current_vehicle = None
            self.update_ui_for_vehicle()
            self.charge_timer = None
            return
        percent = min(100, self.current_vehicle['charge_percent'] + 1)
        status = self.current_vehicle['charging_status']
        if percent >= 100:
            status = "idle"
            self.status_message.set(f"Charging complete for {regnum}. Set to idle.")
        
        if self.persistence_adapter.update_ev_charge_status(regnum, status, percent, self.current_facility_id):
            self.current_vehicle = vehicle_data
            self.current_vehicle['charge_percent'] = percent
            self.current_vehicle['charging_status'] = status
            self.update_ui_for_vehicle()
            self._sync_charge_update(regnum, status, percent) # Sync
            if percent < 100:
                self.charge_timer = self.after(2000, self.auto_charge_update)
            else:
                self.charge_timer = None
        else:
            self.status_message.set(f"Error updating charge for {regnum}.")
            self.charge_timer = None

    # ... (set_charge_status method is unchanged) ...
    # This logic is correct
    def set_charge_status(self, status: str):
        if not self.current_vehicle or not self.current_facility_id:
            return
        regnum = self.current_vehicle['reg_num']
        if not self.persistence_adapter.find_ev_by_regnum(regnum, self.current_facility_id):
            self.status_message.set(f"Error: Vehicle {regnum} no longer parked.")
            self.current_vehicle = None
            self.update_ui_for_vehicle()
            return
        percent = self.current_vehicle['charge_percent']
        if status == "charging":
            percent = min(100, percent + 1)
            if self.charge_timer:
                self.after_cancel(self.charge_timer)
                self.charge_timer = None
            if percent < 100:
                self.charge_timer = self.after(2000, self.auto_charge_update)
        else:
            if self.charge_timer:
                self.after_cancel(self.charge_timer)
                self.charge_timer = None
        
        if self.persistence_adapter.update_ev_charge_status(regnum, status, percent, self.current_facility_id):
            self.status_message.set(f"Set status to '{status}' for {regnum}.")
            self._sync_charge_update(regnum, status, percent) # Sync
            self.find_vehicle() 
        else:
            self.status_message.set(f"Error updating status for {regnum}.")

    # ... (set_charge_percent method is unchanged) ...
    # This logic is correct
    def set_charge_percent(self):
        if not self.current_vehicle or not self.current_facility_id:
            return
        regnum = self.current_vehicle['reg_num']
        if not self.persistence_adapter.find_ev_by_regnum(regnum, self.current_facility_id):
            self.status_message.set(f"Error: Vehicle {regnum} no longer parked.")
            self.current_vehicle = None
            self.update_ui_for_vehicle()
            return
        status = self.current_vehicle['charging_status']
        percent = int(self.charge_percent_slider.get())
        if self.persistence_adapter.update_ev_charge_status(regnum, status, percent, self.current_facility_id):
            self.status_message.set(f"Set charge to {percent}% for {regnum}.")
            self._sync_charge_update(regnum, status, percent) # Sync
            self.find_vehicle()
        else:
            self.status_message.set(f"Error updating charge % for {regnum}.")

    # ... (_sync_charge_update and _send_sync_request methods are unchanged) ...
    def _sync_charge_update(self, regnum, status, percent):
        if self.offline_mode:
            print(f"Offline mode: Skipping charge sync for {regnum}")
            return
        if not self.current_vehicle or self.current_vehicle['reg_num'] != regnum:
             print(f"Warning: Vehicle context lost. Skipping charge sync for {regnum}.")
             return
        print(f"Queueing charge sync for {regnum}: {percent}% {status}")
        threading.Thread(
            target=self._send_sync_request,
            args=(regnum, status, percent),
            daemon=True
        ).start()

    def _send_sync_request(self, regnum, status, percent):
        try:
            payload = {"status": status, "percent": percent}
            url = f"{CENTRAL_SERVER_URL}/sync/charging/{regnum}"
            response = requests.put(url, json=payload, timeout=5)
            response.raise_for_status()
            print(f"Successfully synced charge for {regnum}")
        except requests.exceptions.RequestException as e:
            print(f"Warning: Failed to sync charge for {regnum}: {e}")
        except Exception as e:
            print(f"Warning: An unexpected error occurred during charge sync: {e}")


if __name__ == '__main__':
    database.initialize_database()
    persistence_adapter = SqlitePersistenceAdapter(database.DB_FILE)
    app = ChargingStationApp(persistence_adapter)
    app.mainloop()