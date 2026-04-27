"""Tunable parameters for the dog weight tracking system."""

# Number of dogs to weigh each week
DOGS_PER_WEEK = 5

# Weight difference threshold (kg) to flag and re-add to next week's list
WEIGHT_DIFF_THRESHOLD = 2.0

# Excel file path
DATABASE_FILE = "dog_shelter_data.xlsx"

# Chart output directory
CHART_OUTPUT_DIR = "weekly_charts"
