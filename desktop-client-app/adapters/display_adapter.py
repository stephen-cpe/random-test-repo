# adapters/display_adapter.py
# Implements your suggestion for a UI-agnostic display adapter.

from abc import ABC, abstractmethod
from typing import List, Dict, Any
import tkinter as tk
from tkinter import ttk

class DisplayAdapter(ABC):
    """Abstract interface for all display operations."""
    
    @abstractmethod
    def show_message(self, message: str):
        """Display a status message to the user."""
        pass
    
    @abstractmethod
    def update_vehicle_list(self, vehicle_data: List[Dict[str, Any]]):
        """Update the main vehicle display with a list of vehicle data."""
        pass
    
    @abstractmethod
    def clear_output(self):
        """Clear the status message field."""
        pass
        
    @abstractmethod
    def set_status_frame_text(self, text: str):
        """Update the text of the main status frame."""
        pass

# Concrete implementation for Tkinter
class TkinterDisplayAdapter(DisplayAdapter):
    """Adapts display operations to the Tkinter widgets."""
    
    def __init__(self, tfield: tk.Text, tree: ttk.Treeview, status_frame: tk.LabelFrame):
        self.tfield = tfield
        self.tree = tree
        self.status_frame = status_frame
    
    def show_message(self, message: str):
        """Inserts a message into the text field and auto-scrolls."""
        self.tfield.insert(tk.END, message + "\n")
        self.tfield.see(tk.END)
    
    def update_vehicle_list(self, vehicle_data: List[Dict[str, Any]]):
        """Clears and repopulates the Treeview with new vehicle data."""
        # Clear existing rows
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Insert new data
        for v in vehicle_data:
            self.tree.insert('', 'end', values=(
                v['type'],
                v['slot_id'],
                v['level'],
                v['reg_num'],
                v['color'],
                v['make'],
                v['model'],
                v['charge_info']
            ))
            
    def clear_output(self):
        """Clears the text field."""
        self.tfield.delete(1.0, tk.END)

    def set_status_frame_text(self, text: str):
        """Updates the label of the Treeview's parent frame."""
        self.status_frame.config(text=text)
