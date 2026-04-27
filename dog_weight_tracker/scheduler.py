"""Weighing rotation and scheduling logic."""

from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

from config import DOGS_PER_WEEK, WEIGHT_DIFF_THRESHOLD
from database import DogDatabase


class WeighingScheduler:
    """Manages the weekly weighing rotation."""

    def __init__(self, db: DogDatabase):
        self.db = db
        self._rotation_index_key = "last_rotation_index"

    def get_week_start(self, date: Optional[datetime] = None) -> str:
        """Get the Monday of the week for a given date."""
        date = date or datetime.now()
        monday = date - timedelta(days=date.weekday())
        return monday.strftime("%Y-%m-%d")

    def get_previous_week_start(self, week_start: str) -> str:
        """Get the start of the previous week."""
        date = datetime.strptime(week_start, "%Y-%m-%d")
        previous = date - timedelta(days=7)
        return previous.strftime("%Y-%m-%d")

    def generate_weekly_schedule(self, week_start: Optional[str] = None) -> list[dict]:
        """
        Generate the weighing schedule for a week.
        
        Priority:
        1. All dogs with incomplete weeks (not yet weighed)
        2. Dogs never weighed before
        3. Dogs flagged for significant weight change
        4. Round-robin rotation through remaining dogs
        
        Uses a rotation index stored in the database to ensure fair rotation.
        """
        week_start = week_start or self.get_week_start()
        previous_week = self.get_previous_week_start(week_start)
        
        all_dogs = self.db.get_all_dogs(active_only=True)
        if all_dogs.empty:
            return []

        dog_ids = sorted(all_dogs["id"].tolist())  # Sort for consistent rotation
        schedule_ids = []
        flagged_ids = []

        # 1. Add ALL dogs with incomplete scheduled weeks (highest priority - must be included first)
        all_incomplete = self.db.get_all_incomplete()
        for dog_id in all_incomplete:
            if dog_id in dog_ids and dog_id not in schedule_ids and len(schedule_ids) < DOGS_PER_WEEK:
                schedule_ids.append(dog_id)

        # 2. Add dogs that have never been weighed
        never_weighed = self.db.get_dogs_never_weighed()
        for dog_id in never_weighed:
            if dog_id in dog_ids and dog_id not in schedule_ids and len(schedule_ids) < DOGS_PER_WEEK:
                schedule_ids.append(dog_id)

        # 3. Add dogs never scheduled (they've been missed)
        never_scheduled = self.db.get_dogs_never_scheduled()
        for dog_id in never_scheduled:
            if dog_id in dog_ids and dog_id not in schedule_ids and len(schedule_ids) < DOGS_PER_WEEK:
                schedule_ids.append(dog_id)

        # 4. Check for flagged dogs (significant weight changes)
        if len(schedule_ids) < DOGS_PER_WEEK:
            weights = self.db.get_all_weight_history()
            for dog_id in dog_ids:

                if dog_id in schedule_ids:
                    continue  # Already on schedule
                dog_weights = weights[weights["dog_id"] == dog_id].sort_values("measured_date")
                if len(dog_weights) >= 2:
                    last_two = dog_weights.tail(2)["weight_kg"].values
                    diff = abs(last_two[1] - last_two[0])
                    if diff >= WEIGHT_DIFF_THRESHOLD and len(schedule_ids) < DOGS_PER_WEEK:
                        flagged_ids.append(dog_id)
                        schedule_ids.append(dog_id)

        # 5. Fill remaining slots with fair round-robin rotation
        remaining_slots = DOGS_PER_WEEK - len(schedule_ids)
        if remaining_slots > 0:
            # Get last rotation index
            rotation_state = self.db.get_rotation_state()
            last_rotation_index = rotation_state.get("last_index", -1)
            
            # Candidates for rotation (not already scheduled)
            rotation_candidates = [d for d in dog_ids if d not in schedule_ids]
            
            if rotation_candidates:
                # Start from where we left off
                start_pos = (last_rotation_index + 1) % len(dog_ids)
                
                # Collect dogs in rotation order
                collected = 0
                checks = 0
                max_checks = len(dog_ids) * 2  # Prevent infinite loops
                
                while collected < remaining_slots and checks < max_checks:
                    candidate = dog_ids[start_pos % len(dog_ids)]
                    if candidate not in schedule_ids:
                        schedule_ids.append(candidate)
                        collected += 1
                    start_pos += 1
                    checks += 1
                
                # Store the new rotation index
                new_index = (start_pos - 1) % len(dog_ids)
                self.db.set_rotation_state({"last_index": new_index})

        # Build schedule with metadata
        all_incomplete = self.db.get_all_incomplete()  # ALL incomplete dogs across all weeks
        schedule = []
        for dog_id in schedule_ids[:DOGS_PER_WEEK]:
            dog = self.db.get_dog_by_id(dog_id)
            is_carryover = dog_id in all_incomplete  # Mark as carryover if they have any incomplete weeks
            schedule.append({
                "dog_id": dog_id,
                "name": dog["name"] if dog is not None else "Unknown",
                "flagged": dog_id in flagged_ids,
                "carryover": is_carryover
            })

        # Save to database
        self.db.set_schedule(schedule_ids[:DOGS_PER_WEEK], week_start)
        
        return schedule

    def record_weight(self, dog_id: int, weight_kg: float, week_start: Optional[str] = None) -> dict:
        """
        Record a weight measurement and return status.
        
        Returns dict with:
        - flagged: True if weight change exceeds threshold
        - previous_weight: Last recorded weight (if any)
        - difference: Weight change from previous
        """
        week_start = week_start or self.get_week_start()
        
        previous_weight = self.db.get_latest_weight(dog_id)
        flagged = False
        difference = None
        
        if previous_weight is not None:
            difference = weight_kg - previous_weight
            if abs(difference) >= WEIGHT_DIFF_THRESHOLD:
                flagged = True

        self.db.add_weight_record(dog_id, weight_kg, flagged)
        self.db.mark_weighing_complete(dog_id, week_start)
        
        return {
            "flagged": flagged,
            "previous_weight": previous_weight,
            "difference": difference
        }

    def add_dog_to_schedule(self, dog_id: int, week_start: Optional[str] = None) -> bool:
        """Manually add a dog to the current week's schedule."""
        week_start = week_start or self.get_week_start()
        dog = self.db.get_dog_by_id(dog_id)
        if dog is not None and dog["active"]:
            self.db.add_to_schedule(dog_id, week_start)
            return True
        return False
