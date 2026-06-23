# CineBot - AI Movie Companion

CineBot is a modern, responsive, full-stack AI Movie Recommendation Chatbot. It interacts with users via a natural language chatbot interface, understands sentiments and moods, queries the TMDB API, and renders beautiful movie cards seamlessly.

## Architecture

This project has been decoupled from a monolithic architecture into a production-ready Full-Stack application:

- **Frontend**: HTML5, CSS3, Vanilla JavaScript, Tailwind CSS (via CDN).
- **Backend**: Python, Flask, OpenRouter API (Nemotron LLM), TMDB API.

## Folder Structure

Here is how the files are organized in your project:

```text
project/
│
├── frontend/
│   ├── templates/
│   │   └── index.html         <-- The main HTML structure
│   │
│   └── static/
│       ├── css/
│       │   └── style.css      <-- Custom glassmorphism styles & animations
│       │
│       └── js/
│           └── script.js      <-- Vanilla JS handling chat logic & API requests
│
├── backend/
│   └── app.py                 <-- The Flask Backend Server
│
├── requirements.txt           <-- Python dependencies
├── .env                       <-- Environment variables (API Keys)
└── README.md                  <-- This file
```

## Setup Instructions (VS Code)

### 1. Prerequisites
- Install [Python 3.10+](https://www.python.org/downloads/)
- Install [Visual Studio Code](https://code.visualstudio.com/)

### 2. Open Project
1. Open VS Code.
2. Go to **File > Open Folder** and select the `project/` (or `new pproject/`) folder.

### 3. Setup Virtual Environment
Open the integrated terminal in VS Code (`Ctrl + ~` or `Cmd + ~`) and run:
```bash
python -m venv venv
```

Activate the virtual environment:
- **Windows**:
  ```powershell
  .\venv\Scripts\activate
  ```
- **Mac/Linux**:
  ```bash
  source venv/bin/activate
  ```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Setup Environment Variables
Ensure your `.env` file is in the root directory alongside `requirements.txt` and contains:
```env
TMDB_API_KEY=your_tmdb_api_key_here
OPENROUTER_API_KEY=your_openrouter_api_key_here
```

### 6. Run the Application
In your terminal, start the Flask server:
```bash
python backend/app.py
```

You should see output indicating the server is running on `http://127.0.0.1:5000`.

### 7. View in Browser
Open your web browser and navigate to:
[http://127.0.0.1:5000](http://127.0.0.1:5000)

Enjoy your AI Movie Companion!
