# 🐶 Canine Intelligence — Dog Breed & Emotion Classifier

A premium AI-powered web application that analyzes dog photos in real-time, detecting breed and emotional state using a dual deep learning model architecture, enhanced with YOLOv8 multi-dog detection.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Flask](https://img.shields.io/badge/Flask-2.3%2B-black?style=flat-square&logo=flask)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.10%2B-orange?style=flat-square&logo=tensorflow)
![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-purple?style=flat-square)

---

## ✨ Features

- **Multi-Dog Detection** — YOLOv8 locates and crops each dog individually, even with multiple dogs in a single photo. Bounding boxes are drawn on-screen for each detected dog.
- **Breed Recognition** — MobileNetV2-based model classifies **133 dog breeds** with high speed and efficiency.
- **Emotion Analysis** — EfficientNetB3-based model reads facial expressions across **4 emotional states**: Happy, Sad, Angry, and Relaxed.
- **Zero Disk I/O** — Images are processed fully in-memory (RAM) and never written to disk, maximizing speed and privacy.
- **Model Pre-loading** — All AI models are loaded once at startup, eliminating cold-start delays for users.
- **Live Camera Mode** — Real-time dog detection via webcam with live overlay.
- **Premium Bento UI** — A modern Glassmorphism-inspired interface with smooth animations.

---

## 🏗️ Architecture

```
Photo Upload
     │
     ▼
┌─────────────┐
│   YOLOv8    │  ← Gatekeeper & Object Detector
│  (COCO:16)  │     Crops each dog individually
└──────┬──────┘
       │ (one crop per dog)
       ├──────────────────────┐
       ▼                      ▼
┌────────────┐         ┌────────────────┐
│ MobileNetV2│         │ EfficientNetB3 │
│  (Breed)   │         │   (Emotion)    │
│ 133 classes│         │  4 classes     │
└────────────┘         └────────────────┘
       │                      │
       └──────────┬───────────┘
                  ▼
           JSON Response
         (per-dog results)
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10 or 3.11 (recommended)
- `pip` package manager

### Installation

**1. Clone the repository:**
```bash
git clone https://github.com/YOUR_USERNAME/Dog_Classifier.git
cd Dog_Classifier
```

**2. Create and activate a virtual environment (recommended):**
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

**3. Install dependencies:**
```bash
pip install -r requirements.txt
```

**4. Add your trained models:**

Place your trained model files inside the `models/` directory:
```
models/
├── best_dog_breed_model.h5    ← MobileNetV2 breed model
└── best_dog_emotion_model.h5  ← EfficientNetB3 emotion model
```

> **Note:** The `yolov8n.pt` YOLO weights file will be **automatically downloaded** by the `ultralytics` library on the first run. No manual action needed.

**5. Run the application:**
```bash
python app.py
```

The server will start loading all AI models into memory (this takes a few seconds). Once ready, open your browser and visit:

👉 **http://127.0.0.1:5000**

---

## 📁 Project Structure

```
Dog_Classifier/
├── app.py                  # Flask entry point & API routes
├── requirements.txt        # Python dependencies
├── src/
│   ├── inference.py        # Core AI inference pipeline
│   └── breeds.py           # 133 breed name definitions
├── models/                 # Trained .h5 model files (not in repo)
├── notebooks/
│   ├── 01_dog_breed_training.ipynb    # Breed model training
│   └── 02_dog_emotion_training.ipynb  # Emotion model training
├── static/
│   ├── css/style.css       # Premium Bento UI styles
│   └── js/script.js        # Frontend logic & canvas rendering
├── templates/
│   └── index.html          # Main application page
└── data/                   # Raw datasets (not in repo)
```

---

## 🧠 Model Details

| Model | Architecture | Task | Input Size | Classes |
|-------|-------------|------|------------|---------|
| Breed Classifier | MobileNetV2 (Transfer Learning) | Dog Breed | 224×224 | 133 |
| Emotion Classifier | EfficientNetB3 (Transfer Learning) | Dog Emotion | 300×300 | 4 |
| Object Detector | YOLOv8 Nano | Dog Detection | Auto | COCO (dog=16) |

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
