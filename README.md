Sheep Monitoring System

An AI-powered sheep monitoring application that counts sheep leaving a barn in the morning and returning in the evening.

The system compares both counts and helps farmers identify possible missing sheep.

Features

* Automatic sheep detection using a custom-trained YOLOv8m model.
* Object tracking using ByteTrack.
* Sheep counting based on crossing a virtual line.
* Morning exit and evening return sessions.
* Comparison between morning and evening counts.
* SQLite database for storing counting sessions.
* Web dashboard built with FastAPI.
* Live camera input through an RTSP stream.
* Video-file input for testing.
* Optional video preview window.
* Automatic daily scheduling.

Technology Stack

* Python 3.11
* Ultralytics YOLOv8
* OpenVINO
* ByteTrack
* OpenCV
* FastAPI
* SQLite

Requirements

* Windows 10 or Windows 11 (64-bit).
* Python 3.11 (64-bit).
* Compatible OpenVINO model.
* RTSP camera or test video files.

The project was developed and tested on Windows using CPU inference.

Installation

1. Clone the repository

git clone YOUR_REPOSITORY_URL
cd SheepMonitoringSystem_GITHUB

Replace YOUR_REPOSITORY_URL with the repository URL after creating it on GitHub.

2. Create a virtual environment

python -m venv .venv
.venv\Scripts\activate

3. Install dependencies

python -m pip install --upgrade pip
pip install -r requirements.txt

If PyTorch installation fails, install a compatible CPU version using the official PyTorch installation instructions.

Model Installation

The trained OpenVINO model is required.

Place the extracted model directory here:

models/
â””â”€â”€ yolov8m_all_finetune_512_openvino_model/

The directory must contain the OpenVINO XML and BIN model files.

See models/README.md.

Camera Configuration

Configure the RTSP stream URL through the dashboard.

Example:

rtsp://YOUR_CAMERA_IP:554/stream

Never publish your real camera URL or password.

Video Testing

Place test videos in the videos/ directory and select video input mode through the dashboard.

See videos/README.md.

Run the Application

python lancher.py

Open the dashboard:

http://127.0.0.1:8004

Automatic Scheduling

The application supports scheduled morning and evening sessions.

Session	Start	End
Morning exit	07:00	09:00
Evening return	18:00	20:00

Scheduling is disabled by default. Configure it through the dashboard.

The computer and camera must remain available during scheduled sessions.

Project Structure

SheepMonitoringSystem/
â”œâ”€â”€ models/
â”œâ”€â”€ videos/
â”œâ”€â”€ app_paths.py
â”œâ”€â”€ counting_engine.py
â”œâ”€â”€ database.py
â”œâ”€â”€ lancher.py
â”œâ”€â”€ main.py
â”œâ”€â”€ scheduler_manager.py
â”œâ”€â”€ session_manager.py
â”œâ”€â”€ settings_manager.py
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ settings.example.json
â”œâ”€â”€ schedule.example.json
â”œâ”€â”€ .gitignore
â””â”€â”€ README.md

Contributing

Contributions, bug reports, testing, and improvements are welcome.

Please keep private camera URLs, passwords, databases, and personal videos out of public commits.

Current Limitations

* Detection depends on camera placement and lighting.
* The model must be obtained separately.
* CPU inference speed depends on the processor.
* Camera angle and counting line may need adjustment for each barn.
* Real-world accuracy requires testing under different conditions.

License

This project is licensed under the GNU Affero General Public License v3.0 (AGPL-3.0). See the LICENSE file for the full license text.

Third-party components, including Ultralytics and OpenVINO, remain subject to their respective licenses and terms. The model distribution must also comply with the applicable model and training-data permissions.
