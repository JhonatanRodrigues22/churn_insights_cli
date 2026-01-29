import os
import sys

# Garante que o "src" será encontrado tanto no dev quanto dentro do .exe (PyInstaller)
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.app import ChurnInsightsApp


def main():
    app = ChurnInsightsApp()
    app.mainloop()


if __name__ == "__main__":
    main()
