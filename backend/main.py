import os
import sys

if __name__ == "__main__":
    print("Redirecting to app.py...")
    app_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
    
    if os.path.exists(app_path):
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
        os.system(f'"{sys.executable}" "{app_path}"')
    else:
        print(f"Error: Could not find {app_path}")
