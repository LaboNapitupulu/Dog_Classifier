document.addEventListener('DOMContentLoaded', () => {
    // Elements - Left Column
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');
    const browseBtn = document.getElementById('browseBtn');
    const openCameraBtn = document.getElementById('openCameraBtn');
    
    const cameraArea = document.getElementById('cameraArea');
    const cameraStream = document.getElementById('cameraStream');
    const cameraCanvas = document.getElementById('cameraCanvas');
    const captureBtn = document.getElementById('captureBtn');
    const closeCameraBtn = document.getElementById('closeCameraBtn');
    const liveOverlay = document.getElementById('liveOverlay');
    const liveText = document.getElementById('liveText');
    
    const previewArea = document.getElementById('previewArea');
    const imagePreview = document.getElementById('imagePreview');
    const analyzeBtn = document.getElementById('analyzeBtn');
    const changePhotoBtn = document.getElementById('changePhotoBtn');
    const errorNotification = document.getElementById('errorNotification');
    const errorText = document.getElementById('errorText');
    
    const loadingState = document.getElementById('loadingState');
    const loadingDynamicText = document.getElementById('loadingDynamicText');
    const previewDynamicText = document.getElementById('previewDynamicText');
    const scannerLine = document.getElementById('scannerLine');
    const previewActionBtns = document.getElementById('previewActionBtns');
    
    // Modal Elements
    const infoBtn = document.getElementById('infoBtn');
    const infoModal = document.getElementById('infoModal');
    const closeInfoBtn = document.getElementById('closeInfoBtn');
    
    // Elements - Right Column
    const emptyState = document.getElementById('emptyState');
    const resultsArea = document.getElementById('resultsArea');
    const dynamicCards = document.getElementById('dynamicCards');
    const overlayCanvas = document.getElementById('overlayCanvas');
    const resetBtn = document.getElementById('resetBtn');

    let currentFile = null;

    // Emotion to Emoji mapping
    const emojiMap = {
        'happy': '🐶',
        'sad': '🥺',
        'angry': '😠',
        'relaxed': '😌'
    };

    let loadingTimer = null;
    const loadingMessages = [
        "Scanning facial structure...",
        "Matching to breed database...",
        "Analyzing emotional spectrum...",
        "Finalizing AI calculations..."
    ];

    function startLoadingAnimation() {
        let step = 0;
        if(loadingDynamicText) loadingDynamicText.innerText = "Preparing AI models...";
        if(previewDynamicText) previewDynamicText.innerText = "Preparing AI models...";
        
        loadingTimer = setInterval(() => {
            if (step < loadingMessages.length) {
                if(loadingDynamicText) loadingDynamicText.innerText = loadingMessages[step];
                if(previewDynamicText) previewDynamicText.innerText = loadingMessages[step];
                step++;
            }
        }, 800);
    }

    function stopLoadingAnimation() {
        if(loadingTimer) clearInterval(loadingTimer);
    }

    function showError(msg) {
        if(errorText) errorText.innerText = msg;
        if(errorNotification) errorNotification.classList.remove('hidden');
    }

    function hideError() {
        if(errorNotification) errorNotification.classList.add('hidden');
    }

    // --- Upload Logic ---
    
    browseBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        fileInput.click();
    });

    let videoStream = null;
    let liveInterval = null;

    // --- Camera Logic ---
    openCameraBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        try {
            videoStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
            cameraStream.srcObject = videoStream;
            uploadArea.classList.add('hidden');
            cameraArea.classList.remove('hidden');
            
            // Start live detection polling
            liveOverlay.classList.remove('hidden');
            liveText.innerText = "Scanning...";
            
            liveInterval = setInterval(processLiveFrame, 1500);

        } catch (err) {
            showError('Cannot access camera. Please allow permissions.');
            uploadArea.classList.add('hidden');
            previewArea.classList.remove('hidden');
            analyzeBtn.classList.add('hidden'); // Hide analyze since no image
            console.error('Camera error:', err);
        }
    });

    closeCameraBtn.addEventListener('click', () => {
        stopCamera();
        cameraArea.classList.add('hidden');
        uploadArea.classList.remove('hidden');
    });

    captureBtn.addEventListener('click', () => {
        if (!videoStream) return;
        captureFrameAndProcess(true);
    });
    
    function processLiveFrame() {
        captureFrameAndProcess(false);
    }

    function captureFrameAndProcess(isManualCapture = false) {
        if (!videoStream) return;
        
        const context = cameraCanvas.getContext('2d');
        cameraCanvas.width = cameraStream.videoWidth;
        cameraCanvas.height = cameraStream.videoHeight;
        
        context.translate(cameraCanvas.width, 0);
        context.scale(-1, 1);
        context.drawImage(cameraStream, 0, 0, cameraCanvas.width, cameraCanvas.height);
        
        cameraCanvas.toBlob((blob) => {
            if (blob) {
                const file = new File([blob], "camera_capture.jpg", { type: "image/jpeg" });
                
                if (isManualCapture) {
                    stopCamera();
                    cameraArea.classList.add('hidden');
                    handleFile(file);
                } else {
                    sendLiveFrame(file);
                }
            }
        }, 'image/jpeg', 0.8);
    }
    
    async function sendLiveFrame(file) {
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                body: formData
            });

            if (response.ok) {
                const data = await response.json();
                updateLiveOverlay(data);
            } else {
                const errorData = await response.json();
                if (errorData.is_dog === false) {
                    liveText.innerText = '🚫 Not a Dog!';
                    document.querySelector('.status-indicator').classList.remove('active');
                }
            }
        } catch (error) {
            console.error('Live detection error:', error);
        }
    }
    
    function updateLiveOverlay(data) {
        const mainEmotion = data.emotion;
        const mainBreed = data.breed;
        
        if (data.emotion_confidence > 0.4) {
            const emoji = emojiMap[mainEmotion] || '🐾';
            liveText.innerText = `${emoji} ${mainBreed} - ${mainEmotion}`;
            document.querySelector('.status-indicator').classList.add('active');
        } else {
            liveText.innerText = '❓ Bring dog closer';
            document.querySelector('.status-indicator').classList.remove('active');
        }
    }

    function stopCamera() {
        if (liveInterval) {
            clearInterval(liveInterval);
            liveInterval = null;
        }
        if (videoStream) {
            videoStream.getTracks().forEach(track => track.stop());
            cameraStream.srcObject = null;
            videoStream = null;
        }
        liveOverlay.classList.add('hidden');
    }

    // Handle Drag & Drop
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = "var(--color-primary)";
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.style.borderColor = "";
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = "";
        
        if (e.dataTransfer.files.length > 0) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    // Handle File Input Change
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFile(fileInput.files[0]);
        }
    });

    function handleFile(file) {
        hideError();
        analyzeBtn.classList.remove('hidden');
        
        const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
        if (!validTypes.includes(file.type)) {
            showError('Unsupported file type! Use JPG, PNG, or WEBP.');
            uploadArea.classList.add('hidden');
            previewArea.classList.remove('hidden');
            analyzeBtn.classList.add('hidden'); // disable analyze
            return;
        }

        currentFile = file;
        
        const reader = new FileReader();
        reader.onload = (e) => {
            imagePreview.src = e.target.result;
            uploadArea.classList.add('hidden');
            previewArea.classList.remove('hidden');
        };
        reader.readAsDataURL(file);
    }

    // --- Actions ---

    // Change Photo
    if(changePhotoBtn) {
        changePhotoBtn.addEventListener('click', () => {
            currentFile = null;
            fileInput.value = '';
            imagePreview.src = '';
            hideError();
            previewArea.classList.add('hidden');
            uploadArea.classList.remove('hidden');
            if (overlayCanvas) {
                const ctx = overlayCanvas.getContext('2d');
                ctx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
            }
        });
    }

    // Reset Flow
    resetBtn.addEventListener('click', () => {
        resultsArea.classList.add('hidden');
        emptyState.classList.remove('hidden');
        
        uploadArea.classList.remove('hidden');
        previewArea.classList.add('hidden');
        loadingState.classList.add('hidden');
        
        currentFile = null;
        fileInput.value = '';
        hideError();
        
        if (overlayCanvas) {
            const ctx = overlayCanvas.getContext('2d');
            ctx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
        }
    });

    // Analyze Image
    analyzeBtn.addEventListener('click', async () => {
        if (!currentFile) return;

        // UI State: Scanning
        if (scannerLine) scannerLine.classList.remove('hidden');
        if (previewDynamicText) previewDynamicText.classList.remove('hidden');
        if (previewActionBtns) previewActionBtns.classList.add('hidden');
        
        // Hide previous results if any
        resultsArea.classList.add('hidden');
        emptyState.classList.remove('hidden');
        
        startLoadingAnimation();

        const formData = new FormData();
        formData.append('file', currentFile);

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok) {
                stopLoadingAnimation();
                renderResults(data);
            } else {
                stopLoadingAnimation();
                if (data.is_dog === false) {
                    showError(`Oops! ${data.error}`);
                } else {
                    showError(`Error: ${data.error}`);
                }
                if (scannerLine) scannerLine.classList.add('hidden');
                if (previewDynamicText) previewDynamicText.classList.add('hidden');
                if (previewActionBtns) previewActionBtns.classList.remove('hidden');
            }
        } catch (error) {
            stopLoadingAnimation();
            showError('Failed to connect to server.');
            if (scannerLine) scannerLine.classList.add('hidden');
            if (previewDynamicText) previewDynamicText.classList.add('hidden');
            if (previewActionBtns) previewActionBtns.classList.remove('hidden');
        }
    });

    function renderResults(data) {
        // Stop scanning UI
        if (scannerLine) scannerLine.classList.add('hidden');
        if (previewDynamicText) previewDynamicText.classList.add('hidden');
        if (previewActionBtns) previewActionBtns.classList.remove('hidden');
        
        emptyState.classList.add('hidden');
        resultsArea.classList.remove('hidden');
        
        dynamicCards.innerHTML = '';
        
        // Draw Bounding Boxes
        const ctx = overlayCanvas.getContext('2d');
        
        // Get actual rendered size and position of the image
        const imgWidth = imagePreview.clientWidth;
        const imgHeight = imagePreview.clientHeight;
        
        // Snap canvas DOM element exactly to the image
        overlayCanvas.style.width = imgWidth + 'px';
        overlayCanvas.style.height = imgHeight + 'px';
        overlayCanvas.style.left = imagePreview.offsetLeft + 'px';
        overlayCanvas.style.top = imagePreview.offsetTop + 'px';

        // Set internal resolution scaled by devicePixelRatio for sharpness
        const dpr = window.devicePixelRatio || 1;
        overlayCanvas.width = imgWidth * dpr;
        overlayCanvas.height = imgHeight * dpr;
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, imgWidth, imgHeight);

        // Calculate scaling factors
        const scaleX = imgWidth / data.original_width;
        const scaleY = imgHeight / data.original_height;

        data.results.forEach((dog) => {
            // Only draw frames if there are multiple dogs
            if (data.results.length > 1) {
                // Scale Box coordinates
                const [x1, y1, x2, y2] = dog.box;
                const sx = x1 * scaleX;
                const sy = y1 * scaleY;
                const sw = (x2 - x1) * scaleX;
                const sh = (y2 - y1) * scaleY;
                
                ctx.strokeStyle = '#D36A43'; // Terracotta Accent
                ctx.lineWidth = 3; 
                ctx.strokeRect(sx, sy, sw, sh);
                
                // Draw Label on Canvas
                const fontSize = Math.max(12, Math.min(18, imgWidth / 25)); // Dynamic font size, capped
                ctx.font = `bold ${fontSize}px 'Inter', sans-serif`;
                const text = `Dog ${dog.id}`;
                const textWidth = ctx.measureText(text).width;
                
                ctx.fillStyle = '#D36A43';
                if (ctx.roundRect) {
                    ctx.beginPath();
                    ctx.roundRect(sx, sy - fontSize - 10, textWidth + 12, fontSize + 10, [6, 6, 0, 0]);
                    ctx.fill();
                } else {
                    ctx.fillRect(sx, sy - fontSize - 10, textWidth + 12, fontSize + 10);
                }
                
                ctx.fillStyle = '#fff';
                ctx.fillText(text, sx + 6, sy - 5);
            }

            // Generate HTML for this dog
            const sortedProbs = Object.entries(dog.probabilities).sort((a, b) => b[1] - a[1]);
            let barsHtml = '';
            sortedProbs.forEach(([emotion, prob]) => {
                const percentage = (prob * 100).toFixed(1);
                barsHtml += `
                <div class="stat-row ${emotion}">
                    <div class="stat-label">
                        <span>${emotion}</span>
                        <span>${percentage}%</span>
                    </div>
                    <div class="stat-bar-bg">
                        <div class="stat-bar-fill" style="width: ${percentage}%; transition: width 1s ease;"></div>
                    </div>
                </div>`;
            });

            const emoji = emojiMap[dog.emotion] || '🐾';
            const breedConf = (dog.breed_confidence * 100).toFixed(1);
            const emConf = (dog.emotion_confidence * 100).toFixed(1);
            
            // Only show title if there are multiple dogs
            const titleHtml = data.results.length > 1 ? `<div class="dog-result-title mt-4">Dog ${dog.id}</div>` : '';

            const cardHtml = `
            ${titleHtml}
            <div class="bento-grid">
                <!-- Breed -->
                <div class="bento-item breed-item">
                    <span class="item-label">Detected Breed</span>
                    <h2 class="serif">${dog.breed}</h2>
                    <div class="confidence-pill">${breedConf}% Match</div>
                </div>

                <!-- Emotion -->
                <div class="bento-item emotion-item">
                    <span class="item-label">Current Emotion</span>
                    <div class="emotion-display">
                        <span class="emoji-large">${emoji}</span>
                        <h3 style="text-transform: capitalize;">${dog.emotion}</h3>
                    </div>
                    <p class="text-muted text-small">Confidence: ${emConf}%</p>
                </div>

                <!-- Emotion Breakdown -->
                <div class="bento-item breakdown-item" style="grid-column: span 1;">
                    <span class="item-label">Emotion Spectrum</span>
                    <div class="bars-container">
                        ${barsHtml}
                    </div>
                </div>
            </div>
            `;
            
            dynamicCards.innerHTML += cardHtml;
        });
    }

    // Modal Logic
    if (infoBtn && infoModal && closeInfoBtn) {
        infoBtn.addEventListener('click', () => {
            infoModal.classList.remove('hidden');
        });
        closeInfoBtn.addEventListener('click', () => {
            infoModal.classList.add('hidden');
        });
        infoModal.addEventListener('click', (e) => {
            if (e.target === infoModal) {
                infoModal.classList.add('hidden');
            }
        });
    }
});
