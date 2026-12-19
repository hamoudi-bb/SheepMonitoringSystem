from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

import cv2

from database import initialize_db, get_all_records
from session_manager import get_today_results, compare_results

from counting_engine import (
    start_counting,
    get_counting_status,
    set_video_display
)

from settings_manager import (
    load_settings,
    save_settings,
    get_available_videos
)

from scheduler_manager import (
    load_schedule,
    save_schedule,
    start_scheduler,
    get_scheduler_status
)


# ==========================================
# SERVER LIFECYCLE
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    initialize_db()
    start_scheduler()

    yield


app = FastAPI(
    title="Sheep Monitoring System",
    lifespan=lifespan
)


# ==========================================
# REQUEST MODELS
# ==========================================

class SettingsRequest(BaseModel):
    source_type: str
    stream_url: str = ""
    video_name: str = ""


class CameraTestRequest(BaseModel):
    stream_url: str


class ScheduleRequest(BaseModel):
    enabled: bool
    morning: dict
    evening: dict


class VideoDisplayRequest(BaseModel):
    enabled: bool


# ==========================================
# DASHBOARD DATA
# ==========================================

@app.get("/api/dashboard")
def dashboard_data():

    records = get_all_records()

    morning, evening = get_today_results()
    comparison = compare_results()

    return JSONResponse({
        "morning": morning,
        "evening": evening,
        "difference": comparison.get("difference"),
        "status": comparison["status"],
        "message": comparison["message"],
        "history": records[:10]
    })


# ==========================================
# COUNTING CONTROL
# ==========================================

@app.post("/api/start-counting/{session_type}")
def start_session(session_type: str):

    if session_type not in ["morning_exit", "evening_return"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid session type"
        )

    started = start_counting(session_type)

    if not started:
        raise HTTPException(
            status_code=400,
            detail="Counting is already running"
        )

    return {
        "message": "Counting started successfully",
        "session": session_type
    }


@app.get("/api/counting-status")
def counting_status():

    return get_counting_status()


# ==========================================
# VIDEO DISPLAY CONTROL
# ==========================================

@app.post("/api/video-display")
def update_video_display(data: VideoDisplayRequest):

    if not get_counting_status()["is_running"]:
        raise HTTPException(
            status_code=400,
            detail="Start counting before changing video display."
        )

    return set_video_display(data.enabled)


# ==========================================
# VIDEO SOURCE SETTINGS
# ==========================================

@app.get("/api/settings")
def get_source_settings():

    return {
        "settings": load_settings(),
        "videos": get_available_videos()
    }


@app.post("/api/settings")
def update_source_settings(data: SettingsRequest):

    if get_counting_status()["is_running"]:
        raise HTTPException(
            status_code=400,
            detail="Cannot change source while counting is running."
        )

    try:

        settings = save_settings({
            "source_type": data.source_type,
            "stream_url": data.stream_url,
            "video_name": data.video_name
        })

        return {
            "message": "Settings saved successfully.",
            "settings": settings
        }

    except (ValueError, FileNotFoundError) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# ==========================================
# TEST CAMERA
# ==========================================

@app.post("/api/test-camera")
def test_camera(data: CameraTestRequest):

    if get_counting_status()["is_running"]:
        raise HTTPException(
            status_code=400,
            detail="Stop counting before testing the camera."
        )

    url = data.stream_url.strip()

    if not url.lower().startswith(("rtsp://", "rtsps://")):
        raise HTTPException(
            status_code=400,
            detail="Enter a valid RTSP URL."
        )

    camera = None

    try:

        camera = cv2.VideoCapture(
            url,
            cv2.CAP_FFMPEG,
            [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000
            ]
        )

        if not camera.isOpened():
            raise HTTPException(
                status_code=400,
                detail="Could not connect to camera."
            )

        success, frame = camera.read()

        if not success or frame is None:
            raise HTTPException(
                status_code=400,
                detail="No video frame received."
            )

        height, width = frame.shape[:2]

        return {
            "success": True,
            "message": "Camera connected successfully!",
            "resolution": f"{width} x {height}"
        }

    finally:

        if camera is not None:
            camera.release()


# ==========================================
# AUTOMATIC SCHEDULE
# ==========================================

@app.get("/api/schedule")
def get_schedule():

    return get_scheduler_status()


@app.post("/api/schedule")
def update_schedule(data: ScheduleRequest):

    if get_counting_status()["is_running"]:
        raise HTTPException(
            status_code=400,
            detail="Cannot change schedule while counting is running."
        )

    try:

        schedule = save_schedule(data.model_dump())

        return {
            "message": "Schedule saved successfully.",
            "schedule": schedule
        }

    except (ValueError, KeyError, TypeError) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# ==========================================
# DASHBOARD PAGE
# ==========================================

@app.get("/", response_class=HTMLResponse)
def home():

    return """

<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>Sheep Monitoring Dashboard</title>

<style>

body {
    font-family: Arial, sans-serif;
    background: #f1f5f9;
    margin: 0;
    padding: 20px;
    color: #1e293b;
}

.container {
    max-width: 850px;
    margin: auto;
}

h1, .subtitle {
    text-align: center;
}

.subtitle { color: #64748b; }

.cards {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 15px;
}

.card {
    background: white;
    padding: 22px;
    margin: 10px 0;
    border-radius: 15px;
    box-shadow: 0 2px 8px #0001;
}

.number {
    font-size: 42px;
    font-weight: bold;
    margin: 12px 0;
}

.green { color: #15803d; }
.blue { color: #2563eb; }
.red { color: #dc2626; }
.orange { color: #ea580c; }

.muted {
    color: #64748b;
    font-size: 14px;
}

.status {
    font-size: 20px;
    font-weight: bold;
}

button {
    border: none;
    padding: 14px;
    border-radius: 10px;
    color: white;
    font-size: 15px;
    font-weight: bold;
    cursor: pointer;
    width: 100%;
    margin-top: 10px;
}

button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
}

.morning-button { background: #15803d; }
.evening-button { background: #2563eb; }
.save-button { background: #0f766e; }
.test-button { background: #475569; }

.display-button {
    background: #7c3aed;
}

.display-button.hidden-mode {
    background: #475569;
}

input, select {
    width: 100%;
    box-sizing: border-box;
    padding: 13px;
    border: 1px solid #cbd5e1;
    border-radius: 9px;
    margin-top: 8px;
    margin-bottom: 15px;
    font-size: 15px;
    background: white;
}

label {
    font-weight: bold;
    font-size: 14px;
}

.setting-group { margin-top: 20px; }

.notice {
    padding: 12px;
    border-radius: 8px;
    background: #f1f5f9;
    margin-top: 12px;
    font-size: 14px;
}

.success-message { color: #15803d; }
.error-message { color: #dc2626; }

.session-heading {
    margin-top: 22px;
    margin-bottom: 12px;
}

.checkbox-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 15px 0;
}

.checkbox-row input {
    width: auto;
    margin: 0;
}

.time-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
}

table {
    width: 100%;
    border-collapse: collapse;
    background: white;
}

th, td {
    padding: 12px;
    border-bottom: 1px solid #e2e8f0;
    text-align: center;
}

th { background: #f8fafc; }

.table-container { overflow-x: auto; }

@media (max-width: 550px) {
    .cards, .time-grid {
        grid-template-columns: 1fr;
    }
}

</style>

</head>

<body>

<div class="container">

<h1>🐑 Sheep Monitoring System</h1>

<p class="subtitle">AI Sheep Counting Dashboard</p>


<!-- AUTOMATIC SCHEDULE -->

<div class="card">

<h2>⏰ Automatic Counting Schedule</h2>

<div class="checkbox-row">

<input type="checkbox" id="scheduleEnabled">

<label for="scheduleEnabled">
Enable Automatic Counting
</label>

</div>


<h3 class="session-heading">🌅 Morning Session</h3>

<div class="checkbox-row">

<input type="checkbox" id="morningEnabled">

<label for="morningEnabled">
Enable Morning Counting
</label>

</div>

<div class="time-grid">

<div>

<label for="morningStart">Start Time</label>

<input type="time" id="morningStart">

</div>

<div>

<label for="morningEnd">End Time</label>

<input type="time" id="morningEnd">

</div>

</div>


<h3 class="session-heading">🌙 Evening Session</h3>

<div class="checkbox-row">

<input type="checkbox" id="eveningEnabled">

<label for="eveningEnabled">
Enable Evening Counting
</label>

</div>

<div class="time-grid">

<div>

<label for="eveningStart">Start Time</label>

<input type="time" id="eveningStart">

</div>

<div>

<label for="eveningEnd">End Time</label>

<input type="time" id="eveningEnd">

</div>

</div>


<button
class="save-button"
id="scheduleSaveButton"
onclick="saveSchedule()">

💾 Save Schedule

</button>

<div id="scheduleMessage" class="notice">
Loading schedule...
</div>

</div>


<!-- VIDEO SOURCE SETTINGS -->

<div class="card">

<h2>📷 Video Source Settings</h2>

<label for="sourceType">Video Source</label>

<select id="sourceType" onchange="updateSourceFields()">

<option value="live">Live Camera (RTSP)</option>
<option value="video">Saved Video</option>

</select>


<div id="liveFields" class="setting-group">

<label for="streamUrl">Camera RTSP URL</label>

<input
type="text"
id="streamUrl"
placeholder="rtsp://192.168.1.3:554/stream"
>

<button
class="test-button"
id="testButton"
onclick="testCamera()">

🔌 Test Camera Connection

</button>

</div>


<div id="videoFields" class="setting-group" style="display:none">

<label for="videoName">Select Saved Video</label>

<select id="videoName"></select>

</div>


<button
class="save-button"
id="saveButton"
onclick="saveSourceSettings()">

💾 Save Source Settings

</button>

<div id="settingsMessage" class="notice">
Loading settings...
</div>

</div>


<!-- COUNTING CONTROL -->

<div class="card">

<h2>🎮 Counting Control</h2>

<p id="countingStatus" class="status muted">Idle</p>

<p>
Current Count:
<strong id="currentCount">0</strong>
</p>

<button
id="morningButton"
class="morning-button"
onclick="startCounting('morning_exit')">

🌅 Start Morning Counting

</button>

<button
id="eveningButton"
class="evening-button"
onclick="startCounting('evening_return')">

🌙 Start Evening Counting

</button>

<button
id="displayButton"
class="display-button"
onclick="toggleVideoDisplay()"
disabled>

👁️ Show Video Analysis

</button>

<p id="displayStatus" class="muted">
Video display is currently hidden.
</p>

</div>


<!-- DAILY COUNTS -->

<div class="cards">

<div class="card">

<h3>🌅 Morning Exit</h3>

<div id="morningCount" class="number green">--</div>

<p id="morningDate" class="muted">Waiting...</p>

</div>

<div class="card">

<h3>🌙 Evening Return</h3>

<div id="eveningCount" class="number blue">--</div>

<p id="eveningDate" class="muted">Waiting...</p>

</div>

</div>


<!-- COMPARISON -->

<div class="card">

<h2>📊 Daily Comparison</h2>

<div id="difference" class="number">--</div>

<p id="status" class="status muted">
Waiting for both sessions...
</p>

</div>


<!-- HISTORY -->

<div class="card">

<h2>📋 Recent Counting History</h2>

<div class="table-container">

<table>

<thead>

<tr>
<th>Session</th>
<th>Count</th>
<th>Date</th>
<th>Video</th>
</tr>

</thead>

<tbody id="history">

<tr>
<td colspan="4">Loading...</td>
</tr>

</tbody>

</table>

</div>

</div>


<p id="lastUpdate" class="muted" style="text-align:center">
Loading...
</p>

</div>


<script>


// ==================================
// SCHEDULE SETTINGS
// ==================================

async function loadSchedule() {

    try {

        const response = await fetch("/api/schedule");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load schedule");
        }

        const schedule = data.schedule;

        document.getElementById("scheduleEnabled").checked =
            schedule.enabled;

        document.getElementById("morningEnabled").checked =
            schedule.morning.enabled;

        document.getElementById("morningStart").value =
            schedule.morning.start;

        document.getElementById("morningEnd").value =
            schedule.morning.end;

        document.getElementById("eveningEnabled").checked =
            schedule.evening.enabled;

        document.getElementById("eveningStart").value =
            schedule.evening.start;

        document.getElementById("eveningEnd").value =
            schedule.evening.end;

        showScheduleMessage(
            "Schedule loaded successfully.",
            true
        );

    } catch (error) {

        showScheduleMessage(error.message, false);

    }

}


function showScheduleMessage(message, success) {

    const element = document.getElementById("scheduleMessage");

    element.textContent = message;

    element.className = success
        ? "notice success-message"
        : "notice error-message";

}


async function saveSchedule() {

    const payload = {

        enabled:
            document.getElementById("scheduleEnabled").checked,

        morning: {

            enabled:
                document.getElementById("morningEnabled").checked,

            start:
                document.getElementById("morningStart").value,

            end:
                document.getElementById("morningEnd").value

        },

        evening: {

            enabled:
                document.getElementById("eveningEnabled").checked,

            start:
                document.getElementById("eveningStart").value,

            end:
                document.getElementById("eveningEnd").value

        }

    };

    try {

        const response = await fetch("/api/schedule", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(payload)

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to save schedule");
        }

        showScheduleMessage(
            "Schedule saved successfully!",
            true
        );

    } catch (error) {

        showScheduleMessage(error.message, false);

    }

}


// ==================================
// SOURCE SETTINGS
// ==================================

async function loadSourceSettings() {

    try {

        const response = await fetch("/api/settings");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load settings");
        }

        const settings = data.settings;

        document.getElementById("sourceType").value =
            settings.source_type;

        document.getElementById("streamUrl").value =
            settings.stream_url || "";

        const videoSelect =
            document.getElementById("videoName");

        videoSelect.innerHTML = "";

        if (data.videos.length === 0) {

            const option = document.createElement("option");
            option.value = "";
            option.textContent = "No videos found";

            videoSelect.appendChild(option);

        } else {

            data.videos.forEach(video => {

                const option = document.createElement("option");

                option.value = video;
                option.textContent = video;

                videoSelect.appendChild(option);

            });

            videoSelect.value =
                settings.video_name || data.videos[0];

        }

        updateSourceFields();

        showSettingsMessage("Settings loaded successfully.", true);

    } catch (error) {

        showSettingsMessage(error.message, false);

    }

}


function updateSourceFields() {

    const source = document.getElementById("sourceType").value;

    document.getElementById("liveFields").style.display =
        source === "live" ? "block" : "none";

    document.getElementById("videoFields").style.display =
        source === "video" ? "block" : "none";

}


function showSettingsMessage(message, success) {

    const element = document.getElementById("settingsMessage");

    element.textContent = message;

    element.className = success
        ? "notice success-message"
        : "notice error-message";

}


async function saveSourceSettings() {

    const payload = {

        source_type:
            document.getElementById("sourceType").value,

        stream_url:
            document.getElementById("streamUrl").value.trim(),

        video_name:
            document.getElementById("videoName").value

    };

    try {

        const response = await fetch("/api/settings", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(payload)

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to save settings");
        }

        showSettingsMessage("Settings saved successfully!", true);

    } catch (error) {

        showSettingsMessage(error.message, false);

    }

}


// ==================================
// CAMERA TEST
// ==================================

async function testCamera() {

    const url =
        document.getElementById("streamUrl").value.trim();

    if (!url) {

        showSettingsMessage("Enter the camera RTSP URL first.", false);
        return;

    }

    const button = document.getElementById("testButton");

    button.disabled = true;
    button.textContent = "Testing connection...";

    showSettingsMessage("Connecting to camera...", true);

    try {

        const response = await fetch("/api/test-camera", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                stream_url: url
            })

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Camera connection failed");
        }

        showSettingsMessage(
            data.message + " Resolution: " + data.resolution,
            true
        );

    } catch (error) {

        showSettingsMessage(error.message, false);

    } finally {

        button.disabled = false;
        button.textContent = "🔌 Test Camera Connection";

    }

}


// ==================================
// START COUNTING
// ==================================

async function startCounting(session) {

    try {

        const response = await fetch(
            `/api/start-counting/${session}`,
            { method: "POST" }
        );

        const data = await response.json();

        if (!response.ok) {
            alert(data.detail || "Unable to start counting");
            return;
        }

        alert("Counting started successfully!");

        loadCountingStatus();

    } catch (error) {

        alert("Server connection error");
        console.error(error);

    }

}


// ==================================
// VIDEO DISPLAY CONTROL
// ==================================

async function toggleVideoDisplay() {

    const button = document.getElementById("displayButton");

    button.disabled = true;

    try {

        const statusResponse = await fetch("/api/counting-status");
        const statusData = await statusResponse.json();

        if (!statusResponse.ok || !statusData.is_running) {
            throw new Error("No counting session is currently running.");
        }

        const newState = !statusData.display_enabled;

        const response = await fetch("/api/video-display", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                enabled: newState
            })

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to change video display.");
        }

        await loadCountingStatus();

    } catch (error) {

        alert(error.message);

        console.error(error);

    } finally {

        loadCountingStatus();

    }

}


// ==================================
// COUNTING STATUS
// ==================================

async function loadCountingStatus() {

    try {

        const response = await fetch("/api/counting-status");
        const data = await response.json();

        document.getElementById("currentCount").innerText =
            data.current_count;

        const status = document.getElementById("countingStatus");

        if (data.is_running) {

            status.innerText =
                "🟢 Counting in progress: " + data.current_session;

            status.className = "status green";

        } else if (data.error) {

            status.innerText = "❌ Error: " + data.error;
            status.className = "status red";

        } else if (data.last_result !== null) {

            status.innerText =
                "✅ Counting completed: " + data.last_result;

            status.className = "status green";

        } else {

            status.innerText = "Idle";
            status.className = "status muted";

        }

        const disabled = data.is_running;

        document.getElementById("morningButton").disabled = disabled;
        document.getElementById("eveningButton").disabled = disabled;

        document.getElementById("saveButton").disabled = disabled;
        document.getElementById("sourceType").disabled = disabled;
        document.getElementById("streamUrl").disabled = disabled;
        document.getElementById("videoName").disabled = disabled;
        document.getElementById("testButton").disabled = disabled;

        document.getElementById("scheduleSaveButton").disabled =
            disabled;

        [
            "scheduleEnabled",
            "morningEnabled",
            "morningStart",
            "morningEnd",
            "eveningEnabled",
            "eveningStart",
            "eveningEnd"
        ].forEach(id => {
            document.getElementById(id).disabled = disabled;
        });

        // Update video display button.
        const displayButton =
            document.getElementById("displayButton");

        const displayStatus =
            document.getElementById("displayStatus");

        displayButton.disabled = !data.is_running;

        if (data.is_running && data.display_enabled) {

            displayButton.innerText = "🙈 Hide Video Analysis";
            displayButton.className = "display-button";
            displayStatus.innerText =
                "Video analysis is currently visible on the computer.";

        } else if (data.is_running) {

            displayButton.innerText = "👁️ Show Video Analysis";
            displayButton.className =
                "display-button hidden-mode";

            displayStatus.innerText =
                "Video analysis is running in the background.";

        } else {

            displayButton.innerText = "👁️ Show Video Analysis";
            displayButton.className =
                "display-button hidden-mode";

            displayStatus.innerText =
                "Start counting to control video display.";

        }

    } catch (error) {

        console.error(error);

    }

}


// ==================================
// DASHBOARD DATA
// ==================================

async function loadDashboard() {

    try {

        const response = await fetch("/api/dashboard");

        if (!response.ok) {
            throw new Error("Server error");
        }

        const data = await response.json();


        document.getElementById("morningCount").innerText =
            data.morning ? data.morning.count : "--";

        document.getElementById("morningDate").innerText =
            data.morning
            ? data.morning.recorded_at
            : "No morning record";


        document.getElementById("eveningCount").innerText =
            data.evening ? data.evening.count : "--";

        document.getElementById("eveningDate").innerText =
            data.evening
            ? data.evening.recorded_at
            : "No evening record";


        const difference =
            document.getElementById("difference");

        const status =
            document.getElementById("status");

        difference.className = "number";


        if (data.status === "complete") {

            difference.innerText = "0";
            difference.classList.add("green");

            status.innerText = "✅ All sheep returned!";
            status.className = "status green";

        } else if (data.status === "warning") {

            difference.innerText = data.difference + " sheep";
            difference.classList.add("red");

            status.innerText = "⚠️ " + data.message;
            status.className = "status red";

        } else if (data.status === "excess") {

            difference.innerText =
                Math.abs(data.difference) + " sheep";

            difference.classList.add("orange");

            status.innerText = "⚠️ " + data.message;
            status.className = "status orange";

        } else {

            difference.innerText = "--";
            status.innerText = data.message;
            status.className = "status muted";

        }


        const history = document.getElementById("history");

        history.innerHTML = "";

        if (data.history.length === 0) {

            history.innerHTML =
                '<tr><td colspan="4">No records yet</td></tr>';

        } else {

            data.history.forEach(record => {

                const row = document.createElement("tr");

                const session =
                    record.session_type === "morning_exit"
                    ? "Morning Exit"
                    : "Evening Return";

                [
                    session,
                    record.count,
                    record.recorded_at,
                    record.video_name || "-"
                ].forEach(value => {

                    const cell = document.createElement("td");
                    cell.textContent = value;
                    row.appendChild(cell);

                });

                history.appendChild(row);

            });

        }

        document.getElementById("lastUpdate").innerText =
            "Last update: " + new Date().toLocaleTimeString();

    } catch (error) {

        document.getElementById("status").innerText =
            "Unable to connect to the server.";

        console.error(error);

    }

}


// ==================================
// INITIALIZATION
// ==================================

loadSchedule();
loadSourceSettings();
loadDashboard();
loadCountingStatus();

setInterval(loadDashboard, 5000);
setInterval(loadCountingStatus, 2000);

</script>

</body>
</html>

"""