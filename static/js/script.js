document.addEventListener('DOMContentLoaded', () => {
    const elements = {
        uploadArea: document.getElementById('uploadArea'),
        dropZone: document.getElementById('dropZone'),
        fileInput: document.getElementById('fileInput'),
        browseBtn: document.getElementById('browseBtn'),
        openCameraBtn: document.getElementById('openCameraBtn'),
        cameraArea: document.getElementById('cameraArea'),
        cameraStream: document.getElementById('cameraStream'),
        cameraCanvas: document.getElementById('cameraCanvas'),
        captureBtn: document.getElementById('captureBtn'),
        closeCameraBtn: document.getElementById('closeCameraBtn'),
        liveOverlay: document.getElementById('liveOverlay'),
        liveText: document.getElementById('liveText'),
        statusIndicator: document.querySelector('.status-indicator'),
        previewArea: document.getElementById('previewArea'),
        imagePreview: document.getElementById('imagePreview'),
        overlayCanvas: document.getElementById('overlayCanvas'),
        analyzeBtn: document.getElementById('analyzeBtn'),
        changePhotoBtn: document.getElementById('changePhotoBtn'),
        previewActionBtns: document.getElementById('previewActionBtns'),
        scannerLine: document.getElementById('scannerLine'),
        analysisProgress: document.getElementById('analysisProgress'),
        previewDynamicText: document.getElementById('previewDynamicText'),
        errorNotification: document.getElementById('errorNotification'),
        errorText: document.getElementById('errorText'),
        errorSuggestions: document.getElementById('errorSuggestions'),
        emptyState: document.getElementById('emptyState'),
        resultsArea: document.getElementById('resultsArea'),
        dynamicCards: document.getElementById('dynamicCards'),
        resultNotice: document.getElementById('resultNotice'),
        resetBtn: document.getElementById('resetBtn'),
        infoBtn: document.getElementById('infoBtn'),
        infoModal: document.getElementById('infoModal'),
        modalContent: document.querySelector('.modal-content'),
        closeInfoBtn: document.getElementById('closeInfoBtn'),
        breedSearch: document.getElementById('breedSearch'),
        breedTags: Array.from(document.querySelectorAll('.breed-tag')),
        noBreeds: document.getElementById('noBreeds'),
        languageBtn: document.getElementById('languageBtn'),
        pageContainer: document.querySelector('.page-container')
    };

    const MAX_FILE_SIZE = 16 * 1024 * 1024;
    const LIVE_MAX_DIMENSION = 960;
    const REQUEST_TIMEOUT_MS = 90000;
    const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
    const emojiMap = { happy: '🐶', sad: '🥺', angry: '😠', relaxed: '😌' };
    const emotionLabels = {
        en: { happy: 'happy', sad: 'sad', angry: 'angry', relaxed: 'relaxed' },
        id: { happy: 'senang', sad: 'sedih', angry: 'marah', relaxed: 'rileks' }
    };

    const translations = {
        en: {
            subtitle: 'Breed & visual expression recognition',
            dropTitle: 'Drop your dog photo here',
            dropSubtitle: 'or select a file from your device',
            fileHelp: 'JPG, PNG, or WEBP · maximum 16 MB',
            browse: 'Browse files', camera: 'Camera', changePhoto: 'Change photo',
            analyze: 'Analyze', capture: 'Capture', close: 'Close',
            emptyTitle: 'Ready when your photo is',
            emptyText: 'Upload a photo to see breed candidates and visual expression scores.',
            analysisEyebrow: 'AI analysis', analysisResults: 'Analysis results',
            newScan: 'New scan',
            footer: 'Runs locally · Model estimates are not veterinary or behavioral assessments.',
            modelTransparency: 'Model transparency', capabilities: 'Current capabilities',
            expressionTitle: 'Visual expression estimate · 4 classes',
            expressionInfo: "Happy, sad, angry, and relaxed describe visible patterns only—not a dog's actual emotion, health, or behavior.",
            uncertaintyInfo: 'Low-scoring or fallback predictions are marked as uncertain. Lighting, pose, mixed breeds, and dataset coverage can change the result.',
            breedTitle: 'Supported breed labels · 133', searchBreeds: 'Search breeds',
            noBreeds: 'No matching breed.', preparing: 'Preparing AI models…',
            detecting: 'Locating dogs in the photo…', classifying: 'Comparing breed features…',
            expressions: 'Estimating visible expression patterns…', finalizing: 'Preparing the results…',
            unsupported: 'Unsupported file type. Use JPG, PNG, or WEBP.',
            tooLarge: 'Image is too large. Maximum file size is 16 MB.',
            connectionFailed: 'Could not connect to the inference server.',
            invalidResponse: 'The server returned an unreadable response.',
            fallbackNotice: 'The detector was uncertain, so the full image was analyzed. Treat this result as a tentative estimate.',
            calibrationNotice: 'Scores are not yet probability-calibrated.',
            dog: 'Dog', detectedBreed: 'Detected breed', likelyBreed: 'Likely breed',
            modelScore: 'model score', lowCertainty: 'low certainty',
            candidates: 'Top breed candidates', visualExpression: 'Visual expression estimate',
            expressionScore: 'visual score', expressionSpectrum: 'Expression scores',
            detectorCertain: 'Detector match', detectorUncertain: 'Uncertain detection',
            useClearer: 'Try a clearer face photo', scanning: 'Scanning…',
            noResult: 'No dog located', serverUnavailable: 'Server unavailable',
            likely: 'Likely', more: 'more', languageLabel: 'Switch language to Indonesian'
        },
        id: {
            subtitle: 'Pengenalan ras & ekspresi visual',
            dropTitle: 'Letakkan foto anjing di sini',
            dropSubtitle: 'atau pilih berkas dari perangkat Anda',
            fileHelp: 'JPG, PNG, atau WEBP · maksimum 16 MB',
            browse: 'Pilih foto', camera: 'Kamera', changePhoto: 'Ganti foto',
            analyze: 'Analisis', capture: 'Ambil foto', close: 'Tutup',
            emptyTitle: 'Siap menganalisis foto Anda',
            emptyText: 'Unggah foto untuk melihat kandidat ras dan skor ekspresi visual.',
            analysisEyebrow: 'Analisis AI', analysisResults: 'Hasil analisis',
            newScan: 'Pindai baru',
            footer: 'Berjalan lokal · Estimasi model bukan penilaian dokter hewan atau perilaku.',
            modelTransparency: 'Transparansi model', capabilities: 'Kemampuan saat ini',
            expressionTitle: 'Estimasi ekspresi visual · 4 kelas',
            expressionInfo: 'Senang, sedih, marah, dan rileks hanya menggambarkan pola visual—bukan emosi, kesehatan, atau perilaku anjing yang sebenarnya.',
            uncertaintyInfo: 'Prediksi berskor rendah atau fallback ditandai tidak pasti. Cahaya, pose, ras campuran, dan cakupan data dapat mengubah hasil.',
            breedTitle: 'Label ras yang didukung · 133', searchBreeds: 'Cari ras',
            noBreeds: 'Ras tidak ditemukan.', preparing: 'Menyiapkan model AI…',
            detecting: 'Mencari anjing di dalam foto…', classifying: 'Membandingkan ciri ras…',
            expressions: 'Mengestimasi pola ekspresi visual…', finalizing: 'Menyiapkan hasil…',
            unsupported: 'Tipe berkas tidak didukung. Gunakan JPG, PNG, atau WEBP.',
            tooLarge: 'Gambar terlalu besar. Ukuran maksimum 16 MB.',
            connectionFailed: 'Tidak dapat terhubung ke server inferensi.',
            invalidResponse: 'Server mengembalikan respons yang tidak dapat dibaca.',
            fallbackNotice: 'Detector tidak yakin, sehingga seluruh gambar dianalisis. Perlakukan hasil ini sebagai estimasi sementara.',
            calibrationNotice: 'Skor belum dikalibrasi sebagai probabilitas.',
            dog: 'Anjing', detectedBreed: 'Ras terdeteksi', likelyBreed: 'Kemungkinan ras',
            modelScore: 'skor model', lowCertainty: 'kepastian rendah',
            candidates: 'Kandidat ras teratas', visualExpression: 'Estimasi ekspresi visual',
            expressionScore: 'skor visual', expressionSpectrum: 'Skor ekspresi',
            detectorCertain: 'Cocok dengan detector', detectorUncertain: 'Deteksi tidak pasti',
            useClearer: 'Coba foto wajah yang lebih jelas', scanning: 'Memindai…',
            noResult: 'Anjing belum ditemukan', serverUnavailable: 'Server tidak tersedia',
            likely: 'Kemungkinan', more: 'lainnya', languageLabel: 'Switch language to English'
        }
    };

    let currentLanguage = localStorage.getItem('dogClassifierLanguage') || 'en';
    let currentFile = null;
    let currentObjectUrl = null;
    let currentResult = null;
    let activeDogId = null;
    let analysisAbortController = null;
    let loadingTimer = null;
    let videoStream = null;
    let liveTimer = null;
    let liveAbortController = null;
    let liveSession = 0;
    let liveDelay = 1400;
    let previouslyFocused = null;

    const t = (key) => translations[currentLanguage][key] || translations.en[key] || key;
    const emotionLabel = (name) => emotionLabels[currentLanguage][name] || name;

    function applyLanguage() {
        document.documentElement.lang = currentLanguage;
        document.querySelectorAll('[data-i18n]').forEach((node) => {
            node.textContent = t(node.dataset.i18n);
        });
        elements.breedSearch.placeholder = t('searchBreeds');
        elements.languageBtn.textContent = currentLanguage === 'en' ? 'ID' : 'EN';
        elements.languageBtn.setAttribute('aria-label', t('languageLabel'));
        if (currentResult) renderResults(currentResult);
    }

    elements.languageBtn.addEventListener('click', () => {
        currentLanguage = currentLanguage === 'en' ? 'id' : 'en';
        localStorage.setItem('dogClassifierLanguage', currentLanguage);
        applyLanguage();
    });

    function startLoadingAnimation() {
        const messageKeys = ['preparing', 'detecting', 'classifying', 'expressions', 'finalizing'];
        let index = 0;
        elements.previewDynamicText.textContent = t(messageKeys[index]);
        loadingTimer = window.setInterval(() => {
            index = Math.min(index + 1, messageKeys.length - 1);
            elements.previewDynamicText.textContent = t(messageKeys[index]);
        }, 1200);
    }

    function stopLoadingAnimation() {
        if (loadingTimer) window.clearInterval(loadingTimer);
        loadingTimer = null;
    }

    function setAnalyzing(isAnalyzing) {
        elements.previewArea.setAttribute('aria-busy', String(isAnalyzing));
        elements.analyzeBtn.disabled = isAnalyzing;
        elements.changePhotoBtn.disabled = isAnalyzing;
        elements.scannerLine.classList.toggle('hidden', !isAnalyzing);
        elements.analysisProgress.classList.toggle('hidden', !isAnalyzing);
        if (isAnalyzing) startLoadingAnimation();
        else stopLoadingAnimation();
    }

    function showError(message, suggestions = []) {
        elements.errorText.textContent = message;
        elements.errorNotification.classList.remove('hidden');
        elements.errorSuggestions.innerHTML = suggestions
            .map((suggestion) => `<li>${escapeHtml(suggestion)}</li>`)
            .join('');
        elements.errorSuggestions.classList.toggle('hidden', suggestions.length === 0);
    }

    function hideError() {
        elements.errorNotification.classList.add('hidden');
        elements.errorSuggestions.classList.add('hidden');
        elements.errorSuggestions.innerHTML = '';
    }

    function clearCanvas() {
        const context = elements.overlayCanvas.getContext('2d');
        context.clearRect(0, 0, elements.overlayCanvas.width, elements.overlayCanvas.height);
    }

    function revokePreviewUrl() {
        if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
        currentObjectUrl = null;
    }

    function handleFile(file) {
        hideError();
        if (!validTypes.includes(file.type)) {
            showError(t('unsupported'));
            return;
        }
        if (file.size > MAX_FILE_SIZE) {
            showError(t('tooLarge'));
            return;
        }

        currentFile = file;
        currentResult = null;
        activeDogId = null;
        revokePreviewUrl();
        currentObjectUrl = URL.createObjectURL(file);
        elements.imagePreview.src = currentObjectUrl;
        elements.uploadArea.classList.add('hidden');
        elements.previewArea.classList.remove('hidden');
        elements.resultsArea.classList.add('hidden');
        elements.emptyState.classList.remove('hidden');
        clearCanvas();
    }

    elements.dropZone.addEventListener('click', (event) => {
        if (!event.target.closest('button')) elements.fileInput.click();
    });
    elements.dropZone.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            elements.fileInput.click();
        }
    });
    elements.browseBtn.addEventListener('click', (event) => {
        event.stopPropagation();
        elements.fileInput.click();
    });
    elements.fileInput.addEventListener('change', () => {
        if (elements.fileInput.files.length) handleFile(elements.fileInput.files[0]);
    });
    elements.dropZone.addEventListener('dragover', (event) => {
        event.preventDefault();
        elements.dropZone.classList.add('is-dragging');
    });
    elements.dropZone.addEventListener('dragleave', () => elements.dropZone.classList.remove('is-dragging'));
    elements.dropZone.addEventListener('drop', (event) => {
        event.preventDefault();
        elements.dropZone.classList.remove('is-dragging');
        if (event.dataTransfer.files.length) handleFile(event.dataTransfer.files[0]);
    });

    async function parseResponse(response) {
        const contentType = response.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) throw new Error(t('invalidResponse'));
        return response.json();
    }

    elements.analyzeBtn.addEventListener('click', async () => {
        if (!currentFile || analysisAbortController) return;
        hideError();
        setAnalyzing(true);
        analysisAbortController = new AbortController();
        const timeout = window.setTimeout(() => analysisAbortController.abort(), REQUEST_TIMEOUT_MS);
        const formData = new FormData();
        formData.append('file', currentFile);

        try {
            const response = await fetch('/predict', {
                method: 'POST', body: formData, signal: analysisAbortController.signal
            });
            const data = await parseResponse(response);
            if (!response.ok) {
                showError(data.error || t('connectionFailed'), data.suggestions || []);
                return;
            }
            renderResults(data);
        } catch (error) {
            showError(error.name === 'AbortError' ? t('connectionFailed') : error.message || t('connectionFailed'));
        } finally {
            window.clearTimeout(timeout);
            analysisAbortController = null;
            setAnalyzing(false);
        }
    });

    function resetFlow() {
        if (analysisAbortController) analysisAbortController.abort();
        currentFile = null;
        currentResult = null;
        activeDogId = null;
        elements.fileInput.value = '';
        elements.imagePreview.src = '';
        revokePreviewUrl();
        hideError();
        setAnalyzing(false);
        clearCanvas();
        elements.previewArea.classList.add('hidden');
        elements.resultsArea.classList.add('hidden');
        elements.uploadArea.classList.remove('hidden');
        elements.emptyState.classList.remove('hidden');
        elements.dropZone.focus();
    }

    elements.changePhotoBtn.addEventListener('click', resetFlow);
    elements.resetBtn.addEventListener('click', resetFlow);

    function createCropThumbnail(box) {
        const [x1, y1, x2, y2] = box;
        const sourceWidth = currentResult.original_width;
        const sourceHeight = currentResult.original_height;
        const scaleX = elements.imagePreview.naturalWidth / sourceWidth;
        const scaleY = elements.imagePreview.naturalHeight / sourceHeight;
        const canvas = document.createElement('canvas');
        canvas.width = 160;
        canvas.height = 160;
        const context = canvas.getContext('2d');
        context.drawImage(
            elements.imagePreview,
            x1 * scaleX, y1 * scaleY,
            Math.max(1, (x2 - x1) * scaleX), Math.max(1, (y2 - y1) * scaleY),
            0, 0, canvas.width, canvas.height
        );
        return canvas.toDataURL('image/jpeg', 0.76);
    }

    function drawBoundingBoxes(activeId = null) {
        if (!currentResult || !elements.imagePreview.clientWidth) return;
        const canvas = elements.overlayCanvas;
        const context = canvas.getContext('2d');
        const width = elements.imagePreview.clientWidth;
        const height = elements.imagePreview.clientHeight;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.round(width * dpr);
        canvas.height = Math.round(height * dpr);
        canvas.style.width = `${width}px`;
        canvas.style.height = `${height}px`;
        context.setTransform(dpr, 0, 0, dpr, 0, 0);
        context.clearRect(0, 0, width, height);

        const scaleX = width / currentResult.original_width;
        const scaleY = height / currentResult.original_height;
        currentResult.results.forEach((dog) => {
            const [x1, y1, x2, y2] = dog.box;
            const x = x1 * scaleX;
            const y = y1 * scaleY;
            const boxWidth = (x2 - x1) * scaleX;
            const boxHeight = (y2 - y1) * scaleY;
            const isActive = activeId === null || dog.id === activeId;
            context.globalAlpha = isActive ? 1 : 0.32;
            context.strokeStyle = isActive ? '#d36a43' : '#2c4c3b';
            context.lineWidth = isActive ? 3 : 2;
            context.strokeRect(x, y, boxWidth, boxHeight);
            const label = `${t('dog')} ${dog.id}`;
            context.font = "700 13px system-ui, sans-serif";
            const labelWidth = context.measureText(label).width + 12;
            context.fillStyle = isActive ? '#d36a43' : '#2c4c3b';
            context.fillRect(x, Math.max(0, y - 24), labelWidth, 24);
            context.fillStyle = '#fff';
            context.fillText(label, x + 6, Math.max(16, y - 7));
        });
        context.globalAlpha = 1;
    }

    function setActiveDog(id) {
        activeDogId = id;
        document.querySelectorAll('.dog-result').forEach((card) => {
            card.classList.toggle('is-active', Number(card.dataset.dogId) === id);
        });
        drawBoundingBoxes(id);
    }

    function renderResults(data) {
        currentResult = data;
        elements.emptyState.classList.add('hidden');
        elements.resultsArea.classList.remove('hidden');
        elements.dynamicCards.innerHTML = '';
        elements.resultNotice.classList.add('hidden');

        const notices = [];
        if (data.fallback_used) notices.push(t('fallbackNotice'));
        if (data.calibration_status === 'uncalibrated') notices.push(t('calibrationNotice'));
        if (notices.length) {
            elements.resultNotice.textContent = notices.join(' ');
            elements.resultNotice.classList.remove('hidden');
        }

        const cards = data.results.map((dog) => {
            const safeBreed = escapeHtml(dog.breed);
            const safeEmotion = escapeHtml(emotionLabel(dog.emotion));
            const breedScore = formatPercentage(dog.breed_confidence);
            const emotionScore = formatPercentage(dog.emotion_confidence);
            const thumbnail = createCropThumbnail(dog.box);
            const alternatives = (dog.top_breeds || []).map((candidate) => {
                const score = formatPercentage(candidate.confidence);
                return `<div class="alternative-row">
                    <span>${escapeHtml(candidate.breed)}</span>
                    <span class="alternative-bar"><span style="width:${score}%"></span></span>
                    <span>${score}%</span>
                </div>`;
            }).join('');
            const expressionBars = Object.entries(dog.probabilities || {})
                .sort((a, b) => b[1] - a[1])
                .map(([name, probability]) => {
                    const score = formatPercentage(probability);
                    const className = Object.hasOwn(emojiMap, name) ? name : '';
                    return `<div class="stat-row ${className}">
                        <div class="stat-label"><span>${escapeHtml(emotionLabel(name))}</span><span>${score}%</span></div>
                        <div class="stat-bar-bg"><div class="stat-bar-fill" style="width:${score}%"></div></div>
                    </div>`;
                }).join('');
            const detectorLabel = dog.detection_uncertain ? t('detectorUncertain') : t('detectorCertain');
            const predictionUncertain = dog.breed_uncertain || dog.detection_uncertain;
            const breedLabel = predictionUncertain ? t('likelyBreed') : t('detectedBreed');
            const breedStatus = predictionUncertain ? t('lowCertainty') : t('modelScore');
            const emotionStatus = dog.emotion_uncertain ? t('useClearer') : t('expressionScore');
            return `<article class="dog-result" data-dog-id="${dog.id}" tabindex="0" aria-label="${t('dog')} ${dog.id}: ${safeBreed}">
                <div class="dog-result-header">
                    <div class="dog-index"><span>${dog.id}</span>${t('dog')} ${dog.id}</div>
                    <div class="detection-badge ${dog.detection_uncertain ? 'is-uncertain' : ''}">${detectorLabel}</div>
                </div>
                <div class="bento-grid">
                    <section class="bento-item breed-item">
                        <img class="crop-thumbnail" src="${thumbnail}" alt="${t('dog')} ${dog.id} crop">
                        <div class="breed-content">
                            <span class="item-label">${breedLabel}</span>
                            <h3>${predictionUncertain ? `${t('likely')} ` : ''}${safeBreed}</h3>
                            <div class="confidence-row"><span class="confidence-pill ${predictionUncertain ? 'is-uncertain' : ''}">${breedScore}% ${breedStatus}</span></div>
                            <div class="alternative-list" aria-label="${t('candidates')}">${alternatives}</div>
                        </div>
                    </section>
                    <section class="bento-item expression-item">
                        <span class="item-label">${t('visualExpression')}</span>
                        <div class="expression-display"><span class="emoji-large" aria-hidden="true">${emojiMap[dog.emotion] || '🐾'}</span><h3>${safeEmotion}</h3></div>
                        <p class="model-note">${emotionStatus}: ${emotionScore}%</p>
                    </section>
                    <section class="bento-item breakdown-item">
                        <span class="item-label">${t('expressionSpectrum')}</span>
                        <div class="bars-container">${expressionBars}</div>
                    </section>
                </div>
            </article>`;
        });
        elements.dynamicCards.innerHTML = cards.join('');
        document.querySelectorAll('.dog-result').forEach((card) => {
            const id = Number(card.dataset.dogId);
            card.addEventListener('mouseenter', () => setActiveDog(id));
            card.addEventListener('focus', () => setActiveDog(id));
            card.addEventListener('click', () => setActiveDog(id));
        });
        setActiveDog(data.results[0]?.id || null);
        elements.resultsArea.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function formatPercentage(value) {
        const number = Number(value);
        if (!Number.isFinite(number)) return '0.0';
        return (Math.min(1, Math.max(0, number)) * 100).toFixed(1);
    }

    function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, (character) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'
        })[character]);
    }

    function resizeDimensions(width, height, maxDimension) {
        const scale = Math.min(1, maxDimension / Math.max(width, height));
        return { width: Math.round(width * scale), height: Math.round(height * scale) };
    }

    function captureFrame() {
        if (!videoStream || !elements.cameraStream.videoWidth || !elements.cameraStream.videoHeight) {
            return Promise.resolve(null);
        }
        const dimensions = resizeDimensions(
            elements.cameraStream.videoWidth,
            elements.cameraStream.videoHeight,
            LIVE_MAX_DIMENSION
        );
        const context = elements.cameraCanvas.getContext('2d');
        elements.cameraCanvas.width = dimensions.width;
        elements.cameraCanvas.height = dimensions.height;
        context.save();
        context.translate(dimensions.width, 0);
        context.scale(-1, 1);
        context.drawImage(elements.cameraStream, 0, 0, dimensions.width, dimensions.height);
        context.restore();
        return new Promise((resolve) => {
            elements.cameraCanvas.toBlob((blob) => {
                resolve(blob ? new File([blob], 'camera_capture.jpg', { type: 'image/jpeg' }) : null);
            }, 'image/jpeg', 0.72);
        });
    }

    function scheduleLiveFrame(sessionId, delay = liveDelay) {
        if (!videoStream || sessionId !== liveSession || document.hidden) return;
        if (liveTimer) window.clearTimeout(liveTimer);
        liveTimer = window.setTimeout(() => processLiveFrame(sessionId), delay);
    }

    async function processLiveFrame(sessionId) {
        if (!videoStream || sessionId !== liveSession || document.hidden) return;
        const file = await captureFrame();
        if (file) await sendLiveFrame(file, sessionId);
        scheduleLiveFrame(sessionId);
    }

    async function sendLiveFrame(file, sessionId) {
        const started = performance.now();
        const formData = new FormData();
        formData.append('file', file);
        liveAbortController = new AbortController();
        try {
            const response = await fetch('/predict', {
                method: 'POST', body: formData, signal: liveAbortController.signal
            });
            const data = await parseResponse(response);
            if (sessionId !== liveSession) return;
            if (response.ok) updateLiveOverlay(data);
            else {
                elements.liveText.textContent = data.code === 'no_dog_detected' ? t('noResult') : data.error || t('serverUnavailable');
                elements.statusIndicator.classList.remove('active');
            }
        } catch (error) {
            if (error.name !== 'AbortError' && sessionId === liveSession) {
                elements.liveText.textContent = t('serverUnavailable');
                elements.statusIndicator.classList.remove('active');
            }
        } finally {
            liveDelay = Math.max(900, Math.min(3500, (performance.now() - started) * 0.35 + 900));
            liveAbortController = null;
        }
    }

    function updateLiveOverlay(data) {
        const dog = Array.isArray(data.results) ? data.results[0] : null;
        if (!dog) {
            elements.liveText.textContent = t('noResult');
            elements.statusIndicator.classList.remove('active');
            return;
        }
        const extra = data.results.length > 1 ? ` +${data.results.length - 1} ${t('more')}` : '';
        const uncertain = dog.breed_uncertain || dog.emotion_uncertain || dog.detection_uncertain;
        elements.liveText.textContent = `${emojiMap[dog.emotion] || '🐾'} ${uncertain ? `${t('likely')} ` : ''}${dog.breed} · ${emotionLabel(dog.emotion)}${extra}`;
        elements.statusIndicator.classList.toggle('active', !uncertain);
    }

    elements.openCameraBtn.addEventListener('click', async (event) => {
        event.stopPropagation();
        try {
            videoStream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } },
                audio: false
            });
            elements.cameraStream.srcObject = videoStream;
            elements.uploadArea.classList.add('hidden');
            elements.cameraArea.classList.remove('hidden');
            elements.liveOverlay.classList.remove('hidden');
            elements.liveText.textContent = t('scanning');
            liveSession += 1;
            scheduleLiveFrame(liveSession, 350);
        } catch (error) {
            showError(currentLanguage === 'id' ? 'Kamera tidak dapat diakses. Periksa izin browser.' : 'Camera access failed. Check browser permissions.');
        }
    });

    elements.captureBtn.addEventListener('click', async () => {
        const file = await captureFrame();
        if (!file) return;
        stopCamera();
        elements.cameraArea.classList.add('hidden');
        handleFile(file);
    });

    elements.closeCameraBtn.addEventListener('click', () => {
        stopCamera();
        elements.cameraArea.classList.add('hidden');
        elements.uploadArea.classList.remove('hidden');
    });

    function stopCamera() {
        liveSession += 1;
        if (liveTimer) window.clearTimeout(liveTimer);
        liveTimer = null;
        if (liveAbortController) liveAbortController.abort();
        liveAbortController = null;
        if (videoStream) videoStream.getTracks().forEach((track) => track.stop());
        videoStream = null;
        elements.cameraStream.srcObject = null;
        elements.liveOverlay.classList.add('hidden');
    }

    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            if (liveTimer) window.clearTimeout(liveTimer);
            liveTimer = null;
            if (liveAbortController) liveAbortController.abort();
        } else if (videoStream) {
            scheduleLiveFrame(liveSession, 250);
        }
    });

    function openModal() {
        previouslyFocused = document.activeElement;
        elements.infoModal.classList.remove('hidden');
        elements.infoModal.setAttribute('aria-hidden', 'false');
        elements.pageContainer.inert = true;
        document.body.style.overflow = 'hidden';
        elements.modalContent.focus();
    }

    function closeModal() {
        elements.infoModal.classList.add('hidden');
        elements.infoModal.setAttribute('aria-hidden', 'true');
        elements.pageContainer.inert = false;
        document.body.style.overflow = '';
        if (previouslyFocused) previouslyFocused.focus();
    }

    elements.infoBtn.addEventListener('click', openModal);
    elements.closeInfoBtn.addEventListener('click', closeModal);
    elements.infoModal.addEventListener('click', (event) => {
        if (event.target === elements.infoModal) closeModal();
    });
    elements.infoModal.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeModal();
            return;
        }
        if (event.key !== 'Tab') return;
        const focusable = Array.from(elements.modalContent.querySelectorAll('button,input,[tabindex]:not([tabindex="-1"])'))
            .filter((node) => !node.disabled && node.offsetParent !== null);
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    });

    elements.breedSearch.addEventListener('input', () => {
        const query = elements.breedSearch.value.trim().toLowerCase();
        let visible = 0;
        elements.breedTags.forEach((tag) => {
            const matches = tag.dataset.breed.includes(query);
            tag.classList.toggle('hidden', !matches);
            if (matches) visible += 1;
        });
        elements.noBreeds.classList.toggle('hidden', visible !== 0);
    });

    window.addEventListener('resize', () => drawBoundingBoxes(activeDogId));
    window.addEventListener('pagehide', () => {
        stopCamera();
        revokePreviewUrl();
    });

    applyLanguage();
});
