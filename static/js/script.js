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
    const statusIndicator = document.querySelector('.status-indicator');
    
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
    const MAX_FILE_SIZE = 16 * 1024 * 1024;
    const LIVE_POLL_DELAY = 1500;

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
        if(loadingTimer) {
            clearInterval(loadingTimer);
            loadingTimer = null;
        }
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
    let liveTimer = null;
    let liveAbortController = null;
    let liveSession = 0;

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
            
            liveSession += 1;
            scheduleLiveFrame(liveSession, 300);

        } catch (err) {
            showError('Cannot access camera. Please allow permissions.');
            uploadArea.classList.remove('hidden');
            cameraArea.classList.add('hidden');
            console.error('Camera error:', err);
        }
    });

    closeCameraBtn.addEventListener('click', () => {
        stopCamera();
        cameraArea.classList.add('hidden');
        uploadArea.classList.remove('hidden');
    });

    captureBtn.addEventListener('click', async () => {
        if (!videoStream) return;
        const file = await captureFrame();
        if (!file) return;
        stopCamera();
        cameraArea.classList.add('hidden');
        handleFile(file);
    });

    function scheduleLiveFrame(sessionId, delay = LIVE_POLL_DELAY) {
        if (!videoStream || sessionId !== liveSession) return;
        if (liveTimer) clearTimeout(liveTimer);
        liveTimer = setTimeout(() => processLiveFrame(sessionId), delay);
    }

    async function processLiveFrame(sessionId) {
        if (!videoStream || sessionId !== liveSession) return;
        const file = await captureFrame();
        if (file) {
            await sendLiveFrame(file, sessionId);
        }
        scheduleLiveFrame(sessionId);
    }

    function captureFrame() {
        if (!videoStream || !cameraStream.videoWidth || !cameraStream.videoHeight) {
            return Promise.resolve(null);
        }
        
        const context = cameraCanvas.getContext('2d');
        cameraCanvas.width = cameraStream.videoWidth;
        cameraCanvas.height = cameraStream.videoHeight;
        
        context.save();
        context.translate(cameraCanvas.width, 0);
        context.scale(-1, 1);
        context.drawImage(cameraStream, 0, 0, cameraCanvas.width, cameraCanvas.height);
        context.restore();

        return new Promise((resolve) => {
            cameraCanvas.toBlob((blob) => {
                resolve(blob
                    ? new File([blob], 'camera_capture.jpg', { type: 'image/jpeg' })
                    : null
                );
            }, 'image/jpeg', 0.8);
        });
    }
    
    async function sendLiveFrame(file, sessionId) {
        const formData = new FormData();
        formData.append('file', file);
        liveAbortController = new AbortController();

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                body: formData,
                signal: liveAbortController.signal
            });
            const data = await response.json();

            if (response.ok && sessionId === liveSession) {
                updateLiveOverlay(data);
            } else if (sessionId === liveSession) {
                if (data.is_dog === false) {
                    liveText.innerText = '🚫 Not a Dog!';
                } else {
                    liveText.innerText = data.error || 'Prediction unavailable';
                }
                statusIndicator.classList.remove('active');
            }
        } catch (error) {
            if (error.name !== 'AbortError') {
                console.error('Live detection error:', error);
                if (sessionId === liveSession) {
                    liveText.innerText = 'Server unavailable';
                    statusIndicator.classList.remove('active');
                }
            }
        } finally {
            liveAbortController = null;
        }
    }
    
    function updateLiveOverlay(data) {
        const dog = Array.isArray(data.results) ? data.results[0] : null;
        if (!dog) {
            liveText.innerText = 'No result';
            statusIndicator.classList.remove('active');
            return;
        }

        const emoji = emojiMap[dog.emotion] || '🐾';
        const extraDogs = data.results.length > 1
            ? ` +${data.results.length - 1} more`
            : '';

        if (dog.breed_uncertain || dog.emotion_uncertain) {
            liveText.innerText = `${emoji} Likely ${dog.breed} · ${dog.emotion}${extraDogs}`;
            statusIndicator.classList.remove('active');
        } else {
            liveText.innerText = `${emoji} ${dog.breed} · ${dog.emotion}${extraDogs}`;
            statusIndicator.classList.add('active');
        }
    }

    function stopCamera() {
        liveSession += 1;
        if (liveTimer) {
            clearTimeout(liveTimer);
            liveTimer = null;
        }
        if (liveAbortController) {
            liveAbortController.abort();
            liveAbortController = null;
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
        if (file.size > MAX_FILE_SIZE) {
            showError('Image is too large. Maximum file size is 16 MB.');
            uploadArea.classList.add('hidden');
            previewArea.classList.remove('hidden');
            analyzeBtn.classList.add('hidden');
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

        const cardsHtml = [];
        data.results.forEach((dog) => {
            // Scale and draw every detected dog's box.
            const [x1, y1, x2, y2] = dog.box;
            const sx = x1 * scaleX;
            const sy = y1 * scaleY;
            const sw = (x2 - x1) * scaleX;
            const sh = (y2 - y1) * scaleY;

            ctx.strokeStyle = '#D36A43';
            ctx.lineWidth = 3;
            ctx.strokeRect(sx, sy, sw, sh);

            const fontSize = Math.max(12, Math.min(18, imgWidth / 25));
            ctx.font = `bold ${fontSize}px 'Outfit', sans-serif`;
            const text = `Dog ${dog.id}`;
            const textWidth = ctx.measureText(text).width;

            ctx.fillStyle = '#D36A43';
            if (ctx.roundRect) {
                ctx.beginPath();
                ctx.roundRect(sx, Math.max(0, sy - fontSize - 10), textWidth + 12, fontSize + 10, [6, 6, 0, 0]);
                ctx.fill();
            } else {
                ctx.fillRect(sx, Math.max(0, sy - fontSize - 10), textWidth + 12, fontSize + 10);
            }

            ctx.fillStyle = '#fff';
            ctx.fillText(text, sx + 6, Math.max(fontSize, sy - 5));

            // Generate HTML for this dog
            const sortedProbs = Object.entries(dog.probabilities).sort((a, b) => b[1] - a[1]);
            let barsHtml = '';
            sortedProbs.forEach(([emotion, prob]) => {
                const safeEmotion = Object.hasOwn(emojiMap, emotion) ? emotion : 'unknown';
                const percentage = formatPercentage(prob);
                barsHtml += `
                <div class="stat-row ${safeEmotion}">
                    <div class="stat-label">
                        <span>${escapeHtml(emotion)}</span>
                        <span>${percentage}%</span>
                    </div>
                    <div class="stat-bar-bg">
                        <div class="stat-bar-fill" style="width: ${percentage}%; transition: width 1s ease;"></div>
                    </div>
                </div>`;
            });

            const emoji = emojiMap[dog.emotion] || '🐾';
            const breedConf = formatPercentage(dog.breed_confidence);
            const emConf = formatPercentage(dog.emotion_confidence);
            const safeBreed = escapeHtml(dog.breed);
            const safeEmotion = escapeHtml(dog.emotion);
            const breedHeading = dog.breed_uncertain ? `Likely ${safeBreed}` : safeBreed;
            const breedStatus = dog.breed_uncertain ? 'Low certainty' : 'Model score';
            const emotionStatus = dog.emotion_uncertain
                ? 'Low certainty — use a clearer face photo'
                : 'Visual expression score';
            const alternatives = (dog.top_breeds || [])
                .slice(1)
                .map((item) => `${escapeHtml(item.breed)} ${formatPercentage(item.confidence)}%`)
                .join(' · ');
            
            // Only show title if there are multiple dogs
            const titleHtml = data.results.length > 1 ? `<div class="dog-result-title mt-4">Dog ${dog.id}</div>` : '';

            const cardHtml = `
            ${titleHtml}
            <div class="bento-grid">
                <!-- Breed -->
                <div class="bento-item breed-item">
                    <span class="item-label">Detected Breed</span>
                    <h2 class="serif">${breedHeading}</h2>
                    <div class="confidence-pill ${dog.breed_uncertain ? 'is-uncertain' : ''}">${breedConf}% ${breedStatus}</div>
                    ${alternatives ? `<p class="model-note">Other possibilities: ${alternatives}</p>` : ''}
                </div>

                <!-- Emotion -->
                <div class="bento-item emotion-item">
                    <span class="item-label">Visual Expression Estimate</span>
                    <div class="emotion-display">
                        <span class="emoji-large">${emoji}</span>
                        <h3 style="text-transform: capitalize;">${safeEmotion}</h3>
                    </div>
                    <p class="text-muted text-small">${emotionStatus}: ${emConf}%</p>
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
            
            cardsHtml.push(cardHtml);
        });
        dynamicCards.innerHTML = cardsHtml.join('');
    }

    function formatPercentage(value) {
        const numericValue = Number(value);
        if (!Number.isFinite(numericValue)) return '0.0';
        return (Math.min(1, Math.max(0, numericValue)) * 100).toFixed(1);
    }

    function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, (character) => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        })[character]);
    }

    // Modal Logic
    if (infoBtn && infoModal && closeInfoBtn) {
        infoBtn.addEventListener('click', () => {
            infoModal.classList.remove('hidden');
            closeInfoBtn.focus();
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

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !infoModal.classList.contains('hidden')) {
            infoModal.classList.add('hidden');
            infoBtn.focus();
        }
    });

    window.addEventListener('pagehide', stopCamera);
});
