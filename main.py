import os
import sys

if __name__ == "__main__":
    print("Redirecting to backend/app.py...")
    backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
    app_path = os.path.join(backend_dir, "app.py")
    
    if os.path.exists(app_path):
        os.chdir(backend_dir)
        os.system(f'"{sys.executable}" "{app_path}"')
    else:
        print(f"Error: Could not find {app_path}")
