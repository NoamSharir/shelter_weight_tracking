"""Entry point for the Dog Weight Tracker application."""

import tkinter as tk
from ui import DogWeightTrackerApp


def main():
    """Launch the application."""
    root = tk.Tk()
    app = DogWeightTrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
