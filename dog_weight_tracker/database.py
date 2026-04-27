"""Excel-based database management for dog records and weight history."""

import os
from datetime import datetime
from typing import Optional

import pandas as pd

from config import DATABASE_FILE


class DogDatabase:
    """Manages dog records and weight history using Excel files."""

    def __init__(self, filepath: str = DATABASE_FILE):
        self.filepath = filepath
        self._initialize_database()

    def _initialize_database(self) -> None:
        """Create Excel file with required sheets if it doesn't exist."""
        if not os.path.exists(self.filepath):
            # Dogs sheet: id, name, breed, active
            dogs_df = pd.DataFrame(columns=["id", "name", "breed", "active"])
            
            # Weight history: dog_id, weight_kg, measured_date, flagged
            weights_df = pd.DataFrame(columns=["dog_id", "weight_kg", "measured_date", "flagged"])
            
            # Weekly schedule: dog_id, week_start, completed, manually_added
            schedule_df = pd.DataFrame(columns=["dog_id", "week_start", "completed", "manually_added"])
            
            # Rotation state: key, value
            state_df = pd.DataFrame(columns=["key", "value"])
            
            with pd.ExcelWriter(self.filepath, engine="openpyxl") as writer:
                dogs_df.to_excel(writer, sheet_name="Dogs", index=False)
                weights_df.to_excel(writer, sheet_name="WeightHistory", index=False)
                schedule_df.to_excel(writer, sheet_name="Schedule", index=False)
                state_df.to_excel(writer, sheet_name="RotationState", index=False)

    def _read_sheet(self, sheet_name: str) -> pd.DataFrame:
        """Read a sheet from the Excel file."""
        return pd.read_excel(self.filepath, sheet_name=sheet_name)

    def _write_sheet(self, df: pd.DataFrame, sheet_name: str) -> None:
        """Write a DataFrame to a specific sheet, preserving other sheets."""
        with pd.ExcelFile(self.filepath, engine="openpyxl") as xls:
            sheets = {name: pd.read_excel(xls, sheet_name=name) for name in xls.sheet_names}
        
        sheets[sheet_name] = df
        
        with pd.ExcelWriter(self.filepath, engine="openpyxl") as writer:
            for name, data in sheets.items():
                data.to_excel(writer, sheet_name=name, index=False)

    # --- Dog Management ---

    def get_all_dogs(self, active_only: bool = True) -> pd.DataFrame:
        """Get all dogs, optionally filtering for active only."""
        dogs = self._read_sheet("Dogs")
        if active_only and not dogs.empty:
            dogs = dogs[dogs["active"] == True]
        return dogs

    def add_dog(self, name: str, breed: str = "") -> int:
        """Add a new dog and return its ID."""
        dogs = self._read_sheet("Dogs")
        new_id = 1 if dogs.empty else dogs["id"].max() + 1
        
        new_row = pd.DataFrame([{
            "id": new_id,
            "name": name,
            "breed": breed,
            "active": True
        }])
        
        dogs = pd.concat([dogs, new_row], ignore_index=True)
        self._write_sheet(dogs, "Dogs")
        return new_id

    def remove_dog(self, dog_id: int) -> bool:
        """Mark a dog as inactive (soft delete)."""
        dogs = self._read_sheet("Dogs")
        if dog_id in dogs["id"].values:
            dogs.loc[dogs["id"] == dog_id, "active"] = False
            self._write_sheet(dogs, "Dogs")
            return True
        return False

    def get_dog_by_id(self, dog_id: int) -> Optional[pd.Series]:
        """Get a single dog by ID."""
        dogs = self._read_sheet("Dogs")
        match = dogs[dogs["id"] == dog_id]
        return match.iloc[0] if not match.empty else None

    # --- Weight History ---

    def add_weight_record(self, dog_id: int, weight_kg: float, flagged: bool = False) -> None:
        """Add a weight measurement for a dog."""
        weights = self._read_sheet("WeightHistory")
        
        new_row = pd.DataFrame([{
            "dog_id": dog_id,
            "weight_kg": weight_kg,
            "measured_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "flagged": flagged
        }])
        
        weights = pd.concat([weights, new_row], ignore_index=True)
        self._write_sheet(weights, "WeightHistory")

    def get_weight_history(self, dog_id: int) -> pd.DataFrame:
        """Get all weight records for a specific dog."""
        weights = self._read_sheet("WeightHistory")
        history = weights[weights["dog_id"] == dog_id].copy()
        if not history.empty:
            history["measured_date"] = pd.to_datetime(history["measured_date"])
            history = history.sort_values("measured_date")
        return history

    def get_latest_weight(self, dog_id: int) -> Optional[float]:
        """Get the most recent weight for a dog."""
        history = self.get_weight_history(dog_id)
        return history.iloc[-1]["weight_kg"] if not history.empty else None

    def get_all_weight_history(self) -> pd.DataFrame:
        """Get complete weight history for all dogs."""
        weights = self._read_sheet("WeightHistory")
        if not weights.empty:
            weights["measured_date"] = pd.to_datetime(weights["measured_date"])
        return weights

    # --- Schedule Management ---

    def get_current_schedule(self, week_start: str) -> pd.DataFrame:
        """Get the weighing schedule for a specific week."""
        schedule = self._read_sheet("Schedule")
        return schedule[schedule["week_start"] == week_start]

    def set_schedule(self, dog_ids: list[int], week_start: str, manually_added: list[int] = None) -> None:
        """Set the weighing schedule for a week."""
        manually_added = manually_added or []
        schedule = self._read_sheet("Schedule")
        
        # Remove existing entries for this week
        schedule = schedule[schedule["week_start"] != week_start]
        
        # Add new entries
        new_rows = pd.DataFrame([{
            "dog_id": dog_id,
            "week_start": week_start,
            "completed": False,
            "manually_added": dog_id in manually_added
        } for dog_id in dog_ids])
        
        schedule = pd.concat([schedule, new_rows], ignore_index=True)
        self._write_sheet(schedule, "Schedule")

    def mark_weighing_complete(self, dog_id: int, week_start: str) -> None:
        """Mark a dog's weighing as completed for the week."""
        schedule = self._read_sheet("Schedule")
        mask = (schedule["dog_id"] == dog_id) & (schedule["week_start"] == week_start)
        schedule.loc[mask, "completed"] = True
        self._write_sheet(schedule, "Schedule")

    def add_to_schedule(self, dog_id: int, week_start: str) -> None:
        """Manually add a dog to the current week's schedule."""
        schedule = self._read_sheet("Schedule")
        
        # Check if already in schedule
        existing = schedule[(schedule["dog_id"] == dog_id) & (schedule["week_start"] == week_start)]
        if not existing.empty:
            return
        
        new_row = pd.DataFrame([{
            "dog_id": dog_id,
            "week_start": week_start,
            "completed": False,
            "manually_added": True
        }])
        
        schedule = pd.concat([schedule, new_row], ignore_index=True)
        self._write_sheet(schedule, "Schedule")

    def get_incomplete_from_week(self, week_start: str) -> list[int]:
        """Get dog IDs that weren't weighed in a given week."""
        schedule = self._read_sheet("Schedule")
        incomplete = schedule[(schedule["week_start"] == week_start) & (schedule["completed"] == False)]
        return incomplete["dog_id"].tolist()

    def get_all_incomplete(self) -> list[int]:
        """Get ALL dog IDs that have scheduled but not completed weeks (across all weeks)."""
        schedule = self._read_sheet("Schedule")
        if schedule.empty:
            return []
        incomplete = schedule[schedule["completed"] == False]
        return incomplete["dog_id"].unique().tolist()

    def get_dogs_never_weighed(self) -> list[int]:
        """Get dog IDs that have no weight records at all."""
        dogs = self.get_all_dogs(active_only=True)
        weights = self._read_sheet("WeightHistory")
        
        if dogs.empty:
            return []
        
        all_dog_ids = dogs["id"].tolist()
        weighed_dog_ids = weights["dog_id"].unique().tolist() if not weights.empty else []
        
        return [d for d in all_dog_ids if d not in weighed_dog_ids]

    def get_dogs_never_scheduled(self) -> list[int]:
        """Get dog IDs that have never been on any schedule."""
        dogs = self.get_all_dogs(active_only=True)
        schedule = self._read_sheet("Schedule")
        
        if dogs.empty:
            return []
        
        all_dog_ids = dogs["id"].tolist()
        scheduled_dog_ids = schedule["dog_id"].unique().tolist() if not schedule.empty else []
        
        return [d for d in all_dog_ids if d not in scheduled_dog_ids]

    # --- Rotation State Management ---

    def get_rotation_state(self) -> dict:
        """Get the rotation state dictionary."""
        try:
            state_df = self._read_sheet("RotationState")
            if state_df.empty:
                return {}
            return dict(zip(state_df["key"], state_df["value"]))
        except Exception:
            return {}

    def set_rotation_state(self, state_dict: dict) -> None:
        """Set the rotation state from a dictionary."""
        state_df = pd.DataFrame([{"key": k, "value": v} for k, v in state_dict.items()])
        self._write_sheet(state_df, "RotationState")
