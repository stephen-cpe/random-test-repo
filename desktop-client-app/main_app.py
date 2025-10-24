# main_app.py
import tkinter as tk
from tkinter import ttk, messagebox
from controllers.parking_controller import ParkingController
import database
from adapters.display_adapter import TkinterDisplayAdapter
from adapters.persistence_adapter import SqlitePersistenceAdapter

class ParkingApp(tk.Tk):
    def __init__(self, controller: ParkingController):
        super().__init__()
        self.geometry("900x850")
        self.resizable(0, 0)
        self.title("Parking Lot Manager (Attendant App)")
        self.controller = controller

        # --- Input Values ---
        self.make_value = tk.StringVar()
        self.model_value = tk.StringVar()
        self.color_value = tk.StringVar()
        self.reg_value = tk.StringVar()
        self.ev_car_value = tk.IntVar()
        self.ev_motor_value = tk.IntVar()
        self.slot_remove_value = tk.StringVar()
        self.ev_remove_value = tk.IntVar()
        self.search_type_value = tk.StringVar(value="RegNum")
        self.search_query_value = tk.StringVar()
        
        # --- NEW Facility Selection Value ---
        self.floor_value = tk.StringVar() # <-- RENAMED

        # --- Output Field ---
        self.tfield = tk.Text(self, width=100, height=8)

        # --- Treeview for Status Display ---
        self.tree = None
        self.status_frame = None
        self.floor_combobox = None # <-- RENAMED
        self.create_widgets()

    # ... (create_label method is unchanged) ...
    def create_label(self, frame, text, row, column, sticky="w", padx=0, pady=0, font="Arial 10 bold"):
        tk.Label(frame, text=text, font=font).grid(row=row, column=column, sticky=sticky, padx=padx, pady=pady)

    # ... (open_edit_window method is unchanged) ...
    def open_edit_window(self, event):
        selected_item = self.tree.focus()
        if not selected_item:
            return
        item_details = self.tree.item(selected_item)
        values = item_details.get('values', [])
        if not values:
            return
        
        # This logic is fine, it reads from the treeview
        v_type, slot, floor, reg, color, make, model, charge_info = values
        is_ev = 1 if 'EV' in v_type else 0

        edit_window = tk.Toplevel(self)
        edit_window.title(f"Edit Vehicle in Slot {slot}")
        edit_window.geometry("300x200")
        edit_window.resizable(0, 0)

        tk.Label(edit_window, text="Registration #").grid(row=0, column=0, padx=5, pady=5)
        edit_reg_entry = tk.Entry(edit_window)
        edit_reg_entry.grid(row=0, column=1, padx=5, pady=5)
        edit_reg_entry.insert(0, reg)
        # ... (rest of edit window creation) ...
        tk.Label(edit_window, text="Make").grid(row=1, column=0, padx=5, pady=5)
        edit_make_entry = tk.Entry(edit_window)
        edit_make_entry.grid(row=1, column=1, padx=5, pady=5)
        edit_make_entry.insert(0, make)
        tk.Label(edit_window, text="Model").grid(row=2, column=0, padx=5, pady=5)
        edit_model_entry = tk.Entry(edit_window)
        edit_model_entry.grid(row=2, column=1, padx=5, pady=5)
        edit_model_entry.insert(0, model)
        tk.Label(edit_window, text="Color").grid(row=3, column=0, padx=5, pady=5)
        edit_color_entry = tk.Entry(edit_window)
        edit_color_entry.grid(row=3, column=1, padx=5, pady=5)
        edit_color_entry.insert(0, color)
        if is_ev:
            tk.Label(edit_window, text="Charge:", font="Arial 10 bold").grid(row=4, column=0, padx=5, pady=5)
            tk.Label(edit_window, text=f"{charge_info}").grid(row=4, column=1, padx=5, pady=5)
            
        def save_changes():
            new_reg = edit_reg_entry.get().strip()
            new_make = edit_make_entry.get().strip()
            new_model = edit_model_entry.get().strip()
            new_color = edit_color_entry.get().strip()
            if not all([new_reg, new_make, new_model, new_color]):
                messagebox.showerror("Invalid Input", "All fields must be filled.")
                return
            # This controller call is correct
            success = self.controller.edit_vehicle(slot, new_reg, new_make, new_model, new_color, is_ev)
            if success:
                edit_window.destroy()
        
        tk.Button(edit_window, text="Save Changes", command=save_changes).grid(row=5, column=0, columnspan=2, pady=10)
        tk.Button(edit_window, text="Cancel", command=edit_window.destroy).grid(row=6, column=0, columnspan=2, pady=5)


    def create_widgets(self):
        main_frame = tk.Frame(self, padx=10, pady=10)
        main_frame.pack(fill="both", expand=True)

        # --- MODIFIED: Facility -> Floor Selection ---
        facility_frame = tk.LabelFrame(main_frame, text="Floor Selection", padx=10, pady=10)
        facility_frame.pack(fill="x", side="top", padx=10, pady=5)
        
        tk.Label(facility_frame, text='Select Floor:', font='Arial 10 bold').grid(row=0, column=0, padx=5, pady=5)
        
        self.floor_combobox = ttk.Combobox( # <-- RENAMED
            facility_frame, 
            textvariable=self.floor_value, # <-- RENAMED
            width=40, 
            state="readonly"
        )
        self.floor_combobox.grid(row=0, column=1, padx=5, pady=5)
        
        tk.Button(facility_frame, text="Load Floor", bg='khaki', # <-- RENAMED
                  command=lambda: self.controller.select_floor_and_load_lot( # <-- RENAMED
                      self.floor_value.get()
                  )).grid(row=0, column=2, padx=10, pady=5)

        # --- Park Vehicle Group (Unchanged) ---
        park_frame = tk.LabelFrame(main_frame, text="Park Vehicle", padx=5, pady=5)
        park_frame.pack(fill="x", side="top", padx=10, pady=5)
        # ... (all park vehicle widgets are unchanged) ...
        self.create_label(park_frame, "Make", 0, 0, font="Arial 10")
        make_entry = tk.Entry(park_frame, textvariable=self.make_value, width=12)
        make_entry.grid(row=0, column=1, padx=4)
        self.create_label(park_frame, "Model", 0, 2, font="Arial 10")
        model_entry = tk.Entry(park_frame, textvariable=self.model_value, width=12)
        model_entry.grid(row=0, column=3, padx=4)
        self.create_label(park_frame, "Color", 1, 0, font="Arial 10")
        color_entry = tk.Entry(park_frame, textvariable=self.color_value, width=12)
        color_entry.grid(row=1, column=1, padx=4)
        self.create_label(park_frame, "Reg #", 1, 2, font="Arial 10")
        reg_entry = tk.Entry(park_frame, textvariable=self.reg_value, width=12)
        reg_entry.grid(row=1, column=3, padx=4)
        tk.Checkbutton(park_frame, text='Electric', variable=self.ev_car_value, onvalue=1, offvalue=0).grid(column=4, row=0, padx=4, pady=4)
        tk.Checkbutton(park_frame, text='Motorcycle', variable=self.ev_motor_value, onvalue=1, offvalue=0).grid(column=4, row=1, padx=4, pady=4)
        tk.Button(park_frame, text="Park Vehicle",
                  command=lambda: self.controller.park_car(
                      self.reg_value.get(), self.make_value.get(), self.model_value.get(),
                      self.color_value.get(), self.ev_car_value.get(), self.ev_motor_value.get()
                  )).grid(column=5, row=0, rowspan=2, padx=10)

        # --- Remove Vehicle Group (Unchanged) ---
        remove_frame = tk.LabelFrame(main_frame, text="Remove Vehicle", padx=5, pady=5)
        remove_frame.pack(fill="x", side="top", padx=10, pady=5)
        # ... (all remove vehicle widgets are unchanged) ...
        self.create_label(remove_frame, "Slot #", 0, 0, pady=10, font="Arial 10")
        slot_entry = tk.Entry(remove_frame, textvariable=self.slot_remove_value, width=8)
        slot_entry.grid(row=0, column=1, pady=10)
        tk.Checkbutton(remove_frame, text='Is EV?', variable=self.ev_remove_value, onvalue=1, offvalue=0).grid(column=2, row=0, pady=10)
        tk.Button(remove_frame, text="Remove Vehicle",
                   command=lambda: self.controller.remove_car(
                       self.slot_remove_value.get(), self.ev_remove_value.get()
                   )).grid(column=3, row=0, pady=10)

        # --- Query/Search Group (Unchanged) ---
        search_frame = tk.LabelFrame(main_frame, text="Query", padx=10, pady=10)
        search_frame.pack(fill="x", side="top", pady=5)
        # ... (all query widgets are unchanged) ...
        search_options = ["RegNum", "Color", "Make", "Model"]
        search_combo = ttk.Combobox(search_frame, textvariable=self.search_type_value, values=search_options, width=15, state="readonly")
        search_combo.grid(row=0, column=0, padx=5)
        search_combo.set("RegNum")
        query_entry = tk.Entry(search_frame, textvariable=self.search_query_value, width=20)
        query_entry.grid(row=0, column=1, padx=5)
        tk.Button(search_frame, text="Find",
                  command=lambda: self.controller.find_slots_by(
                      self.search_type_value.get(), self.search_query_value.get()
                  )).grid(row=0, column=2, padx=5)

        # --- Status Display with Treeview (Unchanged) ---
        self.status_frame = tk.LabelFrame(main_frame, text="Parking Lot Status", padx=10, pady=10)
        self.status_frame.pack(fill="both", expand=True, side="top", pady=5)
        # ... (treeview setup is unchanged) ...
        columns = ('Type', 'Slot', 'Floor', 'Reg No.', 'Color', 'Make', 'Model', 'Charge Status')
        self.tree = ttk.Treeview(self.status_frame, columns=columns, show='headings')
        for col in columns:
            self.tree.heading(col, text=col)
        self.tree.column('Type', width=120, stretch=True)
        self.tree.column('Slot', width=50, anchor='center', stretch=True)
        self.tree.column('Floor', width=50, anchor='center', stretch=True)
        self.tree.column('Reg No.', width=100, stretch=True)
        self.tree.column('Color', width=80, stretch=True)
        self.tree.column('Make', width=100, stretch=True)
        self.tree.column('Model', width=100, stretch=True)
        self.tree.column('Charge Status', width=120, stretch=True)
        scrollbar = ttk.Scrollbar(self.status_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.open_edit_window)

        # --- Output Controls Group (Unchanged) ---
        output_controls_frame = tk.Frame(self)
        output_controls_frame.pack(fill="x", pady=5, padx=10)
        # ... (all output control buttons are unchanged) ...
        tk.Button(output_controls_frame, text="EV Charge Status Report",
                  command=lambda: self.controller.show_charge_status()).pack(side="left", padx=5)
        tk.Button(output_controls_frame, text="Refresh Lot Status (from DB)", 
                  command=lambda: self.controller.show_status(),
                  bg='PaleGreen1', fg='black').pack(side="left", padx=5)
        tk.Button(output_controls_frame, text="Clear Log",
                  command=lambda: self.controller.display_adapter.clear_output()).pack(side="left", padx=5)
        self.tfield.pack(side="bottom", fill="x", padx=10, pady=(0, 10))


if __name__ == '__main__':
    database.initialize_database()
    app = ParkingApp(controller=None)
    display_adapter = TkinterDisplayAdapter(app.tfield, app.tree, app.status_frame)
    persistence_adapter = SqlitePersistenceAdapter(database.DB_FILE)
    controller = ParkingController(display_adapter, persistence_adapter)
    app.controller = controller

    # --- MODIFIED STARTUP SEQUENCE ---
    app.controller.display_adapter.show_message("Connecting to central server to get floor list...")
    
    # --- FIX: Call new controller method ---
    floor_names, error = controller.load_floors_from_central_server()
    
    if error:
        # Offline mode
        messagebox.showwarning(
            "Offline Mode",
            f"{error}\nApplication will run in offline mode. "
            "Sync is disabled."
        )
        app.controller.display_adapter.show_message(f"Warning: {error}. Running in OFFLINE mode.")
        app.floor_combobox['values'] = ["OFFLINE MODE - NO FLOORS FOUND"]
        app.floor_combobox.current(0)
    else:
        # Online mode
        app.controller.display_adapter.show_message("Successfully fetched floor list from central server.")
        app.floor_combobox['values'] = floor_names
        if floor_names:
            app.floor_combobox.current(0) # Select the first floor
        else:
            app.floor_combobox['values'] = ["No floors found"]
            app.floor_combobox.current(0)
            
    app.mainloop()