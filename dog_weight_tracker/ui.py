"""Main application UI using Tkinter."""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime
from typing import Optional
import os

from database import DogDatabase
from scheduler import WeighingScheduler
from charts import ChartGenerator
from config import DOGS_PER_WEEK, WEIGHT_DIFF_THRESHOLD


class DogWeightTrackerApp:
    """Main application window."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Dog Weight Tracker - Shelter Management")
        self.root.geometry("1200x800")
        self.root.minsize(900, 600)

        # Initialize components
        self.db = DogDatabase()
        self.scheduler = WeighingScheduler(self.db)
        self.charts = ChartGenerator(self.db)
        self.current_week = self.scheduler.get_week_start()

        # Configure styles
        self._setup_styles()
        
        # Build UI
        self._build_ui()
        
        # Load initial data
        self._refresh_all()

    def _setup_styles(self) -> None:
        """Configure ttk styles."""
        style = ttk.Style()
        style.configure("Title.TLabel", font=("Helvetica", 16, "bold"))
        style.configure("Subtitle.TLabel", font=("Helvetica", 12))
        style.configure("Flag.TLabel", foreground="red", font=("Helvetica", 10, "bold"))
        style.configure("Success.TLabel", foreground="green")
        style.configure("Action.TButton", padding=10)

    def _build_ui(self) -> None:
        """Build the main UI layout."""
        # Main container
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Header
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(header_frame, text="🐕 Dog Weight Tracker", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(header_frame, text=f"Week of: {self.current_week}", 
                  style="Subtitle.TLabel").pack(side=tk.RIGHT)

        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Tab 1: Weekly Weighing
        self.weighing_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.weighing_tab, text="📋 Weekly Weighing")
        self._build_weighing_tab()

        # Tab 2: Dog Management
        self.dogs_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.dogs_tab, text="🐶 Manage Dogs")
        self._build_dogs_tab()

        # Tab 3: Weight History
        self.history_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.history_tab, text="📊 History & Charts")
        self._build_history_tab()

        # Tab 4: Settings
        self.settings_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.settings_tab, text="⚙️ Settings")
        self._build_settings_tab()

    def _build_weighing_tab(self) -> None:
        """Build the weekly weighing interface."""
        # Controls frame
        controls_frame = ttk.Frame(self.weighing_tab)
        controls_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(controls_frame, text="Generate Schedule", 
                   command=self._generate_schedule).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls_frame, text="Add Dog to Schedule", 
                   command=self._add_dog_to_schedule).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls_frame, text="Generate Weekly Charts", 
                   command=self._generate_weekly_charts).pack(side=tk.RIGHT, padx=5)

        # Schedule list frame
        list_frame = ttk.LabelFrame(self.weighing_tab, text="Dogs to Weigh This Week", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # Treeview for schedule
        columns = ("ID", "Name", "Status", "Last Weight", "Completed")
        self.schedule_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=15)
        
        self.schedule_tree.heading("ID", text="ID")
        self.schedule_tree.heading("Name", text="Dog Name")
        self.schedule_tree.heading("Status", text="Status")
        self.schedule_tree.heading("Last Weight", text="Last Weight (kg)")
        self.schedule_tree.heading("Completed", text="Completed")

        self.schedule_tree.column("ID", width=50)
        self.schedule_tree.column("Name", width=200)
        self.schedule_tree.column("Status", width=150)
        self.schedule_tree.column("Last Weight", width=120)
        self.schedule_tree.column("Completed", width=100)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.schedule_tree.yview)
        self.schedule_tree.configure(yscrollcommand=scrollbar.set)

        self.schedule_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Weight entry frame
        entry_frame = ttk.LabelFrame(self.weighing_tab, text="Record Weight", padding=10)
        entry_frame.pack(fill=tk.X, pady=10)

        ttk.Label(entry_frame, text="Select a dog from the list above, then enter weight:").pack(anchor=tk.W)
        
        input_row = ttk.Frame(entry_frame)
        input_row.pack(fill=tk.X, pady=5)
        
        ttk.Label(input_row, text="Weight (kg):").pack(side=tk.LEFT, padx=5)
        self.weight_entry = ttk.Entry(input_row, width=15)
        self.weight_entry.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(input_row, text="Record Weight", 
                   command=self._record_weight, style="Action.TButton").pack(side=tk.LEFT, padx=20)

        self.weight_status_label = ttk.Label(entry_frame, text="")
        self.weight_status_label.pack(anchor=tk.W, pady=5)

    def _build_dogs_tab(self) -> None:
        """Build the dog management interface."""
        # Controls
        controls_frame = ttk.Frame(self.dogs_tab)
        controls_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(controls_frame, text="Add New Dog", 
                   command=self._add_dog_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls_frame, text="Remove Selected Dog", 
                   command=self._remove_dog).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls_frame, text="Refresh List", 
                   command=self._refresh_dogs_list).pack(side=tk.RIGHT, padx=5)

        # Dogs list
        list_frame = ttk.LabelFrame(self.dogs_tab, text="All Dogs in Shelter", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("ID", "Name", "Breed", "Latest Weight", "Last Weighed")
        self.dogs_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=20)
        
        for col in columns:
            self.dogs_tree.heading(col, text=col)
            self.dogs_tree.column(col, width=150)
        
        self.dogs_tree.column("ID", width=50)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.dogs_tree.yview)
        self.dogs_tree.configure(yscrollcommand=scrollbar.set)

        self.dogs_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_history_tab(self) -> None:
        """Build the history and charts interface."""
        # Dog selection
        select_frame = ttk.Frame(self.history_tab)
        select_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(select_frame, text="Select Dog:").pack(side=tk.LEFT, padx=5)
        self.history_dog_var = tk.StringVar()
        self.history_dog_combo = ttk.Combobox(select_frame, textvariable=self.history_dog_var, 
                                               state="readonly", width=30)
        self.history_dog_combo.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(select_frame, text="View History", 
                   command=self._view_dog_history).pack(side=tk.LEFT, padx=10)
        ttk.Button(select_frame, text="Generate Chart", 
                   command=self._generate_single_chart).pack(side=tk.LEFT, padx=5)
        ttk.Button(select_frame, text="Generate Overview Chart", 
                   command=self._generate_overview_chart).pack(side=tk.LEFT, padx=5)
        ttk.Button(select_frame, text="Generate Fluctuation Chart", 
                   command=self._generate_fluctuation_chart).pack(side=tk.RIGHT, padx=5)

        # History display
        history_frame = ttk.LabelFrame(self.history_tab, text="Weight History", padding=10)
        history_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("Date", "Weight (kg)", "Flagged")
        self.history_tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=15)
        
        for col in columns:
            self.history_tree.heading(col, text=col)
            self.history_tree.column(col, width=200)

        scrollbar = ttk.Scrollbar(history_frame, orient=tk.VERTICAL, command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scrollbar.set)

        self.history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Status
        self.chart_status_label = ttk.Label(self.history_tab, text="")
        self.chart_status_label.pack(anchor=tk.W, pady=5)

    def _build_settings_tab(self) -> None:
        """Build the settings interface."""
        ttk.Label(self.settings_tab, text="System Settings", 
                  style="Title.TLabel").pack(anchor=tk.W, pady=(0, 20))

        # Current settings display
        settings_frame = ttk.LabelFrame(self.settings_tab, text="Current Configuration", padding=15)
        settings_frame.pack(fill=tk.X, pady=10)

        ttk.Label(settings_frame, 
                  text=f"• Dogs per week: {DOGS_PER_WEEK}").pack(anchor=tk.W, pady=2)
        ttk.Label(settings_frame, 
                  text=f"• Weight difference threshold: {WEIGHT_DIFF_THRESHOLD} kg").pack(anchor=tk.W, pady=2)
        ttk.Label(settings_frame, 
                  text="To change these values, edit config.py").pack(anchor=tk.W, pady=(10, 2))

        # Database info
        db_frame = ttk.LabelFrame(self.settings_tab, text="Database", padding=15)
        db_frame.pack(fill=tk.X, pady=10)

        ttk.Label(db_frame, text=f"Data file: {self.db.filepath}").pack(anchor=tk.W, pady=2)
        
        ttk.Button(db_frame, text="Open Data File Location", 
                   command=self._open_data_folder).pack(anchor=tk.W, pady=10)

    # --- Action Methods ---

    def _refresh_all(self) -> None:
        """Refresh all data displays."""
        self._refresh_schedule()
        self._refresh_dogs_list()
        self._refresh_history_combo()

    def _refresh_schedule(self) -> None:
        """Refresh the weekly schedule display."""
        self.schedule_tree.delete(*self.schedule_tree.get_children())
        
        schedule = self.db.get_current_schedule(self.current_week)
        
        for _, row in schedule.iterrows():
            dog = self.db.get_dog_by_id(row["dog_id"])
            if dog is None:
                continue
                
            last_weight = self.db.get_latest_weight(row["dog_id"])
            last_weight_str = f"{last_weight:.2f}" if last_weight else "N/A"
            
            # Determine status
            status_parts = []
            if row.get("manually_added"):
                status_parts.append("Manual")
            
            # Check for flag status
            history = self.db.get_weight_history(row["dog_id"])
            if len(history) >= 2:
                last_two = history.tail(2)["weight_kg"].values
                if abs(last_two[1] - last_two[0]) >= WEIGHT_DIFF_THRESHOLD:
                    status_parts.append("⚠️ FLAGGED")
            
            status = ", ".join(status_parts) if status_parts else "Scheduled"
            completed = "✓" if row["completed"] else "Pending"
            
            self.schedule_tree.insert("", tk.END, values=(
                row["dog_id"],
                dog["name"],
                status,
                last_weight_str,
                completed
            ))

    def _refresh_dogs_list(self) -> None:
        """Refresh the dogs management list."""
        self.dogs_tree.delete(*self.dogs_tree.get_children())
        
        dogs = self.db.get_all_dogs(active_only=True)
        
        for _, dog in dogs.iterrows():
            history = self.db.get_weight_history(dog["id"])
            
            if not history.empty:
                latest = history.iloc[-1]
                weight_str = f"{latest['weight_kg']:.2f}"
                date_str = latest["measured_date"].strftime("%Y-%m-%d")
            else:
                weight_str = "No data"
                date_str = "Never"
            
            self.dogs_tree.insert("", tk.END, values=(
                dog["id"],
                dog["name"],
                dog["breed"] or "-",
                weight_str,
                date_str
            ))

    def _refresh_history_combo(self) -> None:
        """Refresh the dog selection combo in history tab."""
        dogs = self.db.get_all_dogs(active_only=True)
        values = [f"{row['id']}: {row['name']}" for _, row in dogs.iterrows()]
        self.history_dog_combo["values"] = values
        if values:
            self.history_dog_combo.current(0)

    def _generate_schedule(self) -> None:
        """Generate new weekly schedule."""
        schedule = self.scheduler.generate_weekly_schedule(self.current_week)
        self._refresh_schedule()
        messagebox.showinfo("Schedule Generated", 
                            f"Generated schedule with {len(schedule)} dogs for week of {self.current_week}")

    def _add_dog_to_schedule(self) -> None:
        """Add a dog to this week's schedule manually."""
        dogs = self.db.get_all_dogs(active_only=True)
        if dogs.empty:
            messagebox.showwarning("No Dogs", "No dogs in the system.")
            return

        # Simple dialog to select dog
        dog_list = [f"{row['id']}: {row['name']}" for _, row in dogs.iterrows()]
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Dog to Schedule")
        dialog.geometry("300x200")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # Center the dialog
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (300 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (200 // 2)
        dialog.geometry(f"+{x}+{y}")
        dialog.protocol("WM_DELETE_WINDOW", lambda: dialog.destroy())  # Allow closing with X button

        ttk.Label(dialog, text="Select dog to add:").pack(pady=10)
        
        dog_var = tk.StringVar()
        combo = ttk.Combobox(dialog, textvariable=dog_var, values=dog_list, state="readonly", width=25)
        combo.pack(pady=5)
        if dog_list:
            combo.current(0)

        def add():
            try:
                selection = dog_var.get()
                if selection:
                    dog_id = int(selection.split(":")[0])
                    success = self.scheduler.add_dog_to_schedule(dog_id, self.current_week)
                    if success:
                        self._refresh_schedule()
                        messagebox.showinfo("Success", f"Dog added to schedule successfully!")
                        dialog.destroy()
                    else:
                        messagebox.showerror("Error", "Failed to add dog to schedule. Dog may not exist or be inactive.")
                else:
                    messagebox.showwarning("No Selection", "Please select a dog to add.")
            except Exception as e:
                messagebox.showerror("Error", f"An error occurred: {str(e)}")
                dialog.destroy()

        ttk.Button(dialog, text="Add to Schedule", command=add).pack(pady=15)

    def _record_weight(self) -> None:
        """Record weight for selected dog."""
        selection = self.schedule_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a dog from the schedule.")
            return

        item = self.schedule_tree.item(selection[0])
        dog_id = item["values"][0]
        dog_name = item["values"][1]

        try:
            weight = float(self.weight_entry.get())
            if weight <= 0 or weight > 200:
                raise ValueError("Weight out of range")
        except ValueError:
            messagebox.showerror("Invalid Weight", "Please enter a valid weight (0-200 kg).")
            return

        result = self.scheduler.record_weight(dog_id, weight, self.current_week)
        
        # Update status
        status_text = f"✓ Recorded {weight:.2f} kg for {dog_name}"
        if result["flagged"]:
            diff = result["difference"]
            status_text += f" | ⚠️ FLAGGED: {diff:+.2f} kg change!"
            self.weight_status_label.configure(style="Flag.TLabel")
        else:
            self.weight_status_label.configure(style="Success.TLabel")
        
        self.weight_status_label.configure(text=status_text)
        self.weight_entry.delete(0, tk.END)
        self._refresh_schedule()

    def _add_dog_dialog(self) -> None:
        """Show dialog to add a new dog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add New Dog")
        dialog.geometry("350x180")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Dog Name:").pack(pady=(15, 5))
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.pack(pady=5)

        ttk.Label(dialog, text="Breed (optional):").pack(pady=5)
        breed_entry = ttk.Entry(dialog, width=30)
        breed_entry.pack(pady=5)

        def add():
            name = name_entry.get().strip()
            if not name:
                messagebox.showwarning("Invalid Name", "Please enter a dog name.")
                return
            breed = breed_entry.get().strip()
            dog_id = self.db.add_dog(name, breed)
            self._refresh_all()
            dialog.destroy()
            messagebox.showinfo("Dog Added", f"Added {name} with ID {dog_id}")

        ttk.Button(dialog, text="Add Dog", command=add).pack(pady=15)

    def _remove_dog(self) -> None:
        """Remove selected dog from system."""
        selection = self.dogs_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a dog to remove.")
            return

        item = self.dogs_tree.item(selection[0])
        dog_id = item["values"][0]
        dog_name = item["values"][1]

        if messagebox.askyesno("Confirm Removal", 
                               f"Remove {dog_name} from the shelter?\n\n(Weight history will be preserved)"):
            self.db.remove_dog(dog_id)
            self._refresh_all()

    def _view_dog_history(self) -> None:
        """View weight history for selected dog."""
        selection = self.history_dog_var.get()
        if not selection:
            return

        dog_id = int(selection.split(":")[0])
        history = self.db.get_weight_history(dog_id)

        self.history_tree.delete(*self.history_tree.get_children())
        
        for _, row in history.iterrows():
            flagged = "⚠️ Yes" if row["flagged"] else "No"
            self.history_tree.insert("", tk.END, values=(
                row["measured_date"].strftime("%Y-%m-%d %H:%M"),
                f"{row['weight_kg']:.2f}",
                flagged
            ))

    def _generate_single_chart(self) -> None:
        """Generate chart for selected dog."""
        selection = self.history_dog_var.get()
        if not selection:
            return

        dog_id = int(selection.split(":")[0])
        filepath = self.charts.generate_dog_chart(dog_id)
        
        if filepath:
            self.chart_status_label.configure(text=f"Chart saved: {filepath}")
            messagebox.showinfo("Chart Generated", f"Chart saved to:\n{filepath}")
        else:
            messagebox.showwarning("No Data", "No weight data available for this dog.")

    def _generate_overview_chart(self) -> None:
        """Generate shelter overview chart."""
        filepath = self.charts.generate_shelter_overview()
        
        if filepath:
            self.chart_status_label.configure(text=f"Overview saved: {filepath}")
            messagebox.showinfo("Chart Generated", f"Overview chart saved to:\n{filepath}")
        else:
            messagebox.showwarning("No Data", "No weight data available.")

    def _generate_fluctuation_chart(self) -> None:
        """Generate weight fluctuation trend chart."""
        filepath = self.charts.generate_weight_fluctuation_chart()
        
        if filepath:
            self.chart_status_label.configure(text=f"Fluctuation chart saved: {filepath}")
            messagebox.showinfo("Chart Generated", f"Fluctuation chart saved to:\n{filepath}")
        else:
            messagebox.showwarning("No Data", "No weight data available.")

    def _generate_weekly_charts(self) -> None:
        """Generate all weekly charts."""
        files = self.charts.generate_weekly_report(self.current_week)
        
        if files:
            messagebox.showinfo("Charts Generated", 
                                f"Generated {len(files)} charts.\n\nSaved to: {os.path.abspath('weekly_charts')}")
        else:
            messagebox.showwarning("No Data", "No data available for chart generation.")

    def _open_data_folder(self) -> None:
        """Open the folder containing the data file."""
        folder = os.path.dirname(os.path.abspath(self.db.filepath)) or "."
        os.startfile(folder) if os.name == "nt" else os.system(f'open "{folder}"')
