# How to Run IntelliFlow

This guide explains how to run the IntelliFlow project, including the backend server and the frontend interface.

## Project Structure

- `backend/`: Contains the FastAPI application and simulation logic.
- `frontend/`: Contains the static HTML, CSS, and JavaScript files for the user interface.

## Prerequisites

- Python 3.10+ installed on your system.
- `pip` (Python package installer).

## Setup & Installation

1.  **Navigate to the backend directory:**

    Open your terminal or command prompt and move to the backend folder:

    ```bash
    cd IntelliFlow/backend
    ```

2.  **Create a virtual environment (Recommended):**

    It's good practice to use a virtual environment to manage dependencies.

    *   **Windows:**
        ```bash
        python -m venv venv
        venv\Scripts\activate
        ```

    *   **macOS/Linux:**
        ```bash
        python3 -m venv venv
        source venv/bin/activate
        ```

3.  **Install Dependencies:**

    Install the required Python packages using `pip`:

    ```bash
    pip install -r requirements.txt
    ```

## Running the Application

1.  **Start the Backend Server:**

    From the `IntelliFlow/backend` directory (with your virtual environment activated), run the following command:

    ```bash
    uvicorn app:app --reload
    ```
    
    *   `app:app`: Refers to the `app` object in `app.py`.
    *   `--reload`: Enables auto-reload for development, so the server restarts when you make code changes.

2.  **Access the Application:**

    Once the server is running, open your web browser and go to:

    [http://127.0.0.1:8000](http://127.0.0.1:8000)

    The backend automatically serves the frontend files, so you should see the IntelliFlow interface.

## Admin Key

Changing the simulation (spawning vehicles, pausing, resetting) needs an admin key. The server prints a new key in its log at every start:

```
IntelliFlow admin key for this run: ...
```

The page asks for it once per browser tab. To use a fixed key instead, set it before starting the server:

```bash
# macOS/Linux
export INTELLIFLOW_ADMIN_KEY="a-long-random-value"
# Windows PowerShell
$env:INTELLIFLOW_ADMIN_KEY="a-long-random-value"
```

Never commit the key to GitHub. If another website must call the API, list its address in `INTELLIFLOW_ALLOWED_ORIGINS`, separated by commas.

## Additional Scripts

### `extract_docx.py`

This script extracts text from the project proposal document.

**Usage:**

```bash
cd ..  # Go back to the root directory if you are in backend/
python extract_docx.py
```
