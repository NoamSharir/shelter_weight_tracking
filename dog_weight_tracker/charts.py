"""Chart generation for weight tracking visualization."""

import os
from datetime import datetime, timedelta
from typing import Optional

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np

from config import CHART_OUTPUT_DIR
from database import DogDatabase


class ChartGenerator:
    """Generates weight tracking charts."""

    def __init__(self, db: DogDatabase):
        self.db = db
        self._ensure_output_dir()

    def _ensure_output_dir(self) -> None:
        """Create chart output directory if it doesn't exist."""
        if not os.path.exists(CHART_OUTPUT_DIR):
            os.makedirs(CHART_OUTPUT_DIR)

    def generate_dog_chart(self, dog_id: int, save: bool = True) -> Optional[plt.Figure]:
        """Generate a weight progress chart for a single dog."""
        dog = self.db.get_dog_by_id(dog_id)
        if dog is None:
            return None

        history = self.db.get_weight_history(dog_id)
        if history.empty:
            return None

        fig, ax = plt.subplots(figsize=(10, 6))
        
        dates = history["measured_date"]
        weights = history["weight_kg"]
        flagged = history["flagged"]

        # Plot line
        ax.plot(dates, weights, marker="o", linewidth=2, markersize=8, color="#2E86AB", label="Weight")
        
        # Highlight flagged points
        flagged_mask = flagged == True
        if flagged_mask.any():
            ax.scatter(dates[flagged_mask], weights[flagged_mask], 
                      color="#E94F37", s=150, zorder=5, label="Flagged", marker="^")

        # Trend line
        if len(weights) >= 2:
            x_numeric = mdates.date2num(dates)
            z = np.polyfit(x_numeric, weights, 1)
            p = np.poly1d(z)
            ax.plot(dates, p(x_numeric), "--", color="#A23B72", alpha=0.7, label="Trend")

        ax.set_xlabel("Date", fontsize=12)
        ax.set_ylabel("Weight (kg)", fontsize=12)
        ax.set_title(f"Weight History: {dog['name']}", fontsize=14, fontweight="bold")
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # Format x-axis dates
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
        plt.xticks(rotation=45)
        plt.tight_layout()

        if save:
            filepath = os.path.join(CHART_OUTPUT_DIR, f"dog_{dog_id}_{dog['name']}.png")
            fig.savefig(filepath, dpi=150)
            plt.close(fig)
            return filepath
        
        return fig

    def generate_shelter_overview(self, save: bool = True) -> Optional[plt.Figure]:
        """Generate an overview chart showing all dogs' weight trends."""
        dogs = self.db.get_all_dogs(active_only=True)
        if dogs.empty:
            return None

        fig, ax = plt.subplots(figsize=(14, 8))
        
        colors = plt.cm.tab20(np.linspace(0, 1, len(dogs)))
        
        has_data = False
        for idx, (_, dog) in enumerate(dogs.iterrows()):
            history = self.db.get_weight_history(dog["id"])
            if not history.empty:
                has_data = True
                ax.plot(history["measured_date"], history["weight_kg"], 
                       marker="o", linewidth=2, markersize=6, 
                       color=colors[idx], label=dog["name"], alpha=0.8)

        if not has_data:
            plt.close(fig)
            return None

        ax.set_xlabel("Date", fontsize=12)
        ax.set_ylabel("Weight (kg)", fontsize=12)
        ax.set_title("Shelter Weight Overview - All Dogs", fontsize=14, fontweight="bold")
        ax.legend(bbox_to_anchor=(1.05, 1), loc="upper left")
        ax.grid(True, alpha=0.3)
        
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
        plt.xticks(rotation=45)
        plt.tight_layout()

        if save:
            timestamp = datetime.now().strftime("%Y-%m-%d")
            filepath = os.path.join(CHART_OUTPUT_DIR, f"shelter_overview_{timestamp}.png")
            fig.savefig(filepath, dpi=150, bbox_inches="tight")
            plt.close(fig)
            return filepath
        
        return fig

    def generate_weekly_report(self, week_start: str) -> list[str]:
        """Generate all charts for the weekly report."""
        generated_files = []
        
        # Individual dog charts
        dogs = self.db.get_all_dogs(active_only=True)
        for _, dog in dogs.iterrows():
            filepath = self.generate_dog_chart(dog["id"], save=True)
            if filepath:
                generated_files.append(filepath)
        
        # Shelter overview
        overview_path = self.generate_shelter_overview(save=True)
        if overview_path:
            generated_files.append(overview_path)
        
        return generated_files

    def generate_weight_fluctuation_chart(self, days: int = 7, save: bool = True) -> Optional[plt.Figure]:
        """
        Generate a chart showing average weight fluctuations from the previous week.
        
        Shows the average weight change for each dog over the specified period,
        helping identify concerning trends.
        
        Args:
            days: Number of days to look back for calculating fluctuation
            save: Whether to save the chart to file
        
        Returns:
            Figure object or filepath if saved, None if no data
        """
        dogs = self.db.get_all_dogs(active_only=True)
        if dogs.empty:
            return None

        # Calculate fluctuation for each dog
        fluctuations = []
        dog_names = []
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        for _, dog in dogs.iterrows():
            history = self.db.get_weight_history(dog["id"])
            
            # Filter to recent history
            if not history.empty:
                history_recent = history[history["measured_date"] >= cutoff_date]
                
                if len(history_recent) >= 2:
                    weights = history_recent["weight_kg"].values
                    # Calculate average change between consecutive measurements
                    changes = np.diff(weights)
                    avg_fluctuation = np.mean(np.abs(changes))
                    
                    fluctuations.append(avg_fluctuation)
                    dog_names.append(dog["name"])

        if not fluctuations:
            return None

        # Create bar chart
        fig, ax = plt.subplots(figsize=(14, 8))
        
        # Color code bars: green for low fluctuation, yellow for medium, red for high
        colors = []
        threshold_yellow = 0.5
        threshold_red = 1.0
        
        for fluct in fluctuations:
            if fluct < threshold_yellow:
                colors.append("#2ECC71")  # Green
            elif fluct < threshold_red:
                colors.append("#F39C12")  # Yellow
            else:
                colors.append("#E74C3C")  # Red
        
        bars = ax.bar(range(len(dog_names)), fluctuations, color=colors, alpha=0.8, edgecolor="black", linewidth=1.5)
        
        # Add value labels on bars
        for i, (bar, value) in enumerate(zip(bars, fluctuations)):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05, 
                   f"{value:.2f}", ha="center", va="bottom", fontsize=9, fontweight="bold")
        
        ax.set_xlabel("Dog Name", fontsize=12, fontweight="bold")
        ax.set_ylabel("Average Weight Fluctuation (kg)", fontsize=12, fontweight="bold")
        ax.set_title(f"Weight Fluctuation Trends - Last {days} Days", fontsize=14, fontweight="bold")
        ax.set_xticks(range(len(dog_names)))
        ax.set_xticklabels(dog_names, rotation=45, ha="right")
        ax.grid(True, alpha=0.3, axis="y")
        
        # Add legend for color coding
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor="#2ECC71", edgecolor="black", label="Stable (< 0.5 kg)"),
            Patch(facecolor="#F39C12", edgecolor="black", label="Moderate (0.5-1.0 kg)"),
            Patch(facecolor="#E74C3C", edgecolor="black", label="High (> 1.0 kg)")
        ]
        ax.legend(handles=legend_elements, loc="upper right")
        
        plt.tight_layout()

        if save:
            timestamp = datetime.now().strftime("%Y-%m-%d")
            filepath = os.path.join(CHART_OUTPUT_DIR, f"weight_fluctuation_{timestamp}.png")
            fig.savefig(filepath, dpi=150, bbox_inches="tight")
            plt.close(fig)
            return filepath
        
        return fig
