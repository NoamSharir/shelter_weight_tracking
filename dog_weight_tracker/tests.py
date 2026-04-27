"""Comprehensive test suite for the Dog Weight Tracker application."""

import os
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import pandas as pd

# Import modules to test
from database import DogDatabase
from scheduler import WeighingScheduler
from charts import ChartGenerator
from config import DOGS_PER_WEEK, WEIGHT_DIFF_THRESHOLD


class TestDatabaseOperations:
    """Test suite for database operations."""

    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing."""
        temp_dir = tempfile.mkdtemp()
        db_path = os.path.join(temp_dir, "test_dogs.xlsx")
        db = DogDatabase(db_path)
        yield db
        # Cleanup
        if os.path.exists(db_path):
            os.remove(db_path)
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_database_initialization(self, temp_db):
        """Test that database initializes with correct sheets."""
        assert os.path.exists(temp_db.filepath)
        
        # Check that all required sheets exist
        xl_file = pd.ExcelFile(temp_db.filepath, engine="openpyxl")
        expected_sheets = {"Dogs", "WeightHistory", "Schedule", "RotationState"}
        assert expected_sheets.issubset(set(xl_file.sheet_names))

    def test_add_dog(self, temp_db):
        """Test adding a dog to the database."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        assert dog_id == 1
        
        dog = temp_db.get_dog_by_id(dog_id)
        assert dog["name"] == "Buddy"
        assert dog["breed"] == "Golden Retriever"
        assert dog["active"] == True

    def test_add_multiple_dogs(self, temp_db):
        """Test adding multiple dogs."""
        dog1_id = temp_db.add_dog("Buddy", "Golden Retriever")
        dog2_id = temp_db.add_dog("Max", "German Shepherd")
        dog3_id = temp_db.add_dog("Luna", "Husky")
        
        all_dogs = temp_db.get_all_dogs(active_only=True)
        assert len(all_dogs) == 3
        assert dog1_id == 1
        assert dog2_id == 2
        assert dog3_id == 3

    def test_remove_dog(self, temp_db):
        """Test soft-deleting a dog."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        
        # Dog should be active
        all_dogs = temp_db.get_all_dogs(active_only=True)
        assert len(all_dogs) == 1
        
        # Remove dog
        temp_db.remove_dog(dog_id)
        
        # Dog should not appear in active list
        all_dogs = temp_db.get_all_dogs(active_only=True)
        assert len(all_dogs) == 0
        
        # But should exist in inactive list
        all_dogs_inactive = temp_db.get_all_dogs(active_only=False)
        assert len(all_dogs_inactive) == 1

    def test_add_weight_record(self, temp_db):
        """Test adding weight records."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        
        temp_db.add_weight_record(dog_id, 25.5, flagged=False)
        
        history = temp_db.get_weight_history(dog_id)
        assert len(history) == 1
        assert history.iloc[0]["weight_kg"] == 25.5
        assert history.iloc[0]["flagged"] == False

    def test_weight_history(self, temp_db):
        """Test retrieving weight history."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        
        # Add multiple weight records
        temp_db.add_weight_record(dog_id, 25.0, flagged=False)
        temp_db.add_weight_record(dog_id, 26.0, flagged=False)
        temp_db.add_weight_record(dog_id, 25.5, flagged=True)
        
        history = temp_db.get_weight_history(dog_id)
        assert len(history) == 3
        assert history.iloc[-1]["weight_kg"] == 25.5

    def test_get_latest_weight(self, temp_db):
        """Test retrieving the latest weight."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        
        # No weight yet
        assert temp_db.get_latest_weight(dog_id) is None
        
        # Add weights
        temp_db.add_weight_record(dog_id, 25.0, flagged=False)
        temp_db.add_weight_record(dog_id, 26.0, flagged=False)
        temp_db.add_weight_record(dog_id, 25.5, flagged=True)
        
        latest = temp_db.get_latest_weight(dog_id)
        assert latest == 25.5

    def test_schedule_management(self, temp_db):
        """Test schedule creation and retrieval."""
        # Add dogs
        dog1_id = temp_db.add_dog("Buddy", "Golden Retriever")
        dog2_id = temp_db.add_dog("Max", "German Shepherd")
        dog3_id = temp_db.add_dog("Luna", "Husky")
        
        # Set schedule
        week_start = "2024-01-01"
        temp_db.set_schedule([dog1_id, dog2_id], week_start)
        
        schedule = temp_db.get_current_schedule(week_start)
        assert len(schedule) == 2
        assert dog1_id in schedule["dog_id"].values
        assert dog2_id in schedule["dog_id"].values

    def test_mark_weighing_complete(self, temp_db):
        """Test marking a weighing as completed."""
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        week_start = "2024-01-01"
        
        temp_db.set_schedule([dog_id], week_start)
        
        schedule = temp_db.get_current_schedule(week_start)
        assert schedule.iloc[0]["completed"] == False
        
        temp_db.mark_weighing_complete(dog_id, week_start)
        
        schedule = temp_db.get_current_schedule(week_start)
        assert schedule.iloc[0]["completed"] == True

    def test_rotation_state(self, temp_db):
        """Test rotation state management."""
        state = {"last_index": 5, "timestamp": "2024-01-01"}
        temp_db.set_rotation_state(state)
        
        retrieved = temp_db.get_rotation_state()
        assert retrieved["last_index"] == 5
        assert retrieved["timestamp"] == "2024-01-01"

    def test_dogs_never_weighed(self, temp_db):
        """Test retrieving dogs that have never been weighed."""
        # Add 5 dogs, no weights
        for i in range(5):
            temp_db.add_dog(f"Dog {i+1}", "Mixed")
        
        never_weighed = temp_db.get_dogs_never_weighed()
        assert len(never_weighed) == 5

    def test_dogs_never_scheduled(self, temp_db):
        """Test retrieving dogs that have never been scheduled."""
        # Add 5 dogs, no schedule
        for i in range(5):
            temp_db.add_dog(f"Dog {i+1}", "Mixed")
        
        never_scheduled = temp_db.get_dogs_never_scheduled()
        assert len(never_scheduled) == 5

    def test_get_all_incomplete(self, temp_db):
        """Test retrieving all dogs with incomplete weeks."""
        # Add 5 dogs
        dog_ids = []
        for i in range(5):
            dog_id = temp_db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
        
        # Schedule them for week 1
        week1 = "2024-01-01"
        temp_db.set_schedule(dog_ids, week1)
        
        # Mark some complete, leave some incomplete
        temp_db.mark_weighing_complete(dog_ids[0], week1)
        temp_db.mark_weighing_complete(dog_ids[1], week1)
        # dog_ids[2:5] left incomplete
        
        # Get all incomplete
        incomplete = temp_db.get_all_incomplete()
        assert len(incomplete) == 3
        assert dog_ids[2] in incomplete
        assert dog_ids[3] in incomplete
        assert dog_ids[4] in incomplete

    def test_add_to_schedule(self, temp_db):
        """Test manually adding a dog to the schedule."""
        # Add a dog
        dog_id = temp_db.add_dog("Buddy", "Golden Retriever")
        
        week_start = "2024-01-01"
        
        # Check initial schedule is empty
        initial_schedule = temp_db.get_current_schedule(week_start)
        assert len(initial_schedule) == 0
        
        # Add to schedule
        temp_db.add_to_schedule(dog_id, week_start)
        
        # Check schedule now contains the dog
        updated_schedule = temp_db.get_current_schedule(week_start)
        assert len(updated_schedule) == 1
        assert updated_schedule.iloc[0]["dog_id"] == dog_id
        assert updated_schedule.iloc[0]["manually_added"] == True
        assert updated_schedule.iloc[0]["completed"] == False
        
        # Try to add the same dog again (should not duplicate)
        temp_db.add_to_schedule(dog_id, week_start)
        
        # Schedule should still have only 1 entry
        final_schedule = temp_db.get_current_schedule(week_start)
        assert len(final_schedule) == 1


class TestScheduler:
    """Test suite for scheduling logic."""

    @pytest.fixture
    def scheduler_setup(self):
        """Set up scheduler with test database."""
        temp_dir = tempfile.mkdtemp()
        db_path = os.path.join(temp_dir, "test_scheduler.xlsx")
        db = DogDatabase(db_path)
        scheduler = WeighingScheduler(db)
        yield db, scheduler
        # Cleanup
        if os.path.exists(db_path):
            os.remove(db_path)
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_week_start_calculation(self, scheduler_setup):
        """Test week start calculation."""
        db, scheduler = scheduler_setup
        
        # Create a specific date (Friday, January 5, 2024)
        test_date = datetime(2024, 1, 5)
        week_start = scheduler.get_week_start(test_date)
        
        # Should return Monday of that week (January 1, 2024)
        expected = "2024-01-01"
        assert week_start == expected

    def test_previous_week_calculation(self, scheduler_setup):
        """Test previous week calculation."""
        db, scheduler = scheduler_setup
        
        current_week = "2024-01-08"
        previous_week = scheduler.get_previous_week_start(current_week)
        
        assert previous_week == "2024-01-01"

    def test_generate_schedule_with_no_dogs(self, scheduler_setup):
        """Test schedule generation with no dogs."""
        db, scheduler = scheduler_setup
        
        schedule = scheduler.generate_weekly_schedule()
        assert schedule == []

    def test_generate_schedule_basic(self, scheduler_setup):
        """Test basic schedule generation."""
        db, scheduler = scheduler_setup
        
        # Add 5 dogs
        for i in range(5):
            db.add_dog(f"Dog {i+1}", "Mixed")
        
        week_start = "2024-01-01"
        schedule = scheduler.generate_weekly_schedule(week_start)
        
        assert len(schedule) == DOGS_PER_WEEK
        assert all("dog_id" in item for item in schedule)
        assert all("name" in item for item in schedule)

    def test_generate_schedule_respects_limit(self, scheduler_setup):
        """Test that schedule respects DOGS_PER_WEEK limit."""
        db, scheduler = scheduler_setup
        
        # Add more dogs than DOGS_PER_WEEK
        num_dogs = DOGS_PER_WEEK + 5
        for i in range(num_dogs):
            db.add_dog(f"Dog {i+1}", "Mixed")
        
        schedule = scheduler.generate_weekly_schedule()
        
        assert len(schedule) == DOGS_PER_WEEK

    def test_carryover_priority(self, scheduler_setup):
        """Test that incomplete dogs from previous week get priority."""
        db, scheduler = scheduler_setup
        
        # Add 10 dogs
        dog_ids = []
        for i in range(10):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
        
        # Create previous week schedule with some unweighed
        prev_week = "2024-01-01"
        db.set_schedule(dog_ids[:3], prev_week)  # Only 3 dogs scheduled
        # Mark 2 as complete, leave 1 incomplete
        db.mark_weighing_complete(dog_ids[0], prev_week)
        db.mark_weighing_complete(dog_ids[1], prev_week)
        # dog_ids[2] left incomplete
        
        # Current week
        curr_week = "2024-01-08"
        schedule = scheduler.generate_weekly_schedule(curr_week)
        
        # The 1 unweighed dog should be in this week's schedule
        scheduled_ids = [item["dog_id"] for item in schedule]
        assert dog_ids[2] in scheduled_ids  # The unweighed one

    def test_never_weighed_priority(self, scheduler_setup):
        """Test that dogs never weighed are prioritized."""
        db, scheduler = scheduler_setup
        
        # Add 10 dogs but only weight some
        dog_ids = []
        for i in range(10):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
        
        # Only add weights for first 3 dogs
        for i in range(3):
            db.add_weight_record(dog_ids[i], 25.0 + i * 0.5, flagged=False)
        
        # Generate schedule
        schedule = scheduler.generate_weekly_schedule()
        scheduled_ids = [item["dog_id"] for item in schedule]
        
        # At least some of the never-weighed dogs should be in schedule
        never_weighed_ids = dog_ids[3:]  # Dogs 4-10 never weighed
        weighed_count = sum(1 for d in never_weighed_ids if d in scheduled_ids)
        assert weighed_count >= 1, "At least one never-weighed dog should be scheduled"

    def test_flagged_dogs_priority(self, scheduler_setup):
        """Test that flagged dogs get scheduled."""
        db, scheduler = scheduler_setup
        
        # Add 10 dogs with weight history
        dog_ids = []
        for i in range(10):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
            # Add weight records
            db.add_weight_record(dog_id, 25.0, flagged=False)
        
        # Add a significant weight change for dog 5
        db.add_weight_record(dog_ids[4], 25.0 + WEIGHT_DIFF_THRESHOLD + 1, flagged=True)
        
        schedule = scheduler.generate_weekly_schedule()
        scheduled_ids = [item["dog_id"] for item in schedule]
        
        # Dog 5 should be in schedule and flagged
        assert dog_ids[4] in scheduled_ids
        flagged_item = next(item for item in schedule if item["dog_id"] == dog_ids[4])
        assert flagged_item["flagged"] == True

    def test_round_robin_rotation(self, scheduler_setup):
        """Test that rotation doesn't always use same dogs."""
        db, scheduler = scheduler_setup
        
        # Add 15 dogs (3 weeks worth with DOGS_PER_WEEK=5)
        dog_ids = []
        for i in range(15):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
        
        # Generate schedules for 3 consecutive weeks
        week1_start = "2024-01-01"
        week2_start = "2024-01-08"
        week3_start = "2024-01-15"
        
        schedule1 = scheduler.generate_weekly_schedule(week1_start)
        schedule2 = scheduler.generate_weekly_schedule(week2_start)
        schedule3 = scheduler.generate_weekly_schedule(week3_start)
        
        ids1 = set(item["dog_id"] for item in schedule1)
        ids2 = set(item["dog_id"] for item in schedule2)
        ids3 = set(item["dog_id"] for item in schedule3)
        
        # All weeks should have DOGS_PER_WEEK dogs
        assert len(ids1) == DOGS_PER_WEEK
        assert len(ids2) == DOGS_PER_WEEK
        assert len(ids3) == DOGS_PER_WEEK
        
        # Ideally, not all dogs should be the same
        # (though with small numbers there might be some overlap)
        all_scheduled = ids1 | ids2 | ids3
        assert len(all_scheduled) > DOGS_PER_WEEK  # More dogs than one week

    def test_record_weight(self, scheduler_setup):
        """Test weight recording and flagging."""
        db, scheduler = scheduler_setup
        
        dog_id = db.add_dog("Buddy", "Golden Retriever")
        week_start = "2024-01-01"
        
        # First weight
        result = scheduler.record_weight(dog_id, 25.0, week_start)
        assert result["previous_weight"] is None
        assert result["flagged"] == False
        
        # Second weight - no significant change
        result = scheduler.record_weight(dog_id, 25.5, week_start)
        assert result["previous_weight"] == 25.0
        assert abs(result["difference"] - 0.5) < 0.01
        assert result["flagged"] == False
        
        # Third weight - significant change
        result = scheduler.record_weight(dog_id, 25.0 + WEIGHT_DIFF_THRESHOLD + 1, week_start)
        assert result["previous_weight"] == 25.5
        assert result["flagged"] == True

    def test_manual_add_to_schedule(self, scheduler_setup):
        """Test manually adding a dog to the schedule."""
        db, scheduler = scheduler_setup
        
        # Add a dog
        dog_id = db.add_dog("Buddy", "Golden Retriever")
        
        # Get current week
        week_start = scheduler.get_week_start()
        
        # Check initial schedule is empty
        initial_schedule = db.get_current_schedule(week_start)
        assert len(initial_schedule) == 0
        
        # Manually add the dog
        success = scheduler.add_dog_to_schedule(dog_id, week_start)
        assert success == True
        
        # Check schedule now contains the dog
        updated_schedule = db.get_current_schedule(week_start)
        assert len(updated_schedule) == 1
        assert updated_schedule.iloc[0]["dog_id"] == dog_id
        assert updated_schedule.iloc[0]["manually_added"] == True
        assert updated_schedule.iloc[0]["completed"] == False
        
        # Try to add the same dog again (should not duplicate)
        success2 = scheduler.add_dog_to_schedule(dog_id, week_start)
        assert success2 == True  # Still returns True
        
        # Schedule should still have only 1 entry
        final_schedule = db.get_current_schedule(week_start)
        assert len(final_schedule) == 1
        
        # Try to add inactive dog (should fail)
        db.deactivate_dog(dog_id)
        success3 = scheduler.add_dog_to_schedule(dog_id, week_start)
        assert success3 == False
        
        # Schedule should still have only 1 entry
        final_schedule2 = db.get_current_schedule(week_start)
        assert len(final_schedule2) == 1


class TestChartGeneration:
    """Test suite for chart generation."""

    @pytest.fixture
    def chart_setup(self):
        """Set up chart generator with test database."""
        temp_dir = tempfile.mkdtemp()
        db_path = os.path.join(temp_dir, "test_charts.xlsx")
        chart_dir = os.path.join(temp_dir, "charts")
        
        db = DogDatabase(db_path)
        
        # Monkey-patch CHART_OUTPUT_DIR for testing
        import charts as charts_module
        original_dir = charts_module.CHART_OUTPUT_DIR
        charts_module.CHART_OUTPUT_DIR = chart_dir
        
        generator = ChartGenerator(db)
        
        yield db, generator, chart_dir
        
        # Cleanup
        charts_module.CHART_OUTPUT_DIR = original_dir
        if os.path.exists(chart_dir):
            shutil.rmtree(chart_dir, ignore_errors=True)
        if os.path.exists(db_path):
            os.remove(db_path)
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_chart_output_directory_creation(self, chart_setup):
        """Test that chart output directory is created."""
        db, generator, chart_dir = chart_setup
        assert os.path.exists(chart_dir)

    def test_generate_dog_chart_no_data(self, chart_setup):
        """Test generating chart for dog with no data."""
        db, generator, chart_dir = chart_setup
        
        # Add dog but no weight data
        dog_id = db.add_dog("Buddy", "Golden Retriever")
        
        result = generator.generate_dog_chart(dog_id, save=True)
        assert result is None

    def test_generate_dog_chart_with_data(self, chart_setup):
        """Test generating chart for dog with weight data."""
        db, generator, chart_dir = chart_setup
        
        dog_id = db.add_dog("Buddy", "Golden Retriever")
        
        # Add weight history
        for i in range(5):
            weight = 25.0 + (i * 0.5)
            db.add_weight_record(dog_id, weight, flagged=(i % 2 == 0))
        
        result = generator.generate_dog_chart(dog_id, save=True)
        
        # Should return filepath and file should exist
        assert result is not None
        assert isinstance(result, str)
        assert os.path.exists(result)
        assert "dog_" in result

    def test_generate_shelter_overview_no_data(self, chart_setup):
        """Test generating overview with no dogs."""
        db, generator, chart_dir = chart_setup
        
        result = generator.generate_shelter_overview(save=True)
        assert result is None

    def test_generate_shelter_overview_with_data(self, chart_setup):
        """Test generating overview with multiple dogs."""
        db, generator, chart_dir = chart_setup
        
        # Add multiple dogs with data
        for dog_num in range(3):
            dog_id = db.add_dog(f"Dog {dog_num+1}", "Mixed")
            for i in range(4):
                weight = 25.0 + (i * 0.3)
                db.add_weight_record(dog_id, weight, flagged=False)
        
        result = generator.generate_shelter_overview(save=True)
        
        assert result is not None
        assert isinstance(result, str)
        assert os.path.exists(result)
        assert "shelter_overview" in result

    def test_generate_fluctuation_chart_no_data(self, chart_setup):
        """Test generating fluctuation chart with no data."""
        db, generator, chart_dir = chart_setup
        
        result = generator.generate_weight_fluctuation_chart(save=True)
        assert result is None

    def test_generate_fluctuation_chart_with_data(self, chart_setup):
        """Test generating fluctuation chart with dog data."""
        db, generator, chart_dir = chart_setup
        
        # Add dogs with varying fluctuation patterns
        # Dog 1: stable weight
        dog1_id = db.add_dog("Stable Dog", "Mixed")
        for i in range(4):
            db.add_weight_record(dog1_id, 25.0 + (i * 0.1), flagged=False)
        
        # Dog 2: moderate fluctuation
        dog2_id = db.add_dog("Moderate Dog", "Mixed")
        weights = [25.0, 25.8, 24.9, 26.2, 25.0]
        for w in weights:
            db.add_weight_record(dog2_id, w, flagged=False)
        
        # Dog 3: high fluctuation
        dog3_id = db.add_dog("Unstable Dog", "Mixed")
        weights = [25.0, 27.0, 24.0, 28.0, 23.0]
        for w in weights:
            db.add_weight_record(dog3_id, w, flagged=False)
        
        result = generator.generate_weight_fluctuation_chart(save=True)
        
        assert result is not None
        assert isinstance(result, str)
        assert os.path.exists(result)
        assert "weight_fluctuation" in result

    def test_generate_weekly_report(self, chart_setup):
        """Test generating complete weekly report."""
        db, generator, chart_dir = chart_setup
        
        # Add multiple dogs with data
        dog_ids = []
        for dog_num in range(3):
            dog_id = db.add_dog(f"Dog {dog_num+1}", "Mixed")
            dog_ids.append(dog_id)
            for i in range(3):
                weight = 25.0 + (i * 0.2)
                db.add_weight_record(dog_id, weight, flagged=False)
        
        week_start = "2024-01-01"
        files = generator.generate_weekly_report(week_start)
        
        # Should generate individual charts + overview
        assert len(files) >= 2  # At least 3 individual + 1 overview = 4, but could vary
        assert all(os.path.exists(f) for f in files)


class TestIntegration:
    """Integration tests combining multiple components."""

    @pytest.fixture
    def integration_setup(self):
        """Set up full system for integration testing."""
        temp_dir = tempfile.mkdtemp()
        db_path = os.path.join(temp_dir, "test_integration.xlsx")
        chart_dir = os.path.join(temp_dir, "charts")
        
        db = DogDatabase(db_path)
        scheduler = WeighingScheduler(db)
        
        # Monkey-patch for charts
        import charts as charts_module
        original_dir = charts_module.CHART_OUTPUT_DIR
        charts_module.CHART_OUTPUT_DIR = chart_dir
        
        generator = ChartGenerator(db)
        
        yield db, scheduler, generator, chart_dir
        
        charts_module.CHART_OUTPUT_DIR = original_dir
        if os.path.exists(chart_dir):
            shutil.rmtree(chart_dir, ignore_errors=True)
        if os.path.exists(db_path):
            os.remove(db_path)
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_full_weekly_workflow(self, integration_setup):
        """Test a complete weekly workflow."""
        db, scheduler, generator, chart_dir = integration_setup
        
        # Setup: Add 10 dogs
        dog_ids = []
        for i in range(10):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
            # Add initial weights
            db.add_weight_record(dog_id, 25.0 + i * 0.5, flagged=False)
        
        # Week 1: Generate schedule
        week1_start = "2024-01-01"
        schedule1 = scheduler.generate_weekly_schedule(week1_start)
        
        assert len(schedule1) == DOGS_PER_WEEK
        
        # Record weights for week 1
        for i, item in enumerate(schedule1):
            weight = 25.0 + (i * 0.3)
            scheduler.record_weight(item["dog_id"], weight, week1_start)
        
        # Generate charts for week 1
        charts1 = generator.generate_weekly_report(week1_start)
        assert len(charts1) >= 2
        
        # Week 2: Generate new schedule (should include unweighed dogs)
        week2_start = "2024-01-08"
        schedule2 = scheduler.generate_weekly_schedule(week2_start)
        
        assert len(schedule2) == DOGS_PER_WEEK
        
        # At least some should be different from week 1
        ids1 = set(item["dog_id"] for item in schedule1)
        ids2 = set(item["dog_id"] for item in schedule2)
        assert ids1 != ids2

    def test_flagging_system(self, integration_setup):
        """Test that weight changes are properly flagged and scheduled."""
        db, scheduler, generator, chart_dir = integration_setup
        
        # Add dog
        dog_id = db.add_dog("Buddy", "Golden Retriever")
        
        # Week 1: Add to schedule and record weight
        week1_start = "2024-01-01"
        db.set_schedule([dog_id], week1_start)
        
        result = scheduler.record_weight(dog_id, 25.0, week1_start)
        assert result["flagged"] == False
        
        # Week 2: Record significant weight change
        week2_start = "2024-01-08"
        result = scheduler.record_weight(
            dog_id, 
            25.0 + WEIGHT_DIFF_THRESHOLD + 0.5, 
            week2_start
        )
        assert result["flagged"] == True
        
        # Generate new schedule - should include flagged dog
        schedule = scheduler.generate_weekly_schedule(week2_start)
        scheduled_ids = [item["dog_id"] for item in schedule]
        assert dog_id in scheduled_ids
        
        flagged_item = next(item for item in schedule if item["dog_id"] == dog_id)
        assert flagged_item["flagged"] == True

    def test_unweighed_dogs_carryover(self, integration_setup):
        """Test that dogs scheduled but not weighed carry over to next week (CRITICAL FIX)."""
        db, scheduler, generator, chart_dir = integration_setup
        
        # Add 10 dogs
        dog_ids = []
        for i in range(10):
            dog_id = db.add_dog(f"Dog {i+1}", "Mixed")
            dog_ids.append(dog_id)
            # Add initial weights
            db.add_weight_record(dog_id, 25.0 + i * 0.5, flagged=False)
        
        # Week 1: Schedule 5 dogs
        week1_start = "2024-01-01"
        schedule1 = scheduler.generate_weekly_schedule(week1_start)
        week1_dogs = [item["dog_id"] for item in schedule1]
        assert len(week1_dogs) == 5
        
        # Record weights for ONLY 3 of them (2 left unweighed)
        for i in range(3):
            scheduler.record_weight(week1_dogs[i], 25.0 + i * 0.1, week1_start)
        
        # Week 2: Generate new schedule
        week2_start = "2024-01-08"
        schedule2 = scheduler.generate_weekly_schedule(week2_start)
        week2_dogs = [item["dog_id"] for item in schedule2]
        
        # The 2 unweighed dogs from week 1 MUST be in week 2 schedule
        unweighed_from_week1 = week1_dogs[3:]  # The 2 dogs not weighed
        assert unweighed_from_week1[0] in week2_dogs, "First unweighed dog should be in next week"
        assert unweighed_from_week1[1] in week2_dogs, "Second unweighed dog should be in next week"
        
        # Verify they're marked as carryover
        for item in schedule2:
            if item["dog_id"] in unweighed_from_week1:
                assert item["carryover"] == True, f"Dog {item['dog_id']} should be marked as carryover"


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
