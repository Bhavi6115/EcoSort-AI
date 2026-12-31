# ♻️ EcoSort AI — Community Waste Intelligence & Smart Segregation Platform

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Flask](https://img.shields.io/badge/Flask-3.0.0-green)
![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-yellow)
![Computer Vision](https://img.shields.io/badge/AI-Computer%20Vision-purple)
![Status](https://img.shields.io/badge/Status-Active%20Development-brightgreen)

**Recognise. Segregate. Report. Improve.**

EcoSort AI is an AI-powered waste identification and community waste-management platform designed to make waste segregation more accessible and encourage responsible waste disposal.

Originally developed as a smart waste segregation system, EcoSort AI is being extended for **Mumbai Climate Week 2027 – Theme 5: Mumbai Matters, Problem Statement 13: Community-Driven Waste Management.**

The platform combines computer vision-based waste detection, disposal guidance, four-stream segregation references, community issue reporting and coordinator-based report tracking.

Its broader objective is to connect individual waste identification with community-level waste-management action.

---

## 🌱 Problem Statement

Improper waste segregation, unmanaged waste accumulation and missed waste collection contribute to environmental pollution and challenges in urban waste management.

Although people may recognise that waste should be segregated, identifying the correct category and reporting local waste-management problems can still be difficult.

Community participation also requires a practical way to report issues and track whether they have been addressed.

**EcoSort AI aims to bridge this gap through AI-assisted waste identification and a community reporting workflow.**

## ✨ Key Features

### 1. AI-Powered Waste Detection

- Uses a custom-trained YOLOv8 model based on the TACO waste dataset.
- Detects multiple waste objects in a single image.
- Supports 18 trained waste classes.
- Uses full-image and overlapping-tile inference to improve detection of smaller objects.
- Includes person-aware filtering to reduce false detections on clothing and human bodies.
- Produces annotated images with detected objects and confidence scores.

### 2. Intelligent Material Classification

Maps the 18 detected waste classes into six broader material categories:

| Category | Examples |
|---|---|
| Cardboard | Cartons and packaging |
| Glass | Broken glass |
| Metal | Cans, aluminium foil and pop tabs |
| Paper | Paper waste |
| Plastic | Bottles, caps, wrappers and containers |
| Trash | Cigarettes, styrofoam and miscellaneous litter |

### 3. Four-Stream Waste Segregation Guidance

Provides a four-stream segregation reference in the application:

| Waste stream | Reference bin | Examples |
|---|---|---|
| Wet Waste | Green | Food scraps, vegetable peels and garden waste |
| Dry Waste | Blue | Paper, cardboard, plastic, glass and metal |
| Sanitary Waste | Red | Sanitary products and hygiene waste |
| Special Care Waste | Yellow | Batteries, bulbs, e-waste and chemical containers |

The platform presents disposal guidance to encourage source-level segregation. Actual collection and bin-colour instructions should follow the applicable local authority guidelines.

### 4. Human-Assisted Classification

- Provides an optional confirmation interface for uncertain AI classifications.
- Allows users to select the appropriate waste stream.
- Displays corresponding segregation guidance.
- Supports a human-in-the-loop approach where automated classification may be uncertain.

### 5. Community Waste Reporting

A dedicated reporting interface allows community members to report:

- Waste accumulation.
- Missed waste collection.
- Mixed waste and segregation issues.

Reports can include:
- Waste category.
- Society, block or location details.
- Optional photographic evidence.
- A short description of the issue.

### 6. Coordinator Dashboard

A dedicated coordinator interface supports basic community report management.

The current report workflow follows:

**Open → Verified → Resolved**

Coordinators can review submitted reports, inspect available photographs and update their status.

### 7. Analytics Dashboard

The dashboard brings individual waste scans and community reporting statistics together.

Existing analytics include:
- Total waste scans.
- Number of detected items.
- Average EcoScore.
- Material distribution.
- EcoScore trends.
- Community reports by status.
- Community reports by waste category.
- Recent community reporting activity.

### 8. EcoScore and Disposal Guidance

EcoSort calculates an application-defined EcoScore from 0 to 100 based on the detected materials and their configured recyclability weights.

The application also provides disposal instructions and DIY upcycling ideas for supported material categories.

**Note:** EcoScore is an experimental application metric, not an official environmental certification or measurement of actual waste recovery.

---

## 🏗️ System Architecture

```text
                  COMMUNITY / USER
                         |
             +-----------+-----------+
             |                       |
             v                       v
       Waste Image             Community Issue
         Upload                    Reporting
             |                       |
             v                       v
        FLASK WEB APPLICATION
             |
       +-----+-----------------------+
       |                             |
       v                             v
  YOLOv8 Detection              Report Management
       |                             |
       v                             v
  18 Waste Classes              Report Storage
       |                             |
       v                             v
  6 Material Groups             Open / Verified /
       |                         Resolved Workflow
       v                             |
  EcoScore & Disposal                |
  Guidance                           |
       |                             |
       +-------------+---------------+
                     |
                     v
              ANALYTICS DASHBOARD
                     |
                     v
          Waste & Community Insights
```

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Machine Learning | YOLOv8, Ultralytics |
| Deep Learning | PyTorch |
| Dataset | TACO Dataset |
| Backend | Flask |
| Frontend | HTML5, CSS3, JavaScript |
| Templating | Jinja2 |
| Image Processing | Pillow, NumPy |
| Data Visualisation | Chart.js |
| Storage | JSON-based local storage |
| Deployment Configuration | Render, Gunicorn |

## 📂 Project Structure

```text
EcoSort-AI/
│
├── app.py
├── streams.py
├── requirements.txt
├── render.yaml
├── README.md
│
├── model/
│   ├── best.pt
│   └── best_v2.pt
│
├── data/
│   ├── history.json
│   └── reports.json
│
├── utils/
│   ├── detector.py
│   ├── disposal.py
│   └── scoring.py
│
├── templates/
│   ├── index.html
│   ├── result.html
│   ├── dashboard.html
│   ├── history.html
│   ├── scan_detail.html
│   ├── guide.html
│   ├── report.html
│   ├── reports_admin.html
│   └── confirm.html
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   ├── dashboard.js
│   │   ├── main.js
│   │   ├── result.js
│   │   ├── scan.js
│   │   └── theme.js
│   ├── uploads/
│   └── output/
│
└── yolov8s-pose.pt
```

## 🚀 Getting Started

### Prerequisites

- Python 3.10 or later.
- pip.
- Git.
- Visual Studio Code or another code editor.

### 1. Clone the Repository

```powershell
git clone https://github.com/Bhavi6115/EcoSort-AI.git
cd EcoSort-AI
```

### 2. Create a Virtual Environment

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Verify Model Files

Ensure the following files are available:

```text
model/best_v2.pt
yolov8s-pose.pt
```

The custom waste detection model is loaded from `model/best_v2.pt`. The pose model is used for person-aware detection filtering.

### 5. Run the Application

```powershell
python app.py
```

Open the application:

**http://127.0.0.1:5000**

You can now explore waste scanning, classification, disposal guidance, community reporting, coordinator management and analytics.

---

## 🌍 Sustainability Alignment

### Mumbai Climate Week 2027

**Theme 5 – Mumbai Matters**

**Primary Problem Statement: Community-Driven Waste Management**

EcoSort AI addresses this challenge through an integrated approach:

- Encouraging source-level waste segregation.
- Improving access to waste identification and disposal guidance.
- Enabling community members to report local waste issues.
- Providing coordinators with a basic report verification and tracking workflow.
- Presenting community reporting and waste classification insights through analytics.

**Additional relevance:**

Theme 4 – Climate Projections & Sustainability  
Sustainable Packaging and Plastic Waste.

The existing plastic detection capabilities can support the identification and classification of discarded plastic packaging and materials.

### United Nations Sustainable Development Goals

- **SDG 11 – Sustainable Cities and Communities:** Supports cleaner and more sustainable communities through accessible waste-management practices.
- **SDG 12 – Responsible Consumption and Production:** Encourages responsible disposal, segregation, recycling awareness and material reuse.

---

## 🔮 Future Development Roadmap

The following features are planned improvements and are not presented as completed functionality.

| Planned enhancement | Objective |
|---|---|
| Improved AI-to-stream mapping | Improve classification reliability across the four waste streams |
| Persistent human feedback | Save user-confirmed classifications for evaluation |
| User authentication | Support different community and coordinator roles |
| Database migration | Replace JSON storage with a scalable database |
| Waste hotspot mapping | Visualise recurring waste accumulation reports geographically |
| Collection management | Assign and track waste collection activities |
| Verified waste recovery records | Record actual collected and recovered quantities |
| Impact analytics | Measure community participation and verified waste recovery |
| Multilingual support | Improve accessibility for local communities |
| Deployment improvements | Support reliable multi-user usage and persistent storage |

## ⚠️ Current Limitations

- Detection performance depends on image quality, lighting, object overlap and model training.
- AI classification is limited to the 18 classes supported by the existing trained model.
- Four-stream guidance is currently provided as a reference and does not mean the detector can independently identify every wet, sanitary or special-care waste item.
- Human confirmation is currently a guidance workflow; persistent feedback storage is planned.
- Community reports and scan history use local JSON files.
- Coordinator functionality is currently an early prototype and requires authentication and access controls before public deployment.
- The application does not currently measure actual collected waste weight, recycling outcomes or carbon savings.
- Waste disposal recommendations should be validated against local municipal procedures.

## 🎯 Vision

EcoSort AI aims to move beyond individual waste detection towards a connected community waste-management platform.

By combining computer vision, responsible segregation guidance and community reporting, the project seeks to make waste-management participation more accessible and support cleaner, more sustainable urban communities.

**From identifying waste to enabling community action.**

---

**Built with ♻️ Python, Flask, YOLOv8, PyTorch, HTML, CSS, JavaScript and Chart.js.**

**Project:** EcoSort AI  
**Competition Alignment:** Mumbai Climate Week 2027 – Theme 5, Problem Statement 13  
**Repository:** [github.com/Bhavi6115/EcoSort-AI](https://github.com/Bhavi6115/EcoSort-AI)
