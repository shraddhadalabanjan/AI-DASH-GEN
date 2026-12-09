# AIDashGen

A full-stack portfolio dashboard for content creators and professionals. Users register and log in, view engagement analytics and manage their published articles through one web interface.

## Features
- Secure Authentication: Firebase Authentication for signup and sign-in
- Dynamic Analytics Dashboard: total views, likes, comments and publication counts
- Dynamic Article Management: publish new articles and view updated listings from the database
- Python Backend: Flask API for data routing, query parameters and user state handling
- Persistent SQLite Storage: auto-initialized user_stats and articles tables
- Responsive UI: custom CSS grid and flexbox layout for desktop and mobile

## Tech Stack
- Frontend: HTML5, CSS3, JavaScript (ES6, Fetch API), Chart.js
- Backend: Python 3, Flask, Flask-CORS
- Database: SQLite3
- Authentication: Firebase (Compat Web SDK v10)

## DevOps and Automation
- Containerization: a multi-layer Dockerfile packages the Flask backend, front-end files and SQLite schema
- CI/CD: a GitHub Actions workflow (main.yml) runs on every code change, installs requirements.txt and validates the Docker build
